# Run only against the isolated cco_m7c containers after the E2E fixture is seeded.
$ErrorActionPreference = 'Stop'
$root = 'http://127.0.0.1:3100/api/v1'
$container = 'cco_m7c-backend-1'
$redis = 'cco_m7c-redis-1'
$redisStopped = $false

function Request-Status($method, $path, $headers = @{}, $body = $null) {
    $arguments = @{ Method = $method; Uri = "$root$path"; Headers = $headers;
        SkipHttpErrorCheck = $true; TimeoutSec = 20 }
    if ($null -ne $body) {
        $arguments.Body = ($body | ConvertTo-Json -Compress)
        $arguments.ContentType = 'application/json'
    }
    return Invoke-WebRequest @arguments
}

try {
    $entry = docker inspect --format '{{range .Config.Env}}{{println .}}{{end}}' $container |
        Where-Object { $_.StartsWith('E2E_TEST_PASSWORD=') } | Select-Object -First 1
    if (-not $entry) { throw 'Isolated test password is unavailable' }
    $password = $entry.Substring('E2E_TEST_PASSWORD='.Length)
    $login = Request-Status POST '/auth/login' @{} @{ email = 'e2e-alice@example.com'; password = $password }
    if ($login.StatusCode -ne 200) { throw "Isolated login: $($login.StatusCode)" }
    $tokens = $login.Content | ConvertFrom-Json
    $headers = @{ Authorization = "Bearer $($tokens.access_token)" }
    if ((Request-Status GET '/auth/me' $headers).StatusCode -ne 200) { throw 'Pre-outage auth failed' }

    docker stop $redis | Out-Null
    $redisStopped = $true
    $ready = (Request-Status GET '/health/ready').StatusCode
    $me = (Request-Status GET '/auth/me' $headers).StatusCode
    $refresh = (Request-Status POST '/auth/refresh' @{} @{ refresh_token = $tokens.refresh_token }).StatusCode
    $logout = (Request-Status POST '/auth/logout' @{} @{ refresh_token = $tokens.refresh_token }).StatusCode
    if ($ready -ne 200 -or $me -ne 200 -or $refresh -ne 503 -or $logout -ne 204) {
        throw "Redis outage status mismatch: ready=$ready me=$me refresh=$refresh logout=$logout"
    }
    Write-Output "Redis outage: ready=$ready me=$me refresh=$refresh logout=$logout"

    docker start $redis | Out-Null
    $redisStopped = $false
    $revoked = (Request-Status GET '/auth/me' $headers).StatusCode
    if ($revoked -ne 401) { throw "Logout did not revoke access: $revoked" }
    Write-Output "Post-outage revoked access=$revoked"

    docker restart $container | Out-Null
    $healthy = $false
    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        Start-Sleep -Seconds 1
        if ((docker inspect --format '{{.State.Health.Status}}' $container) -eq 'healthy') {
            $healthy = $true
            break
        }
    }
    if (-not $healthy) { throw 'Isolated backend did not become healthy after restart' }
    $loginAfter = Request-Status POST '/auth/login' @{} @{ email = 'e2e-alice@example.com'; password = $password }
    if ($loginAfter.StatusCode -ne 200) { throw "Login after restart: $($loginAfter.StatusCode)" }
    $accessAfter = ($loginAfter.Content | ConvertFrom-Json).access_token
    $cost = (Request-Status GET '/costs/summary?subscription_id=10000000-0000-0000-0000-000000000001' @{ Authorization = "Bearer $accessAfter" }).StatusCode
    $readyAfter = (Request-Status GET '/health/ready').StatusCode
    if ($cost -ne 200 -or $readyAfter -ne 200) { throw "Post-restart status mismatch: ready=$readyAfter cost=$cost" }
    Write-Output "Backend restart: ready=$readyAfter authenticated_cost=$cost"
}
finally {
    if ($redisStopped) { docker start $redis | Out-Null }
    Remove-Variable password, tokens, accessAfter -ErrorAction SilentlyContinue
}
