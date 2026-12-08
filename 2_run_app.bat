@echo off
REM ============================================================
REM  KampusKar - install the Python packages (first time only)
REM  and start the application.
REM ============================================================
setlocal
cd /d "%~dp0"

set "PY=python"
where py >nul 2>nul && set "PY=py -3"

if not exist ".venv\Scripts\python.exe" (
    echo.
    echo  First run: creating a private Python environment in .venv ...
    %PY% -m venv .venv
    if errorlevel 1 (
        echo.
        echo  Python was not found. Install Python 3.11, 3.12 or 3.13 from https://www.python.org/downloads/
        echo  and tick "Add python.exe to PATH" on the first screen of the installer.
        echo.
        pause
        exit /b 1
    )
    echo  Installing PyQt6 and psycopg2 - this needs internet and takes a minute or two...
    ".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo.
        echo  The packages could not be installed. Check your internet connection and run this file again.
        rmdir /s /q .venv
        pause
        exit /b 1
    )
)

echo  Starting KampusKar...
".venv\Scripts\python.exe" main.py
if errorlevel 1 (
    echo.
    echo  The application stopped with an error - see the message above.
    pause
)
