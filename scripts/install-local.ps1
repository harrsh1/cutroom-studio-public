param()
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot)
New-Item -ItemType Directory -Path .runtime -Force | Out-Null
function Checked { if ($LASTEXITCODE -ne 0) { throw "Command failed ($LASTEXITCODE)" } }
function Archive($url, $sha, $to) {
    if (Test-Path $to) { return }
    $tmp = Join-Path $env:TEMP ("cutroom-" + [guid]::NewGuid() + ".zip")
    try {
        curl.exe -fLsS $url -o $tmp
        Checked
        if ((Get-FileHash $tmp).Hash -ne $sha) { throw "Archive digest mismatch: $url" }
        Expand-Archive $tmp $to
    } finally { Remove-Item $tmp -ErrorAction SilentlyContinue }
}
if (!(Test-Path .venv/Scripts/python.exe)) { python -m venv .venv; Checked }
& .venv/Scripts/python.exe -m pip install -r requirements-test.txt -c constraints.txt
Checked
npm.cmd ci --prefix frontend --no-audit --no-fund
Checked
npm.cmd install --prefix .runtime/tools '@embedded-postgres/windows-x64@19.0.0-beta.20' ffmpeg-static@5.3.0 ffprobe-static@3.1.0 --no-audit --no-fund
Checked
if (!(Test-Path .runtime/tools/node_modules/ffmpeg-static/ffmpeg.exe)) {
    Push-Location .runtime/tools/node_modules/ffmpeg-static
    try { node install.js; Checked } finally { Pop-Location }
}
Archive 'https://github.com/redis-windows/redis-windows/releases/download/8.12.2/Redis-8.12.2-Windows-x64-msys2.zip' '885BBE7C561448D65B7330A74B173A215A9003EF6299EAF765D6E0F9F775C16A' '.runtime/redis'
Archive 'https://github.com/andreiramani/pgvector_pgsql_windows/releases/download/1.0.0/vector.v1.0.0-pg19.zip' '6A6DF94DB813E7F72F651B1D47C66C73A8C65065A481E43CA81AD26075D773A7' '.runtime/vector'
Archive 'https://github.com/seaweedfs/seaweedfs/releases/download/4.57/windows_amd64.zip' '460B9256BFBB5CDB9C90010C3E171BE57D3695088FA2DDA8051770C091372525' '.runtime/seaweed'
$pg = (Resolve-Path .runtime/tools/node_modules/@embedded-postgres/windows-x64/native).Path
Copy-Item .runtime/vector/lib/vector.dll "$pg/lib/" -Force
Copy-Item .runtime/vector/share/extension/* "$pg/share/extension/" -Force
if (!(Test-Path .env)) { python scripts/local_settings.py; Checked }
& "$PSScriptRoot/install-free-media.ps1"
npm.cmd --prefix frontend run build
Checked
& "$PSScriptRoot/start-local.ps1"
