$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
Set-Location $repo
$env:E2E_TEST_PASSWORD = 'compose-validation-only'
$keyBytes = [byte[]]::new(32)
$random = [System.Security.Cryptography.RandomNumberGenerator]::Create()
try { $random.GetBytes($keyBytes) } finally { $random.Dispose() }
$env:E2E_SECRET_KEY = [Convert]::ToBase64String($keyBytes)
$compose = @('compose', '-p', 'cco_m7c', '-f', 'docker-compose.yml', '-f', 'docker-compose.e2e.yml')
function Compose { & docker @compose @args; if ($LASTEXITCODE -ne 0) { throw 'Docker Compose command failed' } }
try {
    Compose exec -T postgres psql -U postgres -d postgres -c 'DROP DATABASE IF EXISTS costoptimizer_m7c_pytest WITH (FORCE)'
    Compose exec -T postgres psql -U postgres -d postgres -c 'CREATE DATABASE costoptimizer_m7c_pytest'
    $testDatabase = 'export DATABASE_URL="${DATABASE_URL%/*}/costoptimizer_m7c_pytest"; '
    Compose run --rm --no-deps backend sh -c ($testDatabase + 'alembic upgrade 0003_workflows')
    $before = Compose exec -T postgres psql -qAt -U postgres -d costoptimizer_m7c_pytest -c "SELECT to_regclass('auth_sessions') IS NULL"
    if ($before -ne 'f') { throw 'The original baseline should create auth_sessions from current metadata' }
    Compose run --rm --no-deps backend sh -c ($testDatabase + 'alembic upgrade head && alembic check && alembic downgrade 0003_workflows')
    $before = Compose exec -T postgres psql -qAt -U postgres -d costoptimizer_m7c_pytest -c "SELECT to_regclass('auth_sessions') IS NULL"
    if ($before -ne 't') { throw 'Downgrade to 0003 should remove auth_sessions' }
    $seed = @'
INSERT INTO users (id, email, full_name, role, is_active, created_at, updated_at)
VALUES ('30000000-0000-0000-0000-000000000001', 'upgrade@example.com', 'Upgrade fixture', 'VIEWER', true, now(), now())
'@
    Compose exec -T postgres psql -U postgres -d costoptimizer_m7c_pytest -v ON_ERROR_STOP=1 -c $seed
    Compose run --rm --no-deps backend sh -c ($testDatabase + 'alembic upgrade head && alembic check && M3A_TEST_DATABASE=1 python -m unittest discover -s tests')
    $after = Compose exec -T postgres psql -qAt -U postgres -d costoptimizer_m7c_pytest -c "SELECT count(*) FROM users WHERE email = 'upgrade@example.com' AND role = 'VIEWER'"
    if ($after -ne '1') { throw 'The existing user did not survive the migration' }
    Write-Output 'Existing user preserved during migration from 0003'
} finally {
    Compose exec -T postgres psql -U postgres -d postgres -c 'DROP DATABASE IF EXISTS costoptimizer_m7c_pytest WITH (FORCE)'
    Remove-Item Env:E2E_TEST_PASSWORD -ErrorAction SilentlyContinue
    Remove-Item Env:E2E_SECRET_KEY -ErrorAction SilentlyContinue
}
