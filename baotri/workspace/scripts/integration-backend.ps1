param(
    [ValidateSet('Browser', 'Regression')]
    [string]$Mode = 'Browser',
    [switch]$QueueFixture,
    [ValidatePattern('^[a-z0-9][a-z0-9-]*$')]
    [string]$RunId
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
$workspace = Split-Path $PSScriptRoot -Parent
$runName = 'backend-' + $Mode.ToLowerInvariant()
if ($QueueFixture) { $runName += '-fixture' }
if ($RunId) { $runName += "-$RunId" }
$run = Join-Path $workspace ('temporary/' + $runName)
$project = Join-Path $run 'java'
$evidence = Join-Path $root 'baotri/Corrective_Maintenance/Integration'
$suffix = [Guid]::NewGuid().ToString('N')
$container = "soulspace-corrective-test-$suffix"
$label = 'soulspace.agent-test=corrective-maintenance'
$dbName = 'soulspace_corrective'
$image = 'postgres:17.11-bookworm'
$ready = Join-Path $run 'ready.json'
$stop = Join-Path $run 'stop'

New-Item -ItemType Directory -Force -Path $project, $evidence, (Join-Path $run 'tmp') | Out-Null
if ((Test-Path -LiteralPath $ready) -or (Test-Path -LiteralPath $stop) -or (Test-Path -LiteralPath (Join-Path $run 'maven.log'))) {
    throw 'Use a fresh -RunId to preserve the evidence from the earlier run.'
}

$backend = Join-Path $root 'soulspace'
Copy-Item -LiteralPath (Join-Path $backend 'pom.xml') -Destination $project
$main = Join-Path $project 'src/main'
$test = Join-Path $project 'src/test/java/ctu/soulspace'
New-Item -ItemType Directory -Force -Path $main, (Join-Path $test 'blog'), (Join-Path $test 'auth') | Out-Null
Copy-Item -LiteralPath (Join-Path $backend 'src/main/java'), (Join-Path $backend 'src/main/resources') -Destination $main -Recurse -Force
foreach ($class in @('BlogApiTests', 'BlogCreationTransactionTests', 'InteractionTransactionTests')) {
    Copy-Item -LiteralPath (Join-Path $backend "src/test/java/ctu/soulspace/blog/$class.java") -Destination (Join-Path $test 'blog')
}
Copy-Item -LiteralPath (Join-Path $backend 'src/test/java/ctu/soulspace/auth/LocalAuthenticationTests.java') -Destination (Join-Path $test 'auth')
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'integration-CorrectiveBrowserBackendTest.java') -Destination (Join-Path $test 'blog/CorrectiveBrowserBackendTest.java')
if ($QueueFixture) {
    $testResources = Join-Path $project 'src/test/resources/db/corrective'
    New-Item -ItemType Directory -Force -Path $testResources | Out-Null
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'integration-queue-fixture.sql') -Destination (Join-Path $testResources 'R__corrective_queue_fixture.sql')
}

$environment = @{
    POSTGRES_PASSWORD = [Guid]::NewGuid().ToString('N')
    DB_PASSWORD = [Guid]::NewGuid().ToString('N')
    FLYWAY_PASSWORD = [Guid]::NewGuid().ToString('N')
    POSTGRES_DB = $dbName
    SOULSPACE_BLOG_TEST_DB = 'true'
    BLOG_TEST_RUNTIME_PASSWORD = $null
    BLOG_TEST_MIGRATOR_PASSWORD = $null
    BLOG_TEST_DB_URL = $null
    CORRECTIVE_BROWSER_RUN_DIR = $run
    SPRING_FLYWAY_LOCATIONS = if ($QueueFixture) { 'classpath:db/migration,classpath:db/corrective' } else { 'classpath:db/migration' }
    JAVA_HOME = (Get-Command java.exe -ErrorAction Stop).Source | Split-Path -Parent | Split-Path -Parent
    TEMP = Join-Path $run 'tmp'
    TMP = Join-Path $run 'tmp'
}

$javac = Get-Command javac.exe -ErrorAction SilentlyContinue
if ($javac) { $environment.JAVA_HOME = (Resolve-Path -LiteralPath $javac.Source).Path | Split-Path -Parent | Split-Path -Parent }
if (!(Test-Path -LiteralPath (Join-Path $environment.JAVA_HOME 'bin/javac.exe'))) {
    $javaRoot = Join-Path $env:ProgramFiles 'Java'
    $jdk = Get-ChildItem -Directory -LiteralPath $javaRoot | Where-Object Name -Like 'jdk-21*' | Sort-Object Name -Descending | Select-Object -First 1
    if (!$jdk) { throw 'JDK 21 not found.' }
    $environment.JAVA_HOME = $jdk.FullName
}

