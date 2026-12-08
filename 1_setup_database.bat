@echo off
REM ============================================================
REM  KampusKar - create kampuskar_db and load the full SQL script
REM  Double-click this file. You only need the password you chose
REM  for the "postgres" user when you installed PostgreSQL.
REM ============================================================
setlocal
cd /d "%~dp0"
set "PGCLIENTENCODING=UTF8"

set "PGBIN="
for /d %%D in ("C:\Program Files\PostgreSQL\*") do (
    if exist "%%D\bin\psql.exe" set "PGBIN=%%D\bin"
)
if not defined PGBIN (
    echo.
    echo  PostgreSQL was not found in C:\Program Files\PostgreSQL.
    echo  Install PostgreSQL first, or load database\schema.sql with pgAdmin instead.
    echo.
    pause
    exit /b 1
)
echo.
echo  Using PostgreSQL in: %PGBIN%
echo.
set "PGPORT="
set /p "PGPORT=Type the port of your PostgreSQL server, or just press Enter for 5432: "
if not defined PGPORT set "PGPORT=5432"
set /p "PGPASSWORD=Type the password of the PostgreSQL user postgres and press Enter: "
echo.

echo  Step 1 of 2: creating the database kampuskar_db (skipped if it already exists)...
"%PGBIN%\createdb.exe" -h localhost -U postgres kampuskar_db 2>nul

echo  Step 2 of 2: creating the tables, triggers, views and procedures and loading the sample data...
"%PGBIN%\psql.exe" -h localhost -U postgres -d kampuskar_db -v ON_ERROR_STOP=1 -q -P pager=off -f database\schema.sql > database_setup_log.txt 2>&1
if errorlevel 1 (
    echo.
    echo  SOMETHING WENT WRONG. The last lines of database_setup_log.txt are:
    echo  ------------------------------------------------------------
    powershell -NoProfile -Command "Get-Content database_setup_log.txt -Tail 8"
    echo  ------------------------------------------------------------
    echo  If it says "password authentication failed", run this file again with the right password.
    echo.
    pause
    exit /b 1
)

echo.
echo  DONE. kampuskar_db is ready. Quick check:
"%PGBIN%\psql.exe" -h localhost -U postgres -d kampuskar_db -c "SELECT (SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = 'public' AND table_type = 'BASE TABLE') AS tables, (SELECT COUNT(*) FROM rides) AS rides, (SELECT COUNT(*) FROM users) AS users;"
echo  You should see 23 tables, 67 rides and 49 users.
echo  Now double-click 2_run_app.bat
echo.
pause
