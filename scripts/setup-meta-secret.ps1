$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot)
Add-Type -AssemblyName System.Windows.Forms
$f=New-Object Windows.Forms.Form
$f.Text='Cutroom — private Meta App Secret';$f.Width=570;$f.Height=180;$f.TopMost=$true;$f.StartPosition='CenterScreen'
$label=New-Object Windows.Forms.Label
$label.Text='Paste the App Secret from Basic settings. Saved only in the local .env.'
$label.SetBounds(15,15,530,30);$f.Controls.Add($label)
$box=New-Object Windows.Forms.TextBox
$box.UseSystemPasswordChar=$true;$box.SetBounds(15,50,515,24);$f.Controls.Add($box)
$ok=New-Object Windows.Forms.Button
$ok.Text='Save locally';$ok.SetBounds(405,88,120,30);$f.Controls.Add($ok)
$ok.Add_Click({
    $v=$box.Text.Trim()
    if ($v -notmatch '^[0-9a-fA-F]{32}$') {$label.Text='Paste the 32-character App Secret, not an access token.';return}
    $v | & .venv/Scripts/python.exe -c "import sys;from dotenv import set_key;set_key('.env','META_APP_SECRET',sys.stdin.readline().strip())"
    if ($LASTEXITCODE) {$label.Text='Could not save the secret.';return}
    $box.Clear();$f.Close()
})
$f.AcceptButton=$ok
[void]$f.ShowDialog()
