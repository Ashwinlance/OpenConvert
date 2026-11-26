<#
.SYNOPSIS
  Temporary outbound-block firewall rules for the two OpenConvert executables (run ELEVATED).

.DESCRIPTION
  1. Adds two Windows Firewall rules that block ALL outbound traffic of
     openconvert.exe and openconvert-sidecar.exe (nothing else is affected).
  2. Writes <Out>\firewall-rules-active.txt and waits until <Out>\offline-tests.done exists
     (the non-elevated test stage runs meanwhile), at most 20 minutes.
  3. Removes both rules, verifies they are gone, writes <Out>\firewall-result.txt.
  The rules are removed even if the wait times out or an error occurs.
#>
param(
  [Parameter(Mandatory)] [string] $AppExe,
  [Parameter(Mandatory)] [string] $SidecarExe,
  [Parameter(Mandatory)] [string] $Out
)
$group = "OpenConvert-M5-offline-test"
$res = Join-Path $Out "firewall-result.txt"
function Log($t) { Add-Content -Path $res -Value ("{0:HH:mm:ss} {1}" -f (Get-Date), $t) -Encoding utf8 }
try {
  Log "elevated: $(([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator))"
  foreach ($p in @($AppExe, $SidecarExe)) {
    if (-not (Test-Path $p)) { throw "missing program $p" }
    New-NetFirewallRule -DisplayName "$group $(Split-Path $p -Leaf)" -Group $group -Direction Outbound `
      -Program $p -Action Block -Profile Any -Enabled True | Out-Null
  }
  $rules = @(Get-NetFirewallRule -Group $group)
  foreach ($r in $rules) {
    $app = ($r | Get-NetFirewallApplicationFilter).Program
    Log ("rule added: '{0}' enabled={1} direction={2} action={3} program=...\{4}" -f $r.DisplayName, $r.Enabled, $r.Direction, $r.Action, (Split-Path $app -Leaf))
  }
  Set-Content -Path (Join-Path $Out "firewall-rules-active.txt") -Value $rules.Count
  $t = Get-Date
  while (-not (Test-Path (Join-Path $Out "offline-tests.done")) -and ((Get-Date) - $t).TotalMinutes -lt 20) { Start-Sleep 2 }
  Log ("tests finished signal received after {0:N0}s" -f ((Get-Date) - $t).TotalSeconds)
}
catch { Log "ERROR: $_" }
finally {
  Get-NetFirewallRule -Group $group -ErrorAction SilentlyContinue | Remove-NetFirewallRule
  $left = @(Get-NetFirewallRule -Group $group -ErrorAction SilentlyContinue).Count
  Log "rules remaining after removal: $left"
  Set-Content -Path (Join-Path $Out "firewall.done") -Value $left
}
