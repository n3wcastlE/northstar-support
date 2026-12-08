$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (Test-Path '.venv\Scripts\python.exe') {
    & '.venv\Scripts\python.exe' scripts/start.py
} else {
    python scripts/start.py
}
