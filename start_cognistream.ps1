# Starts both CogniStream FastAPI Backend (port 8000) and Vite Frontend (port 5173)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "Starting CogniStream FastAPI backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
$backend = Start-Process -FilePath "$root\.venv\Scripts\python.exe" `
    -ArgumentList "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "8000" `
    -WorkingDirectory $root -PassThru

try {
    Write-Host "Starting CogniStream React + Tremor.js frontend on http://localhost:5173 ..." -ForegroundColor Green
    Push-Location "$root\frontend"
    & npm.cmd run dev
}
finally {
    Pop-Location
    if ($backend -and -not $backend.HasExited) {
        Write-Host "Stopping FastAPI backend..." -ForegroundColor Yellow
        Stop-Process -Id $backend.Id -Force
    }
}
