@echo off
:: ============================================================
:: Digikala Scraper — One-Click Start (Windows)
:: ============================================================
:: Double-click this file to install and start the scraper.
:: It will:
::   1. Install Python dependencies
::   2. Create a Windows Scheduled Task (runs on boot)
::   3. Start the scraper daemon
::
:: REQUIREMENTS:
::   - Python 3 installed and in PATH
::   - Run this as Administrator (right-click → Run as Administrator)
:: ============================================================

echo.
echo ==========================================
echo   Digikala Scraper — One-Click Start
echo ==========================================
echo.

:: Check if running as admin
net session >nul 2>&1
if %errorLevel% neq 0 (
    echo ❌ This needs Administrator privileges.
    echo.
    echo Right-click this file → "Run as administrator"
    echo.
    pause
    exit /b 1
)

:: Check Python
where python >nul 2>&1
if %errorLevel% neq 0 (
    where python3 >nul 2>&1
    if %errorLevel% neq 0 (
        echo ❌ Python not found.
        echo.
        echo Install Python 3 from https://python.org
        echo Make sure to check "Add Python to PATH" during install.
        echo.
        pause
        exit /b 1
    )
)

echo Starting setup...
echo.

:: Run the PowerShell setup script
powershell -ExecutionPolicy Bypass -File "%~dp0setup_task.ps1"

echo.
echo ==========================================
echo   Done! The scraper is now running.
echo ==========================================
echo.
echo   To edit products:  open products.csv
echo   To stop:           double-click scripts\stop.ps1
echo   To check status:   open Task Scheduler
echo.
pause
