# Restart the already configured tunnel after starting the local studio.
$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot)
$origin=(& .venv/Scripts/python.exe -c "from backend.app.config import settings;c=settings();assert c.environment=='local' and c.origin==c.s3_public_endpoint and c.origin.startswith('https://') and c.s3_bucket=='cutroom';print(c.origin)")
if ($LASTEXITCODE) { throw 'Configure ORIGIN and S3_PUBLIC_ENDPOINT to the same public HTTPS origin first.' }
if (!(Test-Path .runtime/tunnel-agent.yml)) {throw 'Save your ngrok agent credential with scripts/setup-tunnel-token.ps1 first.'}
$exe=(Get-Command ngrok -ErrorAction SilentlyContinue).Source
if (!$exe) {$exe=(Get-ChildItem "$env:LOCALAPPDATA\Microsoft\WinGet\Packages\Ngrok.Ngrok*" -Recurse -Filter ngrok.exe | Select-Object -First 1).FullName}
if (!$exe -or !(Test-Path .runtime/caddy/caddy.exe)) {throw 'Install ngrok and the local Caddy binary first.'}
function StartOwned($file,$arguments,$label,$port) {
    $listeners=@(Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue)
    if ($listeners) {
        $saved=Get-Content ".runtime/$label.pid" -ErrorAction SilentlyContinue
        $process=Get-Process -Id $listeners[0].OwningProcess -ErrorAction Stop
        if ($process.Id -ne $saved -or $process.ProcessName -ne [IO.Path]::GetFileNameWithoutExtension($file)) {throw "Port $port is already in use."}
        return
    }
    $proc=Start-Process $file -ArgumentList $arguments -WindowStyle Hidden -PassThru -RedirectStandardOutput ".runtime/$label.out" -RedirectStandardError ".runtime/$label.err"
    $proc.Id | Set-Content ".runtime/$label.pid"
}
if ((Invoke-RestMethod http://127.0.0.1:8080/api/health).database -ne 'ready') {throw 'Start the local studio first.'}
StartOwned .runtime/caddy/caddy.exe 'run --config docker/Caddyfile.tunnel --adapter caddyfile' caddy-tunnel 58880
StartOwned $exe "http http://127.0.0.1:58880 --url=$origin --inspect=false --config=.runtime/tunnel-agent.yml --log=stdout" ngrok 54040
Write-Host "Studio: $origin | Meta redirect: $origin/api/oauth/callback"
