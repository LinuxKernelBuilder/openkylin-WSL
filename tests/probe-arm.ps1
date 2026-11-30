$ErrorActionPreference = "Stop"
$env:WSL_UTF8 = "1"
$available = $false
if (Get-Command wsl.exe -ErrorAction SilentlyContinue) {
    $kernel = & wsl.exe --system --exec uname -r 2>&1 | Out-String
    $probeExit = $LASTEXITCODE
    $available = ($probeExit -eq 0 -and $kernel -match '(?i)WSL2')
} else {
    $kernel = 'WSL executable unavailable'
    $probeExit = $null
}
$summary = if ($available) {
    'available=true' >> $env:GITHUB_OUTPUT
    "WSL 2 system kernel detected. Starting image tests."
} else {
    'available=false' >> $env:GITHUB_OUTPUT
    "Windows ARM64 image test UNAVAILABLE. WSL system probe exit code $probeExit. $kernel"
}
Write-Output $summary
$summary >> $env:GITHUB_STEP_SUMMARY
@{available=$available; exit_code=$probeExit; diagnostic=$kernel.Trim()} |
    ConvertTo-Json | Set-Content -Encoding utf8 arm-capability.json
# A successful capability report can describe an unavailable test environment.
exit 0
