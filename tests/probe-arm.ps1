$ErrorActionPreference = "Stop"
$available = $false
if (Get-Command wsl.exe -ErrorAction SilentlyContinue) {
    $kernel = & wsl.exe --system --exec uname -r 2>&1 | Out-String
    $available = ($LASTEXITCODE -eq 0 -and $kernel -match '(?i)WSL2')
} else {
    $kernel = 'WSL executable unavailable'
}
if ($available) {
    'available=true' >> $env:GITHUB_OUTPUT
    "WSL 2 system kernel detected. Starting image tests." >> $env:GITHUB_STEP_SUMMARY
} else {
    'available=false' >> $env:GITHUB_OUTPUT
    "Windows ARM64 image test UNAVAILABLE. WSL system probe returned: $kernel" >> $env:GITHUB_STEP_SUMMARY
}
