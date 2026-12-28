# FoodPulse — Environment Relocation & Disk Space Remediation Log

- **Date:** 2026-12-28 (local time ~03:55–04:05 IST)
- **Scope Approved:** Tier 1 + Tier 2 (Zero NTFS directory junctions; native environment variables, application configuration, and verified regenerable caches only)
- **Objective:** Relocate eligible FoodPulse/Python/developer caches from `C:` to `D:` to resolve the `0.00 GB` free `C:` drive blocker and satisfy the Phase 3 Mandatory Preflight requirement (`≥ 10.00 GB` free on `C:`).

---

## 1. Before vs. After Disk Space

| Drive | Before Used | Before Free | After Used | After Free | Total | Net Change on Free Space |
|---|---:|---:|---:|---:|---:|---:|
| **`C:`** | `120.000 GB` | **`0.000 GB`** (`0` bytes) | `109.888 GB` | **`10.112 GB`** (`10,857,291,776` bytes) | `120.000 GB` | **`+10.112 GB`** |
| **`D:`** | `130.220 GB` | `211.008 GB` | `135.174 GB` | **`206.053 GB`** (`221,247,946,752` bytes) | `341.228 GB` | `-4.955 GB` |

*(Note: `~5.16 GB` of the `10.11 GB` reclaimed on `C:` came from deleting verified regenerable caches; `~4.96 GB` was relocated verbatim to `D:\DevCaches\` with pre-deletion file-count verification.)*

---

## 2. Complete Record of Relocations & Cache Cleanups

### Tier 1 — FoodPulse, Python & Temp Relocations (All Verified Copy → Remove)

| # | Original Path on `C:` | Action | Destination on `D:` | Verification |
|---|---|---|---|---|
| 1.1 | `C:\Users\sansk\AppData\Local\pip\cache` | Relocated (`robocopy /E`) | `D:\DevCaches\pip\cache` | `1,689 / 1,689` files verified (`robocopy` exit `1`) |
| 1.2 | `C:\Users\sansk\AppData\Local\Temp\{vscode-stable-user-x64, pytest-of-sansk, node-compile-cache}` | Cleaned verified stale temp caches | Future user temp redirected to `D:\Temp` | Source subdirs removed; locked OS temp files untouched |
| 1.3 | `C:\Users\sansk\AppData\Roaming\Python` | Relocated (`robocopy /E`) | `D:\DevCaches\python-user` | `46,231 / 46,231` files verified (`robocopy` exit `1`) |
| 1.4 | `C:\Users\sansk\.matplotlib` | Relocated (`robocopy /E`) | `D:\DevCaches\matplotlib` | `3 / 3` files verified |
| 1.5 | `C:\Users\sansk\.ipython` | Relocated (`robocopy /E`) | `D:\DevCaches\ipython` | `2 / 2` files verified |
| 1.6 | `C:\Users\sansk\.jupyter` | Relocated (`robocopy /E`) | `D:\DevCaches\jupyter` | `3 / 3` files verified |

### Tier 2 — Safe Developer & Tool Caches (Zero Junctions; Target Apps Verified Closed First)

| # | Original Path on `C:` | Action | Destination / Config on `D:` | Verification |
|---|---|---|---|---|
| 2.1 | `C:\Users\sansk\AppData\Local\Microsoft\vscode-cpptools\ipch` | Cleaned verified regenerable C/C++ `.ipch` cache (`2.323 GB`) | Configured `"C_Cpp.intelliSenseCachePath": "D:\\DevCaches\\vscode-cpptools-ipch"` | VS Code closed; `settings.json` backed up to `D:\DevCaches\config-backups\vscode_settings.json.bak` and validated as JSON |
| 2.2 | `C:\Users\sansk\AppData\Roaming\Code\CachedExtensionVSIXs\*` & `Code\Crashpad\{reports,attachments}\*` | Cleaned verified regenerable `.vsix` download cache & crash dumps (`2.435 GB`) | N/A (installed extensions intact in `C:\Users\sansk\.vscode\extensions`) | VS Code closed |
| 2.3 | `C:\Users\sansk\.cache\puppeteer` | Relocated (`robocopy /E`) | `D:\DevCaches\cache\puppeteer` | `598 / 598` files verified (`robocopy` exit `1`) |
| 2.4 | `C:\Users\sansk\AppData\Local\pnpm-cache` | Relocated (`robocopy /E`) | `D:\DevCaches\pnpm-cache` | `44,881` files copied (`robocopy` exit `1`); long-path source removed via `\\?\` prefix; `pnpm config set cache-dir` updated |
| 2.5 | `C:\Users\sansk\AppData\Local\ms-playwright` | Relocated (`robocopy /E`) | `D:\DevCaches\ms-playwright` | `606 / 606` files verified (`robocopy` exit `1`) |
| 2.6 | `C:\Users\sansk\AppData\Local\{arduino-ide-updater, @opencodedesktop-updater, @hackerrankdesktop-app-updater, @opencode-aidesktop-updater}` | Cleaned verified downloaded `.exe` updater installer caches (`0.990 GB`) | N/A (apps recreate on next update check) | All 4 apps verified closed before cleanup |

### Explicitly Skipped / Preserved (Safety Conditions)

- `C:\Users\sansk\AppData\Local\antigravity-updater` (`0.267 GB`): **Skipped** because Antigravity IDE was actively running (23 processes).
- `C:\Users\sansk\.cache\codex-runtimes` (`1.302 GB`): **Left untouched** — no native env var confirmed and `C:` already exceeded `10.00 GB` free without using any directory junction.
- **Protected Assets Verified Untouched:** `C:\Python314`, `C:\Users\sansk\.gemini`, `C:\Users\sansk\.kaggle`, `C:\Users\sansk\.vscode\extensions`, all Windows system directories (`C:\Windows`, `C:\Program Files*`, `C:\ProgramData`), personal files/OneDrive, and all FoodPulse raw CSVs, PostgreSQL cluster (`D:\FoodPulse\pgdata`), and backups (`D:\FoodPulse\backups`).

---

## 3. Environment Variable & Configuration Changes

### Persisted Windows User Environment Variables

| Variable | New Value |
|---|---|
| `TEMP` | `D:\Temp` |
| `TMP` | `D:\Temp` |
| `PIP_CACHE_DIR` | `D:\DevCaches\pip\cache` |
| `PYTHONUSERBASE` | `D:\DevCaches\python-user` |
| `MPLCONFIGDIR` | `D:\DevCaches\matplotlib` |
| `IPYTHONDIR` | `D:\DevCaches\ipython` |
| `JUPYTER_DATA_DIR` | `D:\DevCaches\jupyter` |
| `PUPPETEER_CACHE_DIR` | `D:\DevCaches\cache\puppeteer` |
| `PLAYWRIGHT_BROWSERS_PATH` | `D:\DevCaches\ms-playwright` |

### Application Configurations Updated

1. **VS Code (`C:\Users\sansk\AppData\Roaming\Code\User\settings.json`):**
   - Added `"C_Cpp.intelliSenseCachePath": "D:\\DevCaches\\vscode-cpptools-ipch"`.
   - Backup stored at `D:\DevCaches\config-backups\vscode_settings.json.bak`.
2. **pnpm (`pnpm config set cache-dir`):**
   - Set `cache-dir = D:\DevCaches\pnpm-cache` (alongside existing `store-dir = D:\.pnpm-store\v10`).

---

## 4. Post-Relocation Tool & Phase 3 Preflight Verification

| Component / Gate | Verification Command / Check | Result |
|---|---|---|
| **Base Python** | `C:\Python314\python.exe --version` & `python -m site` | **PASS** — `Python 3.14.0`, `user-base = D:\DevCaches\python-user`, `user-site = D:\DevCaches\python-user\Python314\site-packages` |
| **FoodPulse `.venv`** | `pandas`, `numpy`, `psycopg`, `matplotlib`, `openpyxl` import | **PASS** — `Python 3.14.0`, `pandas 3.1.2`, `psycopg 3.3.11`, `matplotlib.get_configdir() = D:\DevCaches\matplotlib` |
| **pip** | `pip --version` & `pip cache dir` | **PASS** — `pip 26.3.1`, cache dir = `d:\devcaches\pip\cache` |
| **Node.js & pnpm** | `node --version`, `pnpm --version`, `pnpm config get cache-dir` | **PASS** — `node v24.11.0`, `pnpm 10.28.0`, `cache-dir = D:\DevCaches\pnpm-cache` *(Note: pre-existing `D:\npm.ps1` reports missing `D:\node_modules\npm\bin\npm-prefix.js` — unrelated to relocation and untouched)* |
| **VS Code** | `code --version`, JSON parse of `settings.json`, `.vscode\extensions` | **PASS** — `VS Code 1.151.0`, valid JSON, extensions intact |
| **Antigravity IDE** | Active process check + `.gemini` & `antigravity-updater` intact | **PASS** — 23 processes running, `.gemini` & `antigravity-updater` untouched |
| **Phase 3 Gate: `C:` Free Space** | Target `≥ 10.00 GB` free | **PASS** — **`10.112 GB` free** (`10,857,291,776` bytes) |
| **Phase 3 Gate: `D:` Free Space** | Available space for staging & WAL | **PASS** — **`206.053 GB` free** |
| **Phase 3 Gate: PostgreSQL 17** | `pg_ctl -D D:\FoodPulse\pgdata status` | **PASS** — Running (`PID 17436`, exit `0`) |
| **Phase 3 Gate: `foodpulse` DB & 44 `raw` Tables** | Live row counts vs. `source_inventory.csv` | **PASS** — `PostgreSQL 17.12`, **44 / 44 tables**, **`14,486,962` rows**, `0` mismatches, `0` staging tables |
| **Phase 3 Gate: Phase 2 Backup** | `pg_restore -l` on `foodpulse_phase2_20261228_030737.dump` | **PASS** — `180.18 MiB`, exit `0`, `357` TOC lines |
| **Raw Archive Immutability** | SHA-256 of `restaurant-food-delivery-database.zip` | **PASS** — Matches canonical SHA-256 (`0e4bb5b7...d417224`) |

---

## 5. Readiness Decision

**ALL PHASE 3 MANDATORY PREFLIGHT CHECKS PASSED (NO BYPASSES).** The environment is ready to begin Phase 3 (`raw → staging → validation`) upon confirmation. *(Note: `C:` currently sits at `10.112 GB` free; new terminals/apps will pick up `TEMP=D:\Temp` and `PIP_CACHE_DIR=D:\DevCaches\pip\cache` automatically so `C:` remains protected.)*


---

## 6. Stage 2 Controlled Cleanup & Android SDK Relocation (Pre-Phase 5 — 2026-12-28)

- **Objective:** Increase `C:` free space from `9.130 GiB` → `≥ 14.00 GiB` (preferred `≥ 16.00 GiB`) so official Microsoft Power BI Desktop x64 installation and runtime cache keep `C:` safely above `8.00 GiB`.
- **Recycle Bin Status:** **UNTOUCHED** (`C:\$Recycle.Bin` not modified).

### Stage 2 Relocations & Cleanups Completed

| # | Original Path on `C:` | Action | Destination / Config on `D:` | Verification |
|---|---|---|---|---|
| S2.1 | `C:\Users\sansk\Downloads\{VSCodeUserSetup-x64-1.136.1.exe, Antigravity.exe, Antigravity-x64.exe}` | SHA-256 verified copy → remove (`0.523 GiB`) | `D:\Installers\` | Exact SHA-256 match on `3/3` files before removal |
| S2.2 | `C:\Users\sansk\.nuget\packages` | Verified copy → remove (`0.327 GiB`) | `D:\DevCaches\nuget\packages` + User env `NUGET_PACKAGES` | `733/733` files, `351,586,305 / 351,586,305` bytes; `dotnet nuget locals global-packages --list` verified |
| S2.3 | Closed-app caches (`vscode-cpptools`, Brave `Cache`/`Code Cache`, `Arduino15\staging`, `Code`/`Cursor` `CachedData`) | Cleaned verified regenerable caches (`1.099 GiB`) | N/A | All target apps verified closed beforehand |
| S2.4 | `C:\Users\sansk\AppData\Local\Android\Sdk` | Verified copy → remove (`5.886 GiB`) | `D:\DevSDKs\Android\Sdk` + User env `ANDROID_HOME` & `ANDROID_SDK_ROOT` | `26,212/26,212` files, `6,320,425,184 / 6,320,425,184` bytes; SHA-256 verified on `adb.exe` & `emulator.exe`; `adb version` & `emulator -version` executed cleanly from `D:` |
| S2.5 | `C:\Users\sansk\AppData\Roaming\Google\AndroidStudio2022.3\options\{jdk.table.xml, other.xml}` | Backed up to `D:\DevCaches\config-backups\android_studio_2022_3\` & updated SDK path | Points to `D:\DevSDKs\Android\Sdk` | Validated via `xml.etree.ElementTree` |
| S2.6 | `C:\Users\sansk\AppData\Local\Google\AndroidStudio2022.3` | Cleaned obsolete IDE cache (`0.203 GiB`) | N/A | Android Studio not installed/running |

### Stage 2 Post-Cleanup Disk & Integrity Verification

- **`C:` Free Space:** **`17.234 GiB`** (`18,505,199,616` bytes — **exceeds both `14 GiB` minimum and `16 GiB` preferred target**)
- **`D:` Free Space:** **`197.788 GiB`**
- **Tools Verified:** `dotnet 10.0.200` (`global-packages = D:\DevCaches\nuget\packages`), `adb 34.0.5` & `emulator 32.1.15.0` from `D:\DevSDKs\Android\Sdk`, Python `3.14.0`, `pip`, `node v24.11.0`, `pnpm 10.28.0`, `VS Code 1.151.0`, `Antigravity IDE`.
- **FoodPulse Integrity:** PostgreSQL `17.12` running on `D:\FoodPulse\pgdata`, `raw` `44/44` (`14,486,962` rows), `staging` `17/17` (`6,195,886` rows), `analytics` `22/22` readable by `foodpulse_bi_ro`, raw archive SHA-256 intact.
