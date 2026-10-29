# ============================================================
# Digikala Scraper — Windows Service Setup (Task Scheduler)
# ============================================================
# Run this PowerShell script ONCE on your Windows VPS to
# install the scraper as a scheduled task that starts on boot.
#
# Usage (Run as Administrator):
#   powershell -ExecutionPolicy Bypass -File setup_task.ps1
#
# What it does:
#   1. Installs Python dependencies (playwright, chromium)
#   2. Creates a Windows Scheduled Task
#   3. Task runs at startup and repeats on your schedule
#
# To manage the task afterwards:
#   Get-ScheduledTask -TaskName "DigikalaScraper"
#   Stop-ScheduledTask  -TaskName "DigikalaScraper"
#   Start-ScheduledTask -TaskName "DigikalaScraper"
#   Unregister-ScheduledTask -TaskName "DigikalaScraper"
# ============================================================

# ── Configuration (edit these) ─────────────────────────────
$TaskName        = "DigikalaScraper"
$ScriptDir       = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectDir      = Split-Path -Parent $ScriptDir     # parent of scripts/
$PythonScript    = Join-Path $ProjectDir "digikala_scraper.py"
$InputCSV        = Join-Path $ProjectDir "products.csv"
$OutputBase      = Join-Path $ProjectDir "output\result"  # .json/.csv added automatically
$ScheduledTimes  = "8,14,20"                    # hours or HH.MM format
$OutputFormat    = "both"                        # json, csv, or both
$LogFile         = Join-Path $ProjectDir "output\scraper.log"
$PythonExe       = (Get-Command python3 -ErrorAction SilentlyContinue).Source
if (-not $PythonExe) {
    $PythonExe = (Get-Command python -ErrorAction SilentlyContinue).Source
}
# ───────────────────────────────────────────────────────────

Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "  Digikala Scraper — Windows Task Setup"   -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""

# ── Check Administrator ────────────────────────────────────
$isAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
    Write-Host "❌ This script needs Administrator privileges." -ForegroundColor Red
    Write-Host "   Right-click PowerShell → Run as Administrator" -ForegroundColor Yellow
    exit 1
}

if (-not $PythonExe) {
    Write-Host "❌ Python not found. Install Python3 first." -ForegroundColor Red
    exit 1
}
Write-Host "Python found: $PythonExe" -ForegroundColor Gray

# ── Step 1: Install dependencies ───────────────────────────
Write-Host "[1/4] Installing Python dependencies..." -ForegroundColor Yellow
& $PythonExe -m pip install playwright --quiet 2>$null
& $PythonExe -m playwright install chromium --quiet 2>$null
Write-Host "       ✅ Dependencies installed" -ForegroundColor Green

# ── Step 2: Remove old task if exists ──────────────────────
Write-Host "[2/4] Creating scheduled task..." -ForegroundColor Yellow
$existing = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
if ($existing) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    Write-Host "       Removed existing task" -ForegroundColor Gray
}

# ── Step 3: Create the scheduled task ──────────────────────
# Action: run the scraper daemon
$action = New-ScheduledTaskAction `
    -Execute $PythonExe `
    -Argument "`"$PythonScript`" --input `"$InputCSV`" --output `"$OutputBase`" --times $ScheduledTimes --format $OutputFormat" `
    -WorkingDirectory $ProjectDir

# Trigger 1: At system startup (survives reboots!)
$triggerBoot = New-ScheduledTaskTrigger -AtStartup

# Trigger 2: At log on (in case startup didn't fire)
$triggerLogon = New-ScheduledTaskTrigger -AtLogOn

# Settings
$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -RestartCount 3 `
    -RestartInterval (New-TimeSpan -Minutes 1) `
    -ExecutionTimeLimit (New-TimeSpan -Days 365) `
    -MultipleInstances IgnoreNew

# Register the task (runs as SYSTEM to survive reboots)
Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $action `
    -Trigger @($triggerBoot, $triggerLogon) `
    -Settings $settings `
    -Description "Digikala Product Price Scraper Daemon - runs at scheduled times daily" `
    -RunLevel Highest `
    -User "SYSTEM" `
    -Force | Out-Null

Write-Host "       ✅ Task created: $TaskName" -ForegroundColor Green

# ── Step 4: Start the task ─────────────────────────────────
Write-Host "[3/4] Starting task..." -ForegroundColor Yellow
Start-ScheduledTask -TaskName $TaskName
Start-Sleep -Seconds 2

$taskInfo = Get-ScheduledTask -TaskName $TaskName
if ($taskInfo.State -eq "Running") {
    Write-Host "       ✅ Task is running!" -ForegroundColor Green
} else {
    Write-Host "       ⚠️  Task registered but state: $($taskInfo.State)" -ForegroundColor Yellow
}

# ── Step 5: Create log file ────────────────────────────────
Write-Host "[4/4] Setting up log file..." -ForegroundColor Yellow
if (-not (Test-Path $LogFile)) {
    New-Item -ItemType File -Path $LogFile -Force | Out-Null
}
Write-Host "       ✅ Log file: $LogFile" -ForegroundColor Green

# ── Done ────────────────────────────────────────────────────
Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "  ✅ Setup Complete!"                      -ForegroundColor Green
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "  Task:     $TaskName"
Write-Host "  Input:    $InputCSV"
Write-Host "  Output:   $OutputBase (+.$OutputFormat)"
Write-Host "  Schedule: $ScheduledTimes"
Write-Host "  Logs:     $LogFile"
Write-Host ""
Write-Host "  Commands:" -ForegroundColor Yellow
Write-Host "    Get-ScheduledTask -TaskName `"$TaskName`""
Write-Host "    Stop-ScheduledTask  -TaskName `"$TaskName`""
Write-Host "    Start-ScheduledTask -TaskName `"$TaskName`""
Write-Host "    Unregister-ScheduledTask -TaskName `"$TaskName`""
Write-Host ""
Write-Host "  To change schedule, edit setup_task.ps1 and re-run it." -ForegroundColor Gray
Write-Host ""
