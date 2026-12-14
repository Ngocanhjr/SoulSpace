param(
  [Parameter(Mandatory)][ValidateSet('HT01','HT02','HT03')][string]$Id,
  [Parameter(Mandatory)][string]$Message,
  [Parameter(Mandatory)][string[]]$Files,
  [switch]$Amend
)
$ErrorActionPreference='Stop'
$code=Join-Path $PSScriptRoot 'checkout'
$changes=Join-Path $PSScriptRoot "../Perfective_Maintenance/$Id/Changes"
$branch="codex/perfective-$($Id.ToLowerInvariant())"
$base='959ceccd1b5cbbe299baeac1a7943a76526bb8c0'
if ((git -C $code branch --show-current) -ne $branch) { throw 'Wrong maintenance branch.' }
$expectedBase = if ($Amend) { 'HEAD^' } else { 'HEAD' }
if ((git -C $code rev-parse $expectedBase) -ne $base) { throw 'Unexpected base commit.' }
git -C $code diff --check
if ($LASTEXITCODE -ne 0) {exit $LASTEXITCODE}
git -C $code add -- @Files
if ($LASTEXITCODE -ne 0) {exit $LASTEXITCODE}
$commitArgs = if ($Amend) { @('--amend','--no-edit') } else { @('-m', "$Id $Message") }
git -C $code -c 'user.name=SoulSpace Maintenance' -c 'user.email=maintenance@invalid.example' commit @commitArgs
if ($LASTEXITCODE -ne 0) {exit $LASTEXITCODE}
$paths=git -C $code format-patch -1 --no-signature --no-stat --output-directory $changes HEAD
if ($LASTEXITCODE -ne 0) {exit $LASTEXITCODE}
$patch=Join-Path $changes "$Id.patch"
Move-Item -LiteralPath $paths -Destination $patch -Force
$revision=git -C $code rev-parse HEAD
@("Trước: $base","Nhánh: $branch","Sau: $revision","Patch SHA-256: $((Get-FileHash -LiteralPath $patch -Algorithm SHA256).Hash)","Tệp thay đổi:") +
  @(git -C $code diff-tree --no-commit-id --name-only -r HEAD) |
  Set-Content -Encoding utf8 -LiteralPath (Join-Path $changes 'Revision.txt')
git -C $code apply --check --reverse $patch
exit $LASTEXITCODE
