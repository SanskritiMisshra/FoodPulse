"""Phase 4 Analytics Star Schema Builder (`staging -> analytics`).

Executes the ordered Phase 4 SQL scripts (06..10) with transaction safety,
runtime disk-space guarding, per-object audit logging, and idempotent reruns.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path

from foodpulse.staging.config import check_disk_space_guard
from foodpulse.warehouse.config import WarehouseConfig, setup_logging
from foodpulse.warehouse.db import get_connection

ANALYTICS_DIMENSIONS: tuple[str, ...] = (
    "dim_date",
    "dim_restaurant",
    "dim_branch",
    "dim_customer",
    "dim_category",
    "dim_product",
    "dim_payment_method",
    "dim_coupon",
    "dim_delivery_zone",
)

ANALYTICS_FACTS: tuple[str, ...] = (
    "fact_order",
    "fact_order_item",
    "fact_payment",
    "fact_review",
)

ANALYTICS_VIEWS: tuple[str, ...] = (
    "vw_executive_kpi_summary",
    "vw_daily_revenue",
    "vw_monthly_revenue",
    "vw_order_volume_and_status",
    "vw_product_category_performance",
    "vw_branch_performance",
    "vw_payment_method_analysis",
    "vw_coupon_discount_analysis",
    "vw_review_analysis",
)


@dataclass(slots=True)
class AnalyticsObjectLog:
    object_type: str  # DIMENSION, FACT, VIEW
    target_table: str
    source_row_count: int
    loaded_row_count: int
    reconciled: bool
    duration_sec: float
    status: str


@dataclass(slots=True)
class AnalyticsBuildResult:
    batch_id: int
    status: str
    dimensions_loaded: int
    facts_loaded: int
    views_created: int
    total_dimension_rows: int
    total_fact_rows: int
    c_free_gib_start: float
    c_free_gib_end: float
    d_free_gib_start: float
    d_free_gib_end: float
    duration_sec: float
    object_logs: list[AnalyticsObjectLog] = field(default_factory=list)


class AnalyticsBuilder:
    """Orchestrates idempotent staging -> analytics Star Schema & BI view builds."""

    def __init__(
        self,
        config: WarehouseConfig | None = None,
        min_c_free_gib: float = 8.0,
        min_d_free_gib: float = 10.0,
        work_mem_mb: int = 128,
    ) -> None:
        self.config = config or WarehouseConfig.from_env()
        self.min_c_free_gib = min_c_free_gib
        self.min_d_free_gib = min_d_free_gib
        self.work_mem_mb = work_mem_mb
        self.logger = setup_logging()

    def _sql_path(self, filename: str) -> Path:
        path = self.config.sql_dir / filename
        if not path.exists():
            raise FileNotFoundError(f"Required Phase 4 SQL script not found: {path}")
        return path

    def apply_schema_ddl(self) -> None:
        """Apply sql/06_create_analytics_schema.sql idempotently as admin."""
        check_disk_space_guard(self.min_c_free_gib, self.min_d_free_gib, stage="phase4_ddl")
        sql_text = self._sql_path("06_create_analytics_schema.sql").read_text(encoding="utf-8")
        with get_connection(self.config, role="admin") as conn:
            with conn.cursor() as cur:
                cur.execute(sql_text)
            conn.commit()
        self.logger.info("Applied analytics & audit DDL from 06_create_analytics_schema.sql")

    def build(self, apply_ddl: bool = True, notes: str = "Phase 4 staging->analytics build") -> AnalyticsBuildResult:
        """Execute full idempotent build: DDL -> Dimensions -> Facts -> Constraints/Indexes -> Views."""
        start_disk = check_disk_space_guard(self.min_c_free_gib, self.min_d_free_gib, stage="phase4_start")
        t_start = time.perf_counter()

        if apply_ddl:
            self.apply_schema_ddl()

        # Start audit batch
        with get_connection(self.config, role="etl") as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO audit.analytics_batches (
                        status, c_free_gib_start, d_free_gib_start, notes
                    )
                    VALUES ('RUNNING', %s, %s, %s)
                    RETURNING batch_id;
                    """,
                    (start_disk.c_free_gib, start_disk.d_free_gib, notes),
                )
                batch_id = int(cur.fetchone()[0])
            conn.commit()

        object_logs: list[AnalyticsObjectLog] = []
        try:
            # 1. Load Dimensions (idempotent ON CONFLICT DO UPDATE)
            check_disk_space_guard(self.min_c_free_gib, self.min_d_free_gib, stage="phase4_dimensions")
            t_dim = time.perf_counter()
            dim_sql = self._sql_path("07_load_analytics_dimensions.sql").read_text(encoding="utf-8")
            with get_connection(self.config, role="etl") as conn:
                with conn.cursor() as cur:
                    cur.execute(f"SET LOCAL work_mem = '{self.work_mem_mb}MB';")
                    cur.execute(dim_sql)
                conn.commit()
            dim_dur = round(time.perf_counter() - t_dim, 3)
            self.logger.info("Loaded 9 conformed dimensions in %.2fs", dim_dur)

            # 2. Load Facts (idempotent TRUNCATE + INSERT with exact batch_id)
            check_disk_space_guard(self.min_c_free_gib, self.min_d_free_gib, stage="phase4_facts")
            t_fact = time.perf_counter()
            fact_sql = self._sql_path("08_load_analytics_facts.sql").read_text(encoding="utf-8")
            with get_connection(self.config, role="etl") as conn:
                with conn.cursor() as cur:
                    cur.execute(f"SET LOCAL work_mem = '{self.work_mem_mb}MB';")
                    cur.execute(fact_sql.replace("%(batch_id)s", str(int(batch_id))))
                conn.commit()
            fact_dur = round(time.perf_counter() - t_fact, 3)
            self.logger.info("Loaded 4 fact tables in %.2fs", fact_dur)

            # 3. Apply Star Schema Foreign Keys, Analytical Indexes & ANALYZE (as admin)
            check_disk_space_guard(self.min_c_free_gib, self.min_d_free_gib, stage="phase4_constraints")
            t_idx = time.perf_counter()
            idx_sql = self._sql_path("09_add_analytics_constraints_and_indexes.sql").read_text(encoding="utf-8")
            with get_connection(self.config, role="admin") as conn:
                with conn.cursor() as cur:
                    cur.execute(f"SET LOCAL maintenance_work_mem = '{self.work_mem_mb * 2}MB';")
                    cur.execute(idx_sql)
                conn.commit()
            idx_dur = round(time.perf_counter() - t_idx, 3)
            self.logger.info("Applied Star Schema FKs, indexes & ANALYZE in %.2fs", idx_dur)

            # 4. Create 9 BI-Ready Reporting Views & Grant BI Read-Only SELECT (as admin)
            check_disk_space_guard(self.min_c_free_gib, self.min_d_free_gib, stage="phase4_views")
            t_view = time.perf_counter()
            view_sql = self._sql_path("10_create_analytics_views.sql").read_text(encoding="utf-8")
            with get_connection(self.config, role="admin") as conn:
                with conn.cursor() as cur:
                    cur.execute(view_sql)
                conn.commit()
            view_dur = round(time.perf_counter() - t_view, 3)
            self.logger.info("Created 9 BI-ready analytics views & grants in %.2fs", view_dur)

            # 5. Record exact row counts per dimension, fact, and view into audit.analytics_table_logs
            expected_dim_sql: dict[str, str] = {
                "dim_date": "SELECT 427;",  # 426 calendar days (2025-11-01..2026-12-31) + -1 sentinel
                "dim_restaurant": "SELECT 1;",
                "dim_branch": "SELECT COUNT(*) + 1 FROM staging.stg_branches;",
                "dim_customer": "SELECT COUNT(*) + 1 FROM staging.stg_customers;",
                "dim_category": "SELECT COUNT(*) FROM staging.stg_categories;",
                "dim_product": "SELECT COUNT(*) FROM staging.stg_products;",
                "dim_payment_method": "SELECT COUNT(DISTINCT method) FROM staging.stg_payments;",
                "dim_coupon": "SELECT COUNT(*) + 1 FROM staging.stg_coupons;",
                "dim_delivery_zone": "SELECT COUNT(*) + 1 FROM staging.stg_delivery_zones;",
            }
            expected_fact_sql: dict[str, str] = {
                "fact_order": "SELECT COUNT(*) FROM staging.stg_orders;",
                "fact_order_item": "SELECT COUNT(*) FROM staging.stg_order_items;",
                "fact_payment": "SELECT COUNT(*) FROM staging.stg_payments;",
                "fact_review": "SELECT COUNT(*) FROM staging.stg_reviews;",
            }

            with get_connection(self.config, role="etl") as conn:
                with conn.cursor() as cur:
                    for dim in ANALYTICS_DIMENSIONS:
                        cur.execute(expected_dim_sql[dim])
                        src_cnt = int(cur.fetchone()[0])
                        cur.execute(f'SELECT COUNT(*) FROM analytics."{dim}";')
                        ld_cnt = int(cur.fetchone()[0])
                        rec = src_cnt == ld_cnt
                        object_logs.append(
                            AnalyticsObjectLog("DIMENSION", f"analytics.{dim}", src_cnt, ld_cnt, rec, dim_dur, "SUCCESS")
                        )

                    for fact in ANALYTICS_FACTS:
                        cur.execute(expected_fact_sql[fact])
                        src_cnt = int(cur.fetchone()[0])
                        cur.execute(f'SELECT COUNT(*) FROM analytics."{fact}";')
                        ld_cnt = int(cur.fetchone()[0])
                        rec = src_cnt == ld_cnt
                        object_logs.append(
                            AnalyticsObjectLog("FACT", f"analytics.{fact}", src_cnt, ld_cnt, rec, fact_dur, "SUCCESS")
                        )

                    for vw in ANALYTICS_VIEWS:
                        cur.execute(f'SELECT COUNT(*) FROM analytics."{vw}";')
                        v_cnt = int(cur.fetchone()[0])
                        object_logs.append(
                            AnalyticsObjectLog("VIEW", f"analytics.{vw}", v_cnt, v_cnt, v_cnt > 0, view_dur, "SUCCESS")
                        )

                    for obj in object_logs:
                        cur.execute(
                            """
                            INSERT INTO audit.analytics_table_logs (
                                batch_id, object_type, target_table,
                                source_row_count, loaded_row_count, reconciled, duration_sec, status
                            )
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s);
                            """,
                            (
                                batch_id,
                                obj.object_type,
                                obj.target_table,
                                obj.source_row_count,
                                obj.loaded_row_count,
                                obj.reconciled,
                                obj.duration_sec,
                                obj.status,
                            ),
                        )

                    end_disk = check_disk_space_guard(self.min_c_free_gib, self.min_d_free_gib, stage="phase4_end")
                    total_dur = round(time.perf_counter() - t_start, 3)
                    tot_dim_rows = sum(o.loaded_row_count for o in object_logs if o.object_type == "DIMENSION")
                    tot_fact_rows = sum(o.loaded_row_count for o in object_logs if o.object_type == "FACT")

                    cur.execute(
                        """
                        UPDATE audit.analytics_batches
                        SET finished_at = CURRENT_TIMESTAMP,
                            status = 'COMPLETED',
                            dimensions_loaded = %s,
                            facts_loaded = %s,
                            views_created = %s,
                            total_dimension_rows = %s,
                            total_fact_rows = %s,
                            c_free_gib_end = %s,
                            d_free_gib_end = %s,
                            duration_sec = %s
                        WHERE batch_id = %s;
                        """,
                        (
                            len(ANALYTICS_DIMENSIONS),
                            len(ANALYTICS_FACTS),
                            len(ANALYTICS_VIEWS),
                            tot_dim_rows,
                            tot_fact_rows,
                            end_disk.c_free_gib,
                            end_disk.d_free_gib,
                            total_dur,
                            batch_id,
                        ),
                    )
                conn.commit()

            return AnalyticsBuildResult(
                batch_id=batch_id,
                status="COMPLETED",
                dimensions_loaded=len(ANALYTICS_DIMENSIONS),
                facts_loaded=len(ANALYTICS_FACTS),
                views_created=len(ANALYTICS_VIEWS),
                total_dimension_rows=tot_dim_rows,
                total_fact_rows=tot_fact_rows,
                c_free_gib_start=start_disk.c_free_gib,
                c_free_gib_end=end_disk.c_free_gib,
                d_free_gib_start=start_disk.d_free_gib,
                d_free_gib_end=end_disk.d_free_gib,
                duration_sec=total_dur,
                object_logs=object_logs,
            )

        except Exception as exc:
            end_disk = check_disk_space_guard(0.0, 0.0, stage="phase4_failed")
            total_dur = round(time.perf_counter() - t_start, 3)
            with get_connection(self.config, role="etl") as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        UPDATE audit.analytics_batches
                        SET finished_at = CURRENT_TIMESTAMP,
                            status = 'FAILED',
                            c_free_gib_end = %s,
                            d_free_gib_end = %s,
                            duration_sec = %s,
                            notes = COALESCE(notes, '') || %s
                        WHERE batch_id = %s;
                        """,
                        (end_disk.c_free_gib, end_disk.d_free_gib, total_dur, f" | ERROR: {str(exc)[:500]}", batch_id),
                    )
                conn.commit()
            raise
