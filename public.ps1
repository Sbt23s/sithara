# Makes ClaimGuard reachable from the internet through ONE free Cloudflare quick tunnel. Stop with stop.bat.
$root = $PSScriptRoot
$cf = Join-Path $root "tools_bin\cloudflared.exe"
if (-not (Test-Path $cf)) {
  Write-Host "Downloading cloudflared (about 55 MB) ..."
  New-Item -ItemType Directory -Force (Join-Path $root "tools_bin") | Out-Null
  Invoke-WebRequest "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe" -OutFile $cf
}
if (-not (Test-Path (Join-Path $root "backend\.env"))) { Write-Host "[ERROR] Run setup.bat first."; exit 1 }
Write-Host "Stopping any old ClaimGuard windows ..."
cmd /c "`"$root\stop.bat`"" | Out-Null
Remove-Item (Join-Path $root "public_link.txt") -ErrorAction SilentlyContinue

Write-Host "Building the web pages (2 to 3 minutes) ..."
$env:VITE_API_URL = "/api"
Push-Location (Join-Path $root "frontend"); npm run build -- --outDir distpub --emptyOutDir | Out-Null; Pop-Location
if (-not (Test-Path (Join-Path $root "frontend\distpub\index.html"))) { Write-Host "[ERROR] The build failed. Close other programs and try again."; exit 1 }

Start-Process cmd -ArgumentList "/k title ClaimGuard Backend && cd /d `"$root\backend`" && venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
Start-Process cmd -ArgumentList "/k title ClaimGuard Frontend && cd /d `"$root\frontend`" && npx vite preview --outDir distpub --host 127.0.0.1 --port 5178 --strictPort"
Write-Host "Starting the servers ..."
for ($i = 0; $i -lt 30; $i++) {
  Start-Sleep 3
  try { if ((Invoke-WebRequest "http://127.0.0.1:5178/api/health" -UseBasicParsing -TimeoutSec 4).Content -match "ok") { break } } catch {}
}

$log = Join-Path $root "tools_bin\tunnel.log"; Remove-Item $log -ErrorAction SilentlyContinue
Start-Process cmd -ArgumentList "/k title ClaimGuard Tunnel && `"$cf`" tunnel --url http://127.0.0.1:5178 --no-autoupdate --logfile `"$log`"" | Out-Null
$web = $null
for ($i = 0; $i -lt 40 -and -not $web; $i++) {
  Start-Sleep 2
  if (Test-Path $log) { $m = Select-String -Path $log -Pattern "https://[a-z0-9-]+\.trycloudflare\.com" | Select-Object -First 1; if ($m) { $web = $m.Matches[0].Value } }
}
if (-not $web) { Write-Host "[ERROR] Could not create the public link. Check the internet and try again."; exit 1 }
Set-Content (Join-Path $root "public_link.txt") $web
Write-Host ""
Write-Host "=============================================================="
Write-Host " Give this link to the client:"
Write-Host "   $web"
Write-Host " Keep this laptop ON and all windows open. Stop: stop.bat"
Write-Host "=============================================================="