$previousEnvironment = @{}
foreach ($name in $environment.Keys) {
    $previousEnvironment[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
    [Environment]::SetEnvironmentVariable($name, $environment[$name], 'Process')
}

try {
    $imageId = docker image inspect $image --format '{{.Id}}'
    if ($LASTEXITCODE -ne 0) { throw 'The pinned PostgreSQL image is unavailable locally.' }
    Write-Host "Using local image $image ($imageId)."
    docker run --detach --rm --pull=never --name $container --label $label `
        --publish '127.0.0.1::5432' --env POSTGRES_PASSWORD --env DB_PASSWORD --env FLYWAY_PASSWORD --env POSTGRES_DB $image | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Unable to start isolated PostgreSQL.' }

    $acceptsConnections = $false
    foreach ($attempt in 1..30) {
        docker exec $container pg_isready -h 127.0.0.1 -U postgres -d $dbName *> $null
        if ($LASTEXITCODE -eq 0) {
            $acceptsConnections = $true
            break
        }
        Start-Sleep -Seconds 1
    }
    if (!$acceptsConnections) { throw 'The isolated PostgreSQL did not start.' }

    Get-Content -LiteralPath (Join-Path $root 'infra/postgres/provision.sql') -Raw |
        docker exec --interactive $container psql -v ON_ERROR_STOP=1 -U postgres -d $dbName | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Unable to provision isolated PostgreSQL roles.' }
    $published = docker port $container 5432/tcp
    if ($LASTEXITCODE -ne 0 -or $published -notmatch '^127\.0\.0\.1:(\d+)$') { throw 'No isolated loopback PostgreSQL port.' }
    $env:BLOG_TEST_DB_URL = "jdbc:postgresql://127.0.0.1:$($Matches[1])/$dbName"
    $env:BLOG_TEST_RUNTIME_PASSWORD = $environment.DB_PASSWORD
    $env:BLOG_TEST_MIGRATOR_PASSWORD = $environment.FLYWAY_PASSWORD

    $tests = if ($Mode -eq 'Browser') { 'CorrectiveBrowserBackendTest' } else { 'LocalAuthenticationTests,BlogApiTests,BlogCreationTransactionTests,InteractionTransactionTests' }
    $log = Join-Path $run 'maven.log'
    Write-Host "Running $Mode from workspace. Raw Maven log is under temporary/$runName. Queue fixture: $QueueFixture."
    mvn.cmd -B -o -ntp -f (Join-Path $project 'pom.xml') "-Dtest=$tests" "-DargLine=-Djava.io.tmpdir=$($environment.TEMP)" test *> $log
    $result = $LASTEXITCODE
    $secrets = @($environment.POSTGRES_PASSWORD, $environment.DB_PASSWORD, $environment.FLYWAY_PASSWORD)
    if (Test-Path -LiteralPath $ready) {
        $session = Get-Content -LiteralPath $ready -Raw | ConvertFrom-Json
        $secrets += $session.password
    }
    $sanitized = Get-Content -LiteralPath $log -Raw
    foreach ($secret in $secrets) {
        if (![string]::IsNullOrWhiteSpace($secret)) { $sanitized = $sanitized.Replace($secret, '[redacted]') }
    }
    if ($env:USERPROFILE) { $sanitized = $sanitized.Replace($env:USERPROFILE, '[user-profile]') }
    if ($env:USERNAME) { $sanitized = $sanitized.Replace("started by $($env:USERNAME)", 'started by [local-user]') }
    $output = Join-Path $evidence ($runName + '.log')
    [IO.File]::WriteAllText($output, $sanitized, [Text.UTF8Encoding]::new($false))
    if ($result -ne 0) { throw "Maven exited with code $result. See sanitized log." }
} finally {
    $actualLabel = docker inspect --format '{{index .Config.Labels "soulspace.agent-test"}}' $container 2>$null
    if ($actualLabel -eq 'corrective-maintenance' -and $container -match '^soulspace-corrective-test-[a-f0-9]{32}$') {
        docker stop --time 10 $container | Out-Null
    }
    foreach ($name in $previousEnvironment.Keys) {
        [Environment]::SetEnvironmentVariable($name, $previousEnvironment[$name], 'Process')
    }
}
