param([string]$Goal = 'spring-boot:run')
$ErrorActionPreference = 'Stop'
$runtime = Join-Path $PSScriptRoot 'runtime'
$env:TEMP = $runtime
$env:TMP = $runtime
$env:JAVA_HOME = 'C:/Program Files/Java/jdk-21.0.10'
$env:PATH = "$env:JAVA_HOME/bin;$env:PATH"
$db = ConvertFrom-StringData (Get-Content -Raw -LiteralPath (Join-Path $runtime 'local-db.env'))
$env:DB_URL = 'jdbc:postgresql://127.0.0.1:15439/soulspace_sm'
$env:DB_USER = $db.POSTGRES_USER
$env:DB_PASSWORD = $db.POSTGRES_PASSWORD
$env:FLYWAY_URL = $env:DB_URL
$env:FLYWAY_USER = $env:DB_USER
$env:FLYWAY_PASSWORD = $env:DB_PASSWORD
$env:SERVER_PORT = if ($env:SS_PM_APP_PORT) { $env:SS_PM_APP_PORT } else { '18083' }
$env:APP_FRONTEND_URL = 'http://127.0.0.1:15173'
$env:SERVER_FORWARD_HEADERS_STRATEGY = 'none'
$env:GOOGLE_ENABLED = 'false'
$env:SPRING_DEVTOOLS_RESTART_ENABLED = 'false'
$env:SOULSPACE_BLOG_TEST_DB = 'true'
$env:BLOG_TEST_DB_URL = 'jdbc:postgresql://127.0.0.1:15439/soulspace_sm_tests'
$rolesPath = Join-Path $runtime 'local-roles.env'
if (Test-Path -LiteralPath $rolesPath) {
  $roles = ConvertFrom-StringData (Get-Content -Raw -LiteralPath $rolesPath)
  $env:BLOG_TEST_RUNTIME_PASSWORD = $roles.DB_PASSWORD
  $env:BLOG_TEST_MIGRATOR_PASSWORD = $roles.FLYWAY_PASSWORD
}
if ($env:SS_PM_LIVE_DB) {
  if ($env:SS_PM_LIVE_DB -notmatch '^ss_pm_r2_[a-z0-9_]+$') { throw 'Unexpected live database name.' }
  $env:DB_URL = "jdbc:postgresql://127.0.0.1:15439/$env:SS_PM_LIVE_DB"
  $env:DB_USER = 'soulspace_runtime'
  $env:DB_PASSWORD = $roles.DB_PASSWORD
  $env:FLYWAY_URL = $env:DB_URL
  $env:FLYWAY_USER = 'soulspace_migrator'
  $env:FLYWAY_PASSWORD = $roles.FLYWAY_PASSWORD
  $env:EMBEDDING_WORKER_ENABLED = 'false'
}
if ($env:SS_PM_JAVA_DB) {
  if ($env:SS_PM_JAVA_DB -notmatch '^ss_pm_r2_[a-z0-9_]+$') { throw 'Unexpected Java database name.' }
  $env:BLOG_TEST_DB_URL = "jdbc:postgresql://127.0.0.1:15439/$env:SS_PM_JAVA_DB"
}
$mvn = Get-ChildItem 'C:/Users/nguye/.m2/wrapper/dists/apache-maven-3.9.11' -Recurse -Filter mvn.cmd | Select-Object -First 1
$settings = Join-Path $PSScriptRoot 'maven-settings.xml'
Set-Location (Join-Path $PSScriptRoot 'checkout/soulspace')
if ($Goal -eq 'test') {
  & $mvn.FullName -s $settings -o -B '-Dtest=LocalAuthenticationTests,GoogleSecurityTests,BlogApiTests,ProfileApiTests,BlogCreationTransactionTests,InteractionTransactionTests,GoogleIdentityTests,SoulspaceApplicationTests' test
} elseif ($Goal -eq 'test-recheck') {
  & $mvn.FullName -s $settings -o -B '-Dtest=LocalAuthenticationTests,GoogleSecurityTests,BlogApiTests,ProfileApiTests,BlogCreationTransactionTests,InteractionTransactionTests,GoogleIdentityTests,SoulspaceApplicationTests,GoogleServiceTests' test
} else {
  & $mvn.FullName -s $settings -o -B $Goal
}
exit $LASTEXITCODE

