<#
Neon Brass — ProArt rendered seat install (Windows).

Run once, in PowerShell, from this folder:
  powershell -ExecutionPolicy Bypass -File .\install-proart.ps1

What it does:
  1. Downloads the official Windows build from neonbrass.rakheja.xyz,
     verifies its SHA-256 against the site's latest.json.
  2. Unzips it to %USERPROFILE%\neon-brass.
  3. Copies this repo's bot profiles into the game's profiles folder,
     including the remote-API seat (cloud model, paid per decision).
  4. Prints the exact commands for: a rendered spectate match, and the
     cross-box match against the Thor over the LAN.

The ProArt's job in this system is the rendered, watchable seat: the
RTX 4050 drives the game window, and its model seat is a REMOTE API
model. The Thor does the bulk headless league work on local models.
API seats spend per decision, so cloud-seat matches are single
showcase matches, never league volume. A 20-minute match is roughly
100-200 decisions; at Sonnet-class prices expect well under a dollar
per match, but watch the first invoice rather than trusting this line.

Keys: the game reads your API key from an environment variable
(ANTHROPIC_API_KEY by default). Set it in this PowerShell session or
your user environment. Never put a key in a profile file or this repo.
#>
$ErrorActionPreference = "Stop"
$Dest = Join-Path $env:USERPROFILE "neon-brass"
$Site = "https://neonbrass.rakheja.xyz"

Write-Host "== Neon Brass ProArt install =="
New-Item -ItemType Directory -Force -Path $Dest | Out-Null

Write-Host "Fetching latest.json ..."
$latest = Invoke-RestMethod "$Site/download/latest.json"
$win = $latest.files.windows
if (-not $win) { throw "latest.json has no files.windows entry; inspect $Site/download/latest.json" }
$zipName = $win.name
if (-not $zipName) { $zipName = Split-Path $win.url -Leaf }
$zipPath = Join-Path $Dest $zipName
$zipUrl = $win.url
if ($zipUrl -notmatch "^https?://") { $zipUrl = "$Site$zipUrl" }

Write-Host "Downloading $zipName ..."
Invoke-WebRequest $zipUrl -OutFile $zipPath

Write-Host "Verifying SHA-256 ..."
$hash = (Get-FileHash $zipPath -Algorithm SHA256).Hash.ToLower()
$expected = ($win.sha256).ToLower()
if ($hash -ne $expected) { throw "SHA-256 mismatch: got $hash expected $expected" }
Write-Host "SHA-256 OK: $hash"

Write-Host "Unzipping ..."
Expand-Archive $zipPath -DestinationPath $Dest -Force
$exe = Get-ChildItem $Dest -Recurse -Filter "Neon Brass.exe" | Select-Object -First 1
if (-not $exe) { throw "Neon Brass.exe not found under $Dest" }

Write-Host "Installing bot profiles ..."
$profilesDir = Join-Path $env:APPDATA "Godot\app_userdata\Neon Brass\profiles"
New-Item -ItemType Directory -Force -Path $profilesDir | Out-Null
Copy-Item (Join-Path $PSScriptRoot "..\profiles\*.md") $profilesDir -Force
Copy-Item (Join-Path $PSScriptRoot "profiles\*.md") $profilesDir -Force

Write-Host ""
Write-Host "Installed: $($exe.FullName)"
Write-Host "Profiles:  $profilesDir"
Write-Host ""
Write-Host "Next steps:"
Write-Host "  1. Set your API key (this session):  `$env:ANTHROPIC_API_KEY = '<your key>'"
Write-Host "  2. Rendered spectate, cloud model vs scripted bot:"
Write-Host "       & `"$($exe.FullName)`" -- --spectate --p0=profile:sonnet-showcase --p1=scripted:normal"
Write-Host "  3. Cross-box match vs the Thor (the headline demo):"
Write-Host "       On the Thor:   HOST=0.0.0.0 scripts/online_server.sh   (ws://192.168.0.78:8799)"
Write-Host "       On the ProArt: & `"$($exe.FullName)`" -- --online=create --online-server=ws://192.168.0.78:8799 --p0=profile:sonnet-showcase"
Write-Host "       Read the six-character code off the screen, then on the Thor:"
Write-Host "       godot --headless --path game -- --online=join:<CODE> --online-server=ws://192.168.0.78:8799 --p0=profile:gemma-sft-balanced --f0=suits"
Write-Host ""
Write-Host "First launch: Windows SmartScreen will warn (unsigned build) - More info > Run anyway."
