param([switch]$ExistingBaselineDatabase)

$ErrorActionPreference = 'Stop'
$envPath = Join-Path $PSScriptRoot '.env'
if (Test-Path -LiteralPath $envPath) {
    Write-Host 'Using existing .env. Review it if Compose reports a missing variable.'
    return
}

function New-LocalSecret {
    $bytes = New-Object byte[] 32
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    return [BitConverter]::ToString($bytes).Replace('-', '').ToLowerInvariant()
}

# The original Compose database already has this password stored in its volume.
$dbPassword = if ($ExistingBaselineDatabase) { 'postgres' } else { New-LocalSecret }
$lines = @("POSTGRES_PASSWORD=$dbPassword", "SECRET_KEY=$(New-LocalSecret)", "DEMO_PASSWORD=$(New-LocalSecret)")
$stream = [System.IO.File]::Open($envPath, [System.IO.FileMode]::CreateNew)
try {
    $bytes = [System.Text.Encoding]::ASCII.GetBytes(($lines -join [Environment]::NewLine) + [Environment]::NewLine)
    $stream.Write($bytes, 0, $bytes.Length)
} finally {
    $stream.Dispose()
}
Write-Host 'Created local credentials in .env.'
