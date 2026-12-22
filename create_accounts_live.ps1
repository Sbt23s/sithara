# Creates the admin, reviewer and customer accounts on the LIVE AWS server.
# You type every e-mail and password yourself (hidden). Run in PowerShell:  .\create_accounts_live.ps1
$key = Join-Path $PSScriptRoot "tools_bin\claimguard-key.pem"
$ip  = "13.127.136.196"
if (-not (Test-Path $key)) { Write-Host "[ERROR] Key file not found: $key"; exit 1 }
Write-Host "Copying the helper to the server ..."
scp -i $key -o StrictHostKeyChecking=accept-new (Join-Path $PSScriptRoot "backend\create_accounts.py") "ubuntu@${ip}:claimguard/backend/create_accounts.py"
Write-Host "Connecting. Answer the questions; passwords are hidden while you type."
ssh -t -i $key "ubuntu@$ip" "cd claimguard/backend && ./venv/bin/python create_accounts.py"
Write-Host ""
Write-Host "Now open http://$ip and sign in."
