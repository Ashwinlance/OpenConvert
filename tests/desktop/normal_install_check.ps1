<#
.SYNOPSIS
  Reproducible normal-installation test of the OpenConvert Windows desktop app.

.DESCRIPTION
  Run in a normal (non-elevated) PowerShell window on a regular Windows 10/11 user account:

    powershell -ExecutionPolicy Bypass -File tests\desktop\normal_install_check.ps1 -Stage install   -Installer <setup.exe> -Out <dir>
    powershell -ExecutionPolicy Bypass -File tests\desktop\normal_install_check.ps1 -Stage check     -Out <dir> -Repo <repo>
    powershell -ExecutionPolicy Bypass -File tests\desktop\normal_install_check.ps1 -Stage uninstall -Out <dir>

  Each stage appends human-readable results to <Out>\results.md and writes <Out>\<stage>.done.
  "check" runs tests\desktop\desktop_check.py against the REAL install path (needs Python 3.12 with
  httpx, pillow and imageio-ffmpeg). Nothing here needs administrator rights.
#>
param(
  [Parameter(Mandatory)] [ValidateSet("install", "check", "uninstall")] [string] $Stage,
  [Parameter(Mandatory)] [string] $Out,
  [string] $Installer,
  [string] $Repo
)
$ErrorActionPreference = "Continue"
New-Item -ItemType Directory -Force $Out | Out-Null
$log = Join-Path $Out "results.md"
$installDir = Join-Path $env:LOCALAPPDATA "OpenConvert"
$dataDir = Join-Path $env:LOCALAPPDATA "org.openconvert.desktop"
$shortcut = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\OpenConvert.lnk"
$uninstKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\OpenConvert"
$script:fails = 0

function Note([string] $text) { Add-Content -Path $log -Value $text -Encoding utf8 }
function Check([string] $name, [bool] $ok, [string] $detail = "") {
  if (-not $ok) { $script:fails++ }
  Note ("| {0} | {1} | {2} |" -f $name, $(if ($ok) { "PASS" } else { "**FAIL**" }), $detail)
}
function OurProcs { @(Get-Process -Name openconvert, openconvert-sidecar -ErrorAction SilentlyContinue) }

Note ""
Note ("## Stage: {0} ({1:u}, {2}, PS {3}, user context: {4})" -f $Stage, (Get-Date), (Get-CimInstance Win32_OperatingSystem).Caption, $PSVersionTable.PSVersion, ("{0}-char user" -f $env:USERNAME.Length))
Note "| Check | Result | Detail |"
Note "|---|---|---|"

