<#
.SYNOPSIS
  Installs RusTone (the Windows "JioJoin") and wires it to the call queue.

.DESCRIPTION
  - downloads rustone_<version>_x64-setup.exe from the official GitHub release
  - checks its SHA-256 against the digest GitHub publishes for that asset
  - installs it per-user (no admin, no SmartScreen prompt on the command line)
  - adds the call_end / call_busy hooks that tell the bridge when a call ended
  - sets the account's dialing prefix to +91 (Jio IMS only routes E.164)

  Run it once before registering the line, and again after registering the
  account if the app created a fresh settings file. It is safe to re-run: the
  existing settings.toml is backed up first and only the two hooks and an
  empty dialing prefix are touched.

.PARAMETER SkipInstall
  Only apply the settings (hooks + dialing prefix), do not download or install.

.PARAMETER Port
  Bridge port to put in the hooks. Default 8765, matching jio-call-bridge.py.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\install-rustone.ps1

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\install-rustone.ps1 -SkipInstall
#>
[CmdletBinding()]
param(
  [switch]$SkipInstall,
  [int]$Port = 8765
)

$ErrorActionPreference = 'Stop'
$repo   = 'JFC-Group/JFC-RusTone'
$exe    = Join-Path $env:LOCALAPPDATA 'RusTone\rustone.exe'
$config = Join-Path $env:APPDATA 'itsyourap\RusTone\config\settings.toml'
$hookEnd  = "call_end = 'curl ""http://127.0.0.1:$Port/event?e=end&n={number}&d={duration}""'"
$hookBusy = "call_busy = 'curl ""http://127.0.0.1:$Port/event?e=busy&n={number}""'"

function Write-Step($text) { Write-Host "`n== $text" -ForegroundColor Cyan }

if (-not $SkipInstall) {
  Write-Step "Finding the latest RusTone release"
  $release = Invoke-RestMethod "https://api.github.com/repos/$repo/releases/latest" -Headers @{ 'User-Agent' = 'jio-call-queue' }
  $asset = $release.assets | Where-Object { $_.name -like '*x64-setup.exe' } | Select-Object -First 1
  if (-not $asset) { throw "No x64 setup asset in $($release.tag_name)." }
  Write-Host "  $($asset.name)  ($([math]::Round($asset.size / 1MB, 1)) MB, $($release.tag_name))"

  $setup = Join-Path $env:TEMP $asset.name
  Write-Step "Downloading"
  Invoke-WebRequest $asset.browser_download_url -OutFile $setup -UseBasicParsing

  Write-Step "Verifying the download"
  $sha = (Get-FileHash $setup -Algorithm SHA256).Hash.ToLower()
  $want = ($asset.digest -replace '^sha256:', '')
  if ($want -and $sha -ne $want) { throw "SHA-256 mismatch: got $sha, expected $want. Nothing was installed." }
  if ($want) { Write-Host "  SHA-256 matches GitHub's digest" -ForegroundColor Green }
  else       { Write-Host "  GitHub published no digest; SHA-256 is $sha" -ForegroundColor Yellow }

  Write-Step "Installing (per-user, silent)"
  $p = Start-Process $setup -ArgumentList '/S' -PassThru -Wait
  if ($p.ExitCode -ne 0) { throw "Installer exited with $($p.ExitCode)." }
  if (-not (Test-Path $exe)) { throw "rustone.exe not found at $exe after install." }
  Write-Host "  $exe" -ForegroundColor Green
}

Write-Step "Configuring $config"
if (Get-Process rustone -ErrorAction SilentlyContinue) {
  Write-Host "  RusTone is running - closing it so the file is not overwritten" -ForegroundColor Yellow
  Get-Process rustone | Stop-Process -Force
  Start-Sleep -Seconds 2
}
$dir = Split-Path $config
if (-not (Test-Path $dir)) { New-Item -ItemType Directory $dir -Force | Out-Null }

if (Test-Path $config) {
  Copy-Item $config "$config.bak" -Force
  $text = Get-Content $config -Raw
} else {
  # first run: a minimal file is enough, RusTone fills in every other default
  $text = "[hooks]`n"
}

if ($text -match '(?m)^\[hooks\]') {
  if ($text -match '(?m)^call_end\s*=')  { $text = $text -replace '(?m)^call_end\s*=.*$',  $hookEnd }
  else { $text = $text -replace '(?m)^\[hooks\]', "[hooks]`n$hookEnd" }
  if ($text -match '(?m)^call_busy\s*=') { $text = $text -replace '(?m)^call_busy\s*=.*$', $hookBusy }
  else { $text = $text -replace '(?m)^\[hooks\]', "[hooks]`n$hookBusy" }
} else {
  $text = $text.TrimEnd() + "`n`n[hooks]`n$hookEnd`n$hookBusy`n"
}

if ($text -match '(?m)^dialing_prefix\s*=\s*""\s*$') {
  $text = $text -replace '(?m)^dialing_prefix\s*=\s*""\s*$', 'dialing_prefix = "+91"'
  Write-Host "  dialing prefix set to +91"
} elseif ($text -match '(?m)^dialing_prefix\s*=\s*"(.+)"') {
  Write-Host "  dialing prefix already '$($Matches[1])' - left alone"
} else {
  Write-Host "  no account yet: register the line in RusTone, then run this again with -SkipInstall" -ForegroundColor Yellow
}

Set-Content -Path $config -Value $text -Encoding UTF8 -NoNewline

Write-Step "Done"
@"
  1. Start RusTone and connect the line: Settings > Accounts > Connect JioFiber/AirFiber.
  2. Check Settings > Accounts > Dialing prefix is +91.
  3. Run start-bridge.bat and leave its window open.
  4. Open jio-call-queue.html, Settings > Call through the local bridge > Test.

  Settings file: $config
"@ | Write-Host
