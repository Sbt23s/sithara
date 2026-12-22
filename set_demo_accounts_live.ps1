# Shows demo accounts (click to fill) on the LIVE login page. DEMO ONLY: anyone who opens the site can read these passwords.
# You type the e-mails and passwords here; they are written to a file on the server (not into the code, not into GitHub).
# Run in PowerShell:  .\set_demo_accounts_live.ps1      To hide the box again:  .\set_demo_accounts_live.ps1 -Remove
param([switch]$Remove)
$key = Join-Path $PSScriptRoot "tools_bin\claimguard-key.pem"
$ip  = "13.127.136.196"
$target = "/home/ubuntu/demo-accounts.json"
if ($Remove) { ssh -i $key "ubuntu@$ip" "rm -f $target && echo removed"; exit }
$rows = @()
foreach ($r in @("Admin", "Reviewer", "Customer")) {
  $e = Read-Host "$r email (empty = skip)"
  if ($e) { $p = Read-Host "$r password (the same one you set with create_accounts_live.ps1)"; $rows += [pscustomobject]@{ label = $r; email = $e.Trim().ToLower(); password = $p } }
}
if ($rows.Count -eq 0) { Write-Host "Nothing to save."; exit }
$tmp = Join-Path $env:TEMP "demo-accounts.json"
[IO.File]::WriteAllText($tmp, (ConvertTo-Json -InputObject @($rows) -Compress), (New-Object Text.UTF8Encoding $false))
scp -i $key $tmp "ubuntu@${ip}:$target"
Remove-Item $tmp -Force
ssh -i $key "ubuntu@$ip" "chmod o+r $target && echo saved"
Write-Host "Open http://$ip/login (press Ctrl+F5). The box appears under the Sign in button."
