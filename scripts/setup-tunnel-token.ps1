$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot)
Add-Type -AssemblyName System.Windows.Forms
$f=New-Object Windows.Forms.Form
$f.Text='Cutroom — private ngrok setup'
$f.Width=560;$f.Height=175;$f.StartPosition='CenterScreen';$f.TopMost=$true
$label=New-Object Windows.Forms.Label
$label.Text='Paste your ngrok agent authtoken here. It stays on this PC.'
$label.SetBounds(15,15,520,24);$f.Controls.Add($label)
$box=New-Object Windows.Forms.TextBox
$box.UseSystemPasswordChar=$true;$box.SetBounds(15,45,505,24);$f.Controls.Add($box)
$ok=New-Object Windows.Forms.Button
$ok.Text='Save locally';$ok.SetBounds(405,83,115,30);$f.Controls.Add($ok)
$f.AcceptButton=$ok
$ok.Add_Click({
    $v=$box.Text.Trim()
    if ($v -match '^ngrok\s+config\s+add-authtoken\s+(\S+)$') {$v=$Matches[1]}
    if ($v -notmatch '^[a-zA-Z0-9_-]{20,240}$') {$label.Text='Please paste the complete agent authtoken from Your Authtoken.';return}
    [IO.File]::WriteAllText("$pwd/.runtime/tunnel-agent.yml","version: `"3`"`nagent:`n  authtoken: $v`n  web_addr: 127.0.0.1:54040`n")
    $box.Clear();$f.DialogResult='OK';$f.Close()
})
[void]$f.ShowDialog()