switch ($Stage) {
  "install" {
    Check "not installed beforehand" (-not (Test-Path $installDir)) $installDir.Replace($env:USERPROFILE, "%USERPROFILE%")
    $hash = (Get-FileHash $Installer -Algorithm SHA256).Hash.ToLower()
    Note "| installer SHA-256 | info | $hash |"
    $t = Get-Date
    $p = Start-Process -FilePath $Installer -ArgumentList "/S" -PassThru -Wait
    Check "silent per-user install exits 0" ($p.ExitCode -eq 0) ("exit {0}, {1:N1}s, no elevation requested" -f $p.ExitCode, ((Get-Date) - $t).TotalSeconds)
    Check "app installed in %LOCALAPPDATA%\OpenConvert" (Test-Path (Join-Path $installDir "openconvert.exe"))
    Check "sidecar present" (Test-Path (Join-Path $installDir "sidecar\openconvert-sidecar.exe"))
    $lic = Join-Path $installDir "licenses"
    Check "licences shipped (notices, source offer, AGPL, FFmpeg GPLv2 + BUILDINFO, WebView2 SDK, crate texts)" (
      (Test-Path (Join-Path $lic "THIRD_PARTY_NOTICES.md")) -and
      (Test-Path (Join-Path $lic "SOURCE-OFFER.txt")) -and
      (Test-Path (Join-Path $lic "OpenConvert-LICENSE-AGPL-3.0.txt")) -and
      (Test-Path (Join-Path $lic "ffmpeg\licenses\ffmpeg__COPYING.GPLv2")) -and
      (Test-Path (Join-Path $lic "ffmpeg\BUILDINFO.txt")) -and
      ((Get-ChildItem (Join-Path $lic "microsoft") -Recurse -Filter LICENSE.txt -ErrorAction SilentlyContinue).Count -ge 1) -and
      (Test-Path (Join-Path $lic "rust\webview2-com-macros-0.8.1\SOURCE.txt")))
    # binary/source correspondence after installation: the installed FFmpeg is the one BUILDINFO describes
    $ff = Join-Path $installDir "sidecar\_internal\engines\ffmpeg.exe"
    $want = ((Get-Content (Join-Path $lic "ffmpeg\BUILDINFO.txt") | Select-String "ffmpeg.exe sha256:") -split ": ")[1]
    $got = if (Test-Path $ff) { (Get-FileHash $ff -Algorithm SHA256).Hash.ToLower() } else { "missing" }
    Check "installed FFmpeg matches its BUILDINFO" ($got -eq $want) $got
    $licCount = @(Get-ChildItem (Join-Path $installDir "licenses") -Recurse -File -ErrorAction SilentlyContinue).Count
    Note "| licence files installed | info | $licCount |"
    Check "Start-menu shortcut created" (Test-Path $shortcut)
    Check "uninstall entry registered (Apps & features)" (Test-Path $uninstKey)
    $size = (Get-ChildItem $installDir -Recurse -File | Measure-Object Length -Sum).Sum / 1MB
    Note ("| installed size | info | {0:N0} MB |" -f $size)
  }
  "check" {
    $exe = Join-Path $installDir "openconvert.exe"
    $py = (Get-Command python).Source
    $outFile = Join-Path $Out "desktop_check.txt"
    & $py (Join-Path $Repo "tests\desktop\desktop_check.py") $exe --data-dir $dataDir *> $outFile
    $code = $LASTEXITCODE
    Get-Content $outFile | ForEach-Object { if ($_ -match "^\[(PASS|FAIL)\] (.*)") { Note ("| {0} | {1} | (desktop_check) |" -f $Matches[2], $Matches[1]) } }
    Check "desktop_check.py overall" ($code -eq 0) "exit $code, full output in desktop_check.txt"
  }
  "uninstall" {
    foreach ($p in OurProcs) { Stop-Process -Id $p.Id -ErrorAction SilentlyContinue }
    Start-Sleep 2
    $u = Join-Path $installDir "uninstall.exe"
    $p = Start-Process -FilePath $u -ArgumentList "/S" -PassThru -Wait
    Start-Sleep 6   # the NSIS uninstaller re-launches itself from %TEMP% and returns early
    Check "silent uninstall exits 0" ($p.ExitCode -eq 0) "exit $($p.ExitCode)"
    Check "install folder removed" (-not (Test-Path (Join-Path $installDir "openconvert.exe")))
    Check "Start-menu shortcut removed" (-not (Test-Path $shortcut))
    Check "uninstall entry removed" (-not (Test-Path $uninstKey))
    Check "no OpenConvert processes left" ((OurProcs).Count -eq 0)
    $left = @(Get-ChildItem $dataDir -Recurse -File -ErrorAction SilentlyContinue)
    $userFiles = @($left | Where-Object { $_.FullName -match "\\(uploads|outputs)\\" })
    Note ("| app data left after uninstall | info | {0} files ({1} user uploads/outputs) in %LOCALAPPDATA%\org.openconvert.desktop |" -f $left.Count, $userFiles.Count)
  }
}
Note ("Stage result: {0} failure(s)" -f $script:fails)
Set-Content -Path (Join-Path $Out "$Stage.done") -Value $script:fails
