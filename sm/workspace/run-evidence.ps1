param(
  [Parameter(Mandatory)][ValidateSet('Before','After')][string]$Phase,
  [Parameter(Mandatory)][string[]]$Features
)
$ErrorActionPreference='Stop'
$env:TEMP=(Join-Path $PSScriptRoot 'runtime')
$env:TMP=$env:TEMP
$env:PYTHONUTF8='1'
$ready=$false
for ($attempt=0; $attempt -lt 24; $attempt++) {
  $response = curl.exe -s --max-time 2 'http://127.0.0.1:18083/actuator/health'
  if ($response -match '"UP"') {
    $ready=$true
    break
  }
  Start-Sleep -Seconds 2
}
if (-not $ready) { throw 'Maintenance backend is not healthy on port 18083.' }
& python -u (Join-Path $PSScriptRoot 'evidence.py') $Phase @Features
exit $LASTEXITCODE
