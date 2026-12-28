# Start local FoodPulse PostgreSQL 17 cluster strictly on D: drive
$ErrorActionPreference = "Stop"
$PgBin = "D:\PostgreSQL\17\pgsql\bin"
$PgData = "D:\FoodPulse\pgdata"
$PgLog = "D:\FoodPulse\pg_logs\pg_ctl.log"

New-Item -ItemType Directory -Force -Path "D:\FoodPulse\pg_logs" | Out-Null
& "$PgBin\pg_ctl.exe" -D $PgData status 2>$null
if ($LASTEXITCODE -eq 0) {
    Write-Output "PostgreSQL 17 is already running on D:\FoodPulse\pgdata."
} else {
    & "$PgBin\pg_ctl.exe" -D $PgData -l $PgLog -w start
}
