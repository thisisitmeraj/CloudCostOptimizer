$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
Set-Location $repo
$env:E2E_TEST_PASSWORD = 'compose-validation-only'
$compose = @('compose', '-p', 'cco_m7c', '-f', 'docker-compose.yml', '-f', 'docker-compose.e2e.yml')
function Compose { & docker @compose @args; if ($LASTEXITCODE -ne 0) { throw 'Docker Compose command failed' } }
try {
    Compose exec -T postgres psql -U postgres -d postgres -c 'DROP DATABASE IF EXISTS costoptimizer_m7c_pytest WITH (FORCE)'
    Compose exec -T postgres psql -U postgres -d postgres -c 'CREATE DATABASE costoptimizer_m7c_pytest'
    $checks = 'export DATABASE_URL="${DATABASE_URL%/*}/costoptimizer_m7c_pytest"; alembic upgrade head && alembic check && M3A_TEST_DATABASE=1 python -m unittest discover -s tests'
    Compose run --rm --no-deps backend sh -c $checks
} finally {
    Compose exec -T postgres psql -U postgres -d postgres -c 'DROP DATABASE IF EXISTS costoptimizer_m7c_pytest WITH (FORCE)'
    Remove-Item Env:E2E_TEST_PASSWORD -ErrorAction SilentlyContinue
}
