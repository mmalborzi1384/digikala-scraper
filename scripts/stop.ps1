# ============================================================
# Digikala Scraper — Windows Stop Script
# ============================================================
# Stops the running scraper daemon on Windows.
#
# Usage:
#   Double-click this file, OR:
#   powershell -ExecutionPolicy Bypass -File stop.ps1
#   powershell -ExecutionPolicy Bypass -File stop.ps1 -PidDir "C:\path\to\output"
# ============================================================

param(
    [string]$PidDir = ""
)

Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "  Digikala Scraper — Stop Daemon" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""

# Find PID file
$pidFile = $null

if ($PidDir -ne "") {
    $candidate = Join-Path $PidDir "daemon.pid"
    if (Test-Path $candidate) { $pidFile = $candidate }
} else {
    # Search common locations relative to this script
    $scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
    $projectDir = Split-Path -Parent $scriptDir

    $candidates = @(
        (Join-Path $projectDir "output\daemon.pid"),
        (Join-Path $projectDir "daemon.pid"),
        (Join-Path $projectDir ".\daemon.pid")
    )
    foreach ($c in $candidates) {
        if (Test-Path $c) {
            $pidFile = $c
            break
        }
    }
}

if (-not $pidFile) {
    Write-Host "❌ No daemon.pid found. Is the scraper running?" -ForegroundColor Red
    Write-Host ""
    Write-Host "If you started it as a Windows Service, use:" -ForegroundColor Yellow
    Write-Host "  Stop-ScheduledTask -TaskName 'DigikalaScraper'" -ForegroundColor Gray
    Write-Host ""
    exit 1
}

$pid = Get-Content $pidFile | ForEach-Object { [int]$_ }

if (-not $pid) {
    Write-Host "❌ PID file is empty. Removing stale file." -ForegroundColor Red
    Remove-Item $pidFile -Force
    exit 1
}

# Check if process is running
$process = Get-Process -Id $pid -ErrorAction SilentlyContinue

if ($process) {
    Write-Host "🛑 Stopping scraper daemon (PID $pid)..." -ForegroundColor Yellow

    # Try graceful stop first (SIGTERM equivalent)
    Stop-Process -Id $pid -Force -ErrorAction SilentlyContinue

    # Wait up to 5 seconds
    $waited = 0
    while ($waited -lt 10) {
        $still = Get-Process -Id $pid -ErrorAction SilentlyContinue
        if (-not $still) { break }
        Start-Sleep -Milliseconds 500
        $waited++
    }

    $still = Get-Process -Id $pid -ErrorAction SilentlyContinue
    if ($still) {
        Write-Host "⚠️  Force-killing process..." -ForegroundColor Yellow
        Stop-Process -Id $pid -Force -ErrorAction SilentlyContinue
    }

    Remove-Item $pidFile -Force -ErrorAction SilentlyContinue
    Write-Host "✅ Daemon stopped successfully." -ForegroundColor Green
} else {
    Write-Host "⚠️  Process $pid is not running. Removing stale PID file." -ForegroundColor Yellow
    Remove-Item $pidFile -Force -ErrorAction SilentlyContinue
}
