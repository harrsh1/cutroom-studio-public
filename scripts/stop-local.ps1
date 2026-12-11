param([switch]$AppsOnly)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot)
if (!(Select-String -Path .env -Pattern "^ENVIRONMENT=['`"]?local['`"]?$" -Quiet)) { throw 'Not a local studio' }
$py=(Resolve-Path .venv/Scripts/python.exe).Path
$apps=Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object {
    $_.ExecutablePath -eq $py -and ($_.CommandLine -like '*backend.app.worker:celery*' -or $_.CommandLine -like '*uvicorn backend.app.main:app*')
}
foreach ($app in $apps) { taskkill.exe /PID $app.ProcessId /T /F | Out-Null }
if (!$AppsOnly) {
    $pg=(Resolve-Path .runtime/tools/node_modules/@embedded-postgres/windows-x64/native/bin).Path
    if (Test-Path .runtime/pgdata/postmaster.pid) { & "$pg/pg_ctl.exe" stop -D .runtime/pgdata -m fast }
    $line=(Select-String -Path .env -Pattern '^REDIS_PASSWORD=').Line
    $env:REDISCLI_AUTH=$line.Substring(15).Trim("'").Trim('"')
    try { & (Get-ChildItem .runtime/redis -Filter redis-cli.exe -Recurse).FullName -p 56379 shutdown save } finally { Remove-Item Env:REDISCLI_AUTH }
    $weed=(Resolve-Path .runtime/seaweed/weed.exe).Path
    Get-CimInstance Win32_Process -Filter "Name='weed.exe'" | Where-Object ExecutablePath -eq $weed | ForEach-Object { Stop-Process -Id $_.ProcessId }
}
