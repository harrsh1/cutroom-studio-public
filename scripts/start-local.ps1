param()
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot)
$settings = @{}
Get-Content .env | ForEach-Object {
    if ($_ -match '^([A-Z_0-9]+)=(.*)$') { $settings[$matches[1]]=$matches[2].Trim().Trim("'").Trim('"') }
}
if ($settings.ENVIRONMENT -ne 'local') { throw 'This launcher requires the generated local configuration.' }
function Listening($port) { return [bool](Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue) }
function Launch($exe,$arguments,$name) {
    $process=Start-Process $exe -ArgumentList $arguments -WindowStyle Hidden -PassThru -RedirectStandardError ".runtime/$name.log" -RedirectStandardOutput ".runtime/$name.out"
    $process.Id | Set-Content ".runtime/$name.pid" -Encoding ascii
}
$py=(Resolve-Path .venv/Scripts/python.exe).Path
$pg=(Resolve-Path .runtime/tools/node_modules/@embedded-postgres/windows-x64/native/bin).Path
if (!(Test-Path .runtime/pgdata/PG_VERSION)) {
    [IO.File]::WriteAllText("$pwd/.runtime/init.pass",$settings.POSTGRES_PASSWORD)
    try {
        & "$pg/initdb.exe" -U studio -D .runtime/pgdata --pwfile=.runtime/init.pass --auth=scram-sha-256 --encoding=UTF8 --locale=C
        if ($LASTEXITCODE) { throw "PostgreSQL initialization failed" }
    } finally { Remove-Item .runtime/init.pass }
}
if (!(Listening 55432)) { Launch "$pg/postgres.exe" '-D .runtime/pgdata -h 127.0.0.1 -p 55432' postgres }
if (!(Listening 56379)) {
    "bind 127.0.0.1`nport 56379`nrequirepass $($settings.REDIS_PASSWORD)`ndir .runtime`nappendonly yes" | Set-Content .runtime/redis.conf -Encoding ascii
    Launch (Get-ChildItem .runtime/redis -Filter redis-server.exe -Recurse).FullName '.runtime/redis.conf' redis
}
if (!(Listening 59000)) {
    $oldUser=$env:AWS_ACCESS_KEY_ID
    $oldPass=$env:AWS_SECRET_ACCESS_KEY
    try {
        $env:AWS_ACCESS_KEY_ID=$settings.S3_ACCESS_KEY
        $env:AWS_SECRET_ACCESS_KEY=$settings.S3_SECRET_KEY
        Launch .runtime/seaweed/weed.exe 'mini -dir=.runtime/objects -ip=127.0.0.1 -ip.bind=127.0.0.1 -s3.port=59000 -bucket=cutroom -admin.ui=false' storage
    } finally {
        $env:AWS_ACCESS_KEY_ID=$oldUser
        $env:AWS_SECRET_ACCESS_KEY=$oldPass
    }
}
& $py -m alembic upgrade head
if ($LASTEXITCODE) { throw 'Database migration failed; see .runtime/postgres.log' }
if (!(Listening 8080)) { Launch $py '-m uvicorn backend.app.main:app --host 127.0.0.1 --port 8080 --no-access-log' api }
$apps=Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object ExecutablePath -eq $py
if (!($apps | Where-Object CommandLine -like '*backend.app.worker:celery worker*')) {
    Launch $py '-m celery -A backend.app.worker:celery worker -Q celery,production,release,analysis --pool=solo --concurrency=1 --loglevel=WARNING --hostname=cutroom-local@localhost' worker
}
if (!($apps | Where-Object CommandLine -like '*backend.app.worker:celery beat*')) {
    Launch $py '-m celery -A backend.app.worker:celery beat --loglevel=WARNING -s .runtime/beat' beat
}
Write-Host "Studio: $($settings.ORIGIN) | Login: ADMIN_USERNAME and ADMIN_PASSWORD in .env"
