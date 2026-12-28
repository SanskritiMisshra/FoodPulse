"""Transaction-safe, idempotent, disk-guarded staging transformation pipeline."""

from __future__ import annotations

import time
from dataclasses import dataclass, field

import psycopg

from foodpulse.warehouse.db import get_connection

from .config import (
    STAGING_TABLE_ORDER,
    StagingConfig,
    check_disk_space_guard,
    setup_staging_logging,
)
from .transformations import get_transform_spec


@dataclass(slots=True)
class TableRunResult:
    source_table: str
    target_table: str
    raw_row_count: int
    staged_row_count: int
    hard_rejected_count: int
    soft_flagged_count: int
    soft_quarantined_rows: int
    reconciled: bool
    duration_sec: float
    status: str
    error_message: str | None = None


@dataclass(slots=True)
class BatchRunResult:
    batch_id: int
    status: str
    tables_planned: int
    tables_completed: int
    tables_failed: int
    total_raw_rows: int
    total_staged_rows: int
    total_hard_rejected: int
    total_soft_flagged: int
    c_free_gib_start: float
    c_free_gib_end: float
    d_free_gib_start: float
    d_free_gib_end: float
    duration_sec: float
    table_results: list[TableRunResult] = field(default_factory=list)


class StagingPipeline:
    """Executes raw -> staging transformations with atomic per-table transactions and recovery."""

    def __init__(self, config: StagingConfig | None = None) -> None:
        self.config = config or StagingConfig()
        self.logger = setup_staging_logging()

    def apply_ddl(self, role: str = "admin") -> None:
        """Apply staging & audit schema DDL idempotently."""
        check_disk_space_guard(
            min_c_gib=self.config.min_c_free_gib,
            min_d_gib=self.config.min_d_free_gib,
            stage="apply_ddl",
        )
        ddl_sql = self.config.ddl_path.read_text(encoding="utf-8")
        with get_connection(self.config.warehouse, role=role) as conn:
            with conn.cursor() as cur:
                cur.execute(ddl_sql)
            conn.commit()
        self.logger.info("Applied staging & audit DDL from %s", self.config.ddl_path.name)

    def _start_or_resume_batch(
        self,
        conn: psycopg.Connection,
        planned_count: int,
        c_free_gib: float,
        d_free_gib: float,
        resume_batch_id: int | None = None,
        notes: str | None = None,
    ) -> tuple[int, set[str]]:
        audit = self.config.audit_schema
        with conn.cursor() as cur:
            if resume_batch_id is not None:
                cur.execute(
                    f"SELECT status FROM {audit}.staging_batches WHERE batch_id = %s;",
                    (resume_batch_id,),
                )
                row = cur.fetchone()
                if row is None:
                    raise ValueError(f"Cannot resume unknown batch_id={resume_batch_id}")
                cur.execute(
                    f"""
                    SELECT source_table FROM {audit}.staging_table_logs
                    WHERE batch_id = %s AND status = 'SUCCESS';
                    """,
                    (resume_batch_id,),
                )
                already_done = {r[0].split(".")[-1] for r in cur.fetchall()}
                cur.execute(
                    f"""
                    UPDATE {audit}.staging_batches
                    SET status = 'RUNNING',
                        notes = COALESCE(notes, '') || %s
                    WHERE batch_id = %s;
                    """,
                    (f" | Resumed ({len(already_done)} already completed)", resume_batch_id),
                )
                conn.commit()
                return resume_batch_id, already_done

            cur.execute(
                f"""
                INSERT INTO {audit}.staging_batches (
                    status, tables_planned, c_free_gib_start, d_free_gib_start, notes
                )
                VALUES ('RUNNING', %s, %s, %s, %s)
                RETURNING batch_id;
                """,
                (planned_count, c_free_gib, d_free_gib, notes or "Phase 3 raw->staging batch"),
            )
            batch_id = int(cur.fetchone()[0])
            conn.commit()
            return batch_id, set()

    def _compute_batch_totals(
        self,
        conn: psycopg.Connection,
        batch_id: int,
    ) -> tuple[int, int, int, int, int]:
        """Aggregate latest SUCCESS table logs per target_table so failed/retried attempts never inflate totals."""
        audit = self.config.audit_schema
        with conn.cursor() as cur:
            cur.execute(
                f"""
                WITH latest_success AS (
                    SELECT DISTINCT ON (target_table)
                        target_table,
                        raw_row_count,
                        staged_row_count,
                        hard_rejected_count,
                        soft_flagged_count
                    FROM {audit}.staging_table_logs
                    WHERE batch_id = %s AND status = 'SUCCESS'
                    ORDER BY target_table, log_id DESC
                )
                SELECT
                    COUNT(*)::INTEGER,
                    COALESCE(SUM(raw_row_count), 0)::BIGINT,
                    COALESCE(SUM(staged_row_count), 0)::BIGINT,
                    COALESCE(SUM(hard_rejected_count), 0)::BIGINT,
                    COALESCE(SUM(soft_flagged_count), 0)::BIGINT
                FROM latest_success;
                """,
                (batch_id,),
            )
            row = cur.fetchone()
        return int(row[0]), int(row[1]), int(row[2]), int(row[3]), int(row[4])

    def _transform_single_table(
        self,
        conn: psycopg.Connection,
        batch_id: int,
        source_table: str,
    ) -> TableRunResult:
        raw = self.config.raw_schema
        stg = self.config.staging_schema
        audit = self.config.audit_schema
        spec = get_transform_spec(source_table, raw_schema=raw, staging_schema=stg)
        t0 = time.perf_counter()

        try:
            with conn.cursor() as cur:
                cur.execute(f"SET LOCAL work_mem = '{self.config.work_mem_mb}MB';")
                cur.execute(f'SELECT COUNT(*) FROM {raw}."{spec.source_table}";')
                raw_cnt = int(cur.fetchone()[0])

                # Idempotent clear of target table and its prior quarantine rows inside one transaction
                cur.execute(f'TRUNCATE TABLE {stg}."{spec.target_table}";')
                cur.execute(
                    f"DELETE FROM {stg}.stg_rejected_records WHERE target_table = %s;",
                    (spec.target_table,),
                )

                # Step 1: Quarantine HARD_REJECT rows
                cur.execute(spec.hard_reject_sql, {"batch_id": batch_id})
                hard_rejected = max(cur.rowcount, 0)

                # Step 2: Insert valid typed/flagged rows
                cur.execute(spec.stage_insert_sql, {"batch_id": batch_id})
                staged_cnt = max(cur.rowcount, 0)

                # Step 3: Log actionable SOFT_QUARANTINE exceptions (if defined)
                soft_quarantined = 0
                if spec.soft_quarantine_sql:
                    cur.execute(spec.soft_quarantine_sql, {"batch_id": batch_id})
                    soft_quarantined = max(cur.rowcount, 0)

                # Step 4: Count soft-flagged rows in staging table
                cur.execute(
                    f'SELECT COUNT(*) FROM {stg}."{spec.target_table}" WHERE {spec.dq_flag_column} = TRUE;'
                )
                soft_flagged = int(cur.fetchone()[0])

                reconciled = raw_cnt == (staged_cnt + hard_rejected)
                if not reconciled:
                    raise RuntimeError(
                        f"Row-count reconciliation FAILED for {spec.target_table}: "
                        f"raw={raw_cnt} != staged({staged_cnt}) + hard_rejected({hard_rejected})"
                    )

                dur = round(time.perf_counter() - t0, 3)
                cur.execute(
                    f"""
                    INSERT INTO {audit}.staging_table_logs (
                        batch_id, source_table, target_table,
                        raw_row_count, staged_row_count, hard_rejected_count,
                        soft_flagged_count, reconciled, duration_sec, status
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'SUCCESS');
                    """,
                    (
                        batch_id,
                        f"{raw}.{spec.source_table}",
                        f"{stg}.{spec.target_table}",
                        raw_cnt,
                        staged_cnt,
                        hard_rejected,
                        soft_flagged,
                        reconciled,
                        dur,
                    ),
                )
            conn.commit()
            self.logger.info(
                "%-22s -> %-24s | raw=%10s | staged=%10s | hard_rej=%d | soft_flag=%9s | %.2fs",
                spec.source_table,
                spec.target_table,
                f"{raw_cnt:,}",
                f"{staged_cnt:,}",
                hard_rejected,
                f"{soft_flagged:,}",
                dur,
            )
            return TableRunResult(
                source_table=spec.source_table,
                target_table=spec.target_table,
                raw_row_count=raw_cnt,
                staged_row_count=staged_cnt,
                hard_rejected_count=hard_rejected,
                soft_flagged_count=soft_flagged,
                soft_quarantined_rows=soft_quarantined,
                reconciled=reconciled,
                duration_sec=dur,
                status="SUCCESS",
            )
        except Exception as exc:
            conn.rollback()
            dur = round(time.perf_counter() - t0, 3)
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    INSERT INTO {audit}.staging_table_logs (
                        batch_id, source_table, target_table,
                        raw_row_count, staged_row_count, hard_rejected_count,
                        soft_flagged_count, reconciled, duration_sec, status, error_message
                    )
                    VALUES (%s, %s, %s, 0, 0, 0, 0, FALSE, %s, 'FAILED', %s);
                    """,
                    (
                        batch_id,
                        f"{raw}.{spec.source_table}",
                        f"{stg}.{spec.target_table}",
                        dur,
                        str(exc)[:1000],
                    ),
                )
            conn.commit()
            self.logger.error("FAILED %s -> %s: %s", spec.source_table, spec.target_table, exc)
            raise

    def run(
        self,
        tables: list[str] | None = None,
        resume_batch_id: int | None = None,
        role: str = "etl",
        notes: str | None = None,
    ) -> BatchRunResult:
        """Execute staging transformations for all 17 tables (or a requested subset)."""
        start_disk = check_disk_space_guard(
            min_c_gib=self.config.min_c_free_gib,
            min_d_gib=self.config.min_d_free_gib,
            stage="pipeline_start",
        )
        t_batch = time.perf_counter()

        selected = [t for t, _ in STAGING_TABLE_ORDER]
        if tables is not None:
            valid_set = set(selected)
            unknown = [t for t in tables if t not in valid_set]
            if unknown:
                raise ValueError(f"Unknown staging table(s): {unknown}")
            selected = [t for t in selected if t in set(tables)]

        results: list[TableRunResult] = []
        failed_count = 0

        with get_connection(self.config.warehouse, role=role) as conn:
            batch_id, already_done = self._start_or_resume_batch(
                conn=conn,
                planned_count=len(selected),
                c_free_gib=start_disk.c_free_gib,
                d_free_gib=start_disk.d_free_gib,
                resume_batch_id=resume_batch_id,
                notes=notes,
            )

            try:
                for src in selected:
                    if src in already_done:
                        self.logger.info("SKIPPED (already completed in batch %d): %s", batch_id, src)
                        continue
                    # Enforce C: >= 8.0 GiB guard before every table
                    check_disk_space_guard(
                        min_c_gib=self.config.min_c_free_gib,
                        min_d_gib=self.config.min_d_free_gib,
                        stage=f"before_{src}",
                    )
                    res = self._transform_single_table(conn, batch_id, src)
                    results.append(res)

                # ANALYZE staging tables for accurate query plans
                with conn.cursor() as cur:
                    for res in results:
                        cur.execute(f'ANALYZE {self.config.staging_schema}."{res.target_table}";')
                conn.commit()
                status = "COMPLETED"
            except Exception:
                failed_count += 1
                status = "FAILED"
                end_disk = check_disk_space_guard(min_c_gib=0.0, min_d_gib=0.0, stage="failed_snapshot")
                dur_batch = round(time.perf_counter() - t_batch, 3)
                completed_cnt, tot_raw, tot_stg, tot_rej, tot_flg = self._compute_batch_totals(conn, batch_id)
                with conn.cursor() as cur:
                    cur.execute(
                        f"""
                        UPDATE {self.config.audit_schema}.staging_batches
                        SET finished_at = CURRENT_TIMESTAMP,
                            status = 'FAILED',
                            tables_completed = %s,
                            tables_failed = %s,
                            total_raw_rows = %s,
                            total_staged_rows = %s,
                            total_hard_rejected = %s,
                            total_soft_flagged = %s,
                            c_free_gib_end = %s,
                            d_free_gib_end = %s,
                            duration_sec = %s
                        WHERE batch_id = %s;
                        """,
                        (
                            completed_cnt,
                            failed_count,
                            tot_raw,
                            tot_stg,
                            tot_rej,
                            tot_flg,
                            end_disk.c_free_gib,
                            end_disk.d_free_gib,
                            dur_batch,
                            batch_id,
                        ),
                    )
                conn.commit()
                raise

            end_disk = check_disk_space_guard(
                min_c_gib=self.config.min_c_free_gib,
                min_d_gib=self.config.min_d_free_gib,
                stage="pipeline_end",
            )
            dur_batch = round(time.perf_counter() - t_batch, 3)
            completed_cnt, tot_raw, tot_stg, tot_rej, tot_flg = self._compute_batch_totals(conn, batch_id)

            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    UPDATE {self.config.audit_schema}.staging_batches
                    SET finished_at = CURRENT_TIMESTAMP,
                        status = %s,
                        tables_completed = %s,
                        tables_failed = 0,
                        total_raw_rows = %s,
                        total_staged_rows = %s,
                        total_hard_rejected = %s,
                        total_soft_flagged = %s,
                        c_free_gib_end = %s,
                        d_free_gib_end = %s,
                        duration_sec = %s
                    WHERE batch_id = %s;
                    """,
                    (
                        status,
                        completed_cnt,
                        tot_raw,
                        tot_stg,
                        tot_rej,
                        tot_flg,
                        end_disk.c_free_gib,
                        end_disk.d_free_gib,
                        dur_batch,
                        batch_id,
                    ),
                )
            conn.commit()

        return BatchRunResult(
            batch_id=batch_id,
            status=status,
            tables_planned=len(selected),
            tables_completed=completed_cnt,
            tables_failed=failed_count,
            total_raw_rows=tot_raw,
            total_staged_rows=tot_stg,
            total_hard_rejected=tot_rej,
            total_soft_flagged=tot_flg,
            c_free_gib_start=start_disk.c_free_gib,
            c_free_gib_end=end_disk.c_free_gib,
            d_free_gib_start=start_disk.d_free_gib,
            d_free_gib_end=end_disk.d_free_gib,
            duration_sec=dur_batch,
            table_results=results,
        )
