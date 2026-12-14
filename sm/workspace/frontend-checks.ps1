param([Parameter(Mandatory)][string]$Label)
$runtime = if ($env:SS_PM_RUN_DIR) { $env:SS_PM_RUN_DIR } else { Join-Path $PSScriptRoot 'runtime' }
$env:TEMP=$runtime
$env:TMP=$runtime
$loader = (Join-Path $PSScriptRoot 'node-vite-env.mjs')
Set-Location (Join-Path $PSScriptRoot 'checkout/frontend')
$tests=@(Get-ChildItem 'src/config','tests' -Filter '*.test.js' | Select-Object -ExpandProperty FullName)
& node '--import' ([Uri]::new($loader).AbsoluteUri) --test @tests *> (Join-Path $runtime "node-$Label.log")
$testExit=$LASTEXITCODE
& npm.cmd run build *> (Join-Path $runtime "build-$Label.log")
if ($testExit -ne 0) {exit $testExit}
exit $LASTEXITCODE
