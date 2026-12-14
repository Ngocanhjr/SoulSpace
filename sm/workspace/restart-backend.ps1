param([Parameter(Mandatory)][string]$Label)
$ErrorActionPreference='Stop'
$logs=Join-Path $PSScriptRoot 'runtime'
$listener=Get-NetTCPConnection -State Listen -LocalPort 18083 -ErrorAction SilentlyContinue | Select-Object -First 1
if ($listener) {
  $process=Get-CimInstance Win32_Process -Filter "ProcessId=$($listener.OwningProcess)"
  if ($process.Name -ne 'java.exe' -or $process.CommandLine -notmatch 'ctu\.soulspace\.SoulspaceApplication|spring-boot-.*\.argfile') {
    throw 'Unexpected process on the dedicated maintenance port.'
  }
  Stop-Process -Id $listener.OwningProcess -ErrorAction Stop
  Start-Sleep -Seconds 1
}
& (Join-Path $PSScriptRoot 'backend.ps1') *> (Join-Path $logs "backend-$Label.log")
