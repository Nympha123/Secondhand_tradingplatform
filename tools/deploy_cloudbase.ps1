# 同步源码到 cloudrun/ 并部署到 CloudBase 云托管。
# 首次使用：npm install --prefix .cbtools @cloudbase/cli；然后 .\.cbtools\node_modules\.bin\tcb.cmd login
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

foreach ($d in "server", "common", "mobile") {
    if (Test-Path "cloudrun\$d") { Remove-Item "cloudrun\$d" -Recurse -Force }
    Copy-Item $d "cloudrun\$d" -Recurse
}
Copy-Item config.py "cloudrun\config.py" -Force
Get-ChildItem cloudrun -Recurse -Directory -Filter __pycache__ -ErrorAction SilentlyContinue |
    Remove-Item -Recurse -Force

$tcb = Join-Path $root ".cbtools\node_modules\.bin\tcb.cmd"
if (-not (Test-Path $tcb)) {
    throw "缺少 .cbtools（请先 npm install --prefix .cbtools @cloudbase/cli 并 tcb login）"
}
& $tcb cloudrun deploy -e campus-trade-hl-d1fcxfnb7a271212 --service-name campus-trade `
    --source .\cloudrun --port 8765 --force --wait
