# Sync sources into cloudrun\ and deploy to CloudBase CloudRun (Windows PowerShell 5 compatible, ASCII only).
# Setup: npm install --prefix .cbtools @cloudbase/cli ; .\.cbtools\node_modules\.bin\tcb.cmd login
# Run:   powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\deploy_cloudbase.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

foreach ($d in "server", "common", "mobile", "seed_images") {
    if (Test-Path "cloudrun\$d") { Remove-Item "cloudrun\$d" -Recurse -Force }
    Copy-Item $d "cloudrun\$d" -Recurse
}
Copy-Item config.py "cloudrun\config.py" -Force
Get-ChildItem cloudrun -Recurse -Directory -Filter __pycache__ -ErrorAction SilentlyContinue |
    Remove-Item -Recurse -Force

$tcb = Join-Path $root ".cbtools\node_modules\.bin\tcb.cmd"
if (-not (Test-Path $tcb)) {
    throw "Missing .cbtools: run npm install --prefix .cbtools @cloudbase/cli and tcb login first"
}
& $tcb cloudrun deploy -e campus-trade-hl-d1fcxfnb7a271212 --service-name campus-trade `
    --source .\cloudrun --port 8765 --force --wait
