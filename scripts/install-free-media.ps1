$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot)
$py=(Resolve-Path .venv/Scripts/python.exe).Path
& $py -m pip install -r requirements-local.txt -c constraints.txt
if ($LASTEXITCODE) {throw 'Local media dependencies could not be installed'}
function NativeTool($folder,$exe,$url,$sha) {
    $dest=".runtime/$folder"
    if (Test-Path "$dest/$exe") {return}
    $zip=".runtime/$folder-release.zip"
    curl.exe -fLsS --retry 2 $url -o $zip
    if ($LASTEXITCODE -or (Get-FileHash $zip).Hash -ne $sha) {throw "Invalid $folder archive"}
    Expand-Archive $zip $dest -Force
    Remove-Item $zip
}
NativeTool llama llama-server.exe 'https://github.com/ggml-org/llama.cpp/releases/download/b13145/llama-b13145-bin-win-vulkan-x64.zip' 'fb1c536678ac01fb08246789acf1d80010ff6be6b805fd429e0f13e64db8f0f9'
NativeTool diffusion sd-cli.exe 'https://github.com/leejet/stable-diffusion.cpp/releases/download/master-1218-1f84309/sd-master-1f84309-bin-win-vulkan-x64.zip' 'fb69212ee17136baab83ad483f295c8fbd96efb9603f81142342c042794e9ba6'
& $py scripts/free_models.py
if ($LASTEXITCODE) {throw 'Model installation incomplete. Rerun to resume verified downloads.'}
& $py scripts/free_profile.py --configure --sample
if ($LASTEXITCODE) {throw 'Local speech verification failed'}
