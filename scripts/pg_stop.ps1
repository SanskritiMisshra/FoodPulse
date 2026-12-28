# Cleanly stop local FoodPulse PostgreSQL 17 cluster
$ErrorActionPreference = "Stop"
$PgBin = "D:\PostgreSQL\17\pgsql\bin"
$PgData = "D:\FoodPulse\pgdata"

& "$PgBin\pg_ctl.exe" -D $PgData -m fast stop
