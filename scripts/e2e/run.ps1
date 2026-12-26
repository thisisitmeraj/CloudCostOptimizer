param([switch]$KeepStack)
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
Set-Location $repo
$env:E2E_TEST_PASSWORD = 'e2e-' + [guid]::NewGuid().ToString('N')
$keyBytes = [byte[]]::new(32)
$random = [System.Security.Cryptography.RandomNumberGenerator]::Create()
try { $random.GetBytes($keyBytes) } finally { $random.Dispose() }
$env:E2E_SECRET_KEY = [Convert]::ToBase64String($keyBytes)
$compose = @('compose', '-p', 'cco_m7c', '-f', 'docker-compose.yml', '-f', 'docker-compose.e2e.yml')
function Compose { & docker @compose @args; if ($LASTEXITCODE -ne 0) { throw 'Docker Compose command failed' } }
try {
    Compose stop backend frontend
    Compose up -d --wait postgres redis
    Compose exec -T postgres psql -U postgres -d postgres -c 'DROP DATABASE IF EXISTS costoptimizer_e2e WITH (FORCE)'
    Compose exec -T postgres psql -U postgres -d postgres -c 'CREATE DATABASE costoptimizer_e2e'
    Compose build backend
    Compose run --rm --no-deps backend alembic upgrade head
    Compose run --rm --no-deps backend python -m scripts.seed_e2e_data
    Compose up -d --wait --no-build backend
    Compose build frontend
    Compose up -d --wait --no-build frontend
    Set-Location (Join-Path $repo 'frontend')
    & npx playwright test
    if ($LASTEXITCODE -ne 0) { throw 'Playwright tests failed' }
} finally {
    Set-Location $repo
    if (-not $KeepStack) { Compose stop }
    Remove-Item Env:E2E_TEST_PASSWORD -ErrorAction SilentlyContinue
    Remove-Item Env:E2E_SECRET_KEY -ErrorAction SilentlyContinue
}
