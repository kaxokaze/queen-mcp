$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$VendorDir = Join-Path $RepoRoot "vendor"
$CloudflaredPath = Join-Path $VendorDir "cloudflared.exe"

# Pinned official Cloudflare release asset and SHA-256 from cloudflare/cloudflared.
$CloudflaredVersion = "2026.11.2"
$CloudflaredUrl = "https://github.com/cloudflare/cloudflared/releases/download/$CloudflaredVersion/cloudflared-windows-amd64.exe"
$ExpectedSha256 = "555b46c85582461d189cac30d14ad05480d612613801be9f110b8ce08c5b2113"

New-Item -ItemType Directory -Force -Path $VendorDir | Out-Null
Write-Host "Downloading cloudflared $CloudflaredVersion..."
Invoke-WebRequest -Uri $CloudflaredUrl -OutFile $CloudflaredPath

$ActualSha256 = (Get-FileHash -Path $CloudflaredPath -Algorithm SHA256).Hash.ToLowerInvariant()
if ($ActualSha256 -ne $ExpectedSha256) {
    Remove-Item -Force $CloudflaredPath
    throw "cloudflared SHA-256 mismatch. Expected $ExpectedSha256 but got $ActualSha256"
}

& $CloudflaredPath --version
if ($LASTEXITCODE -ne 0) {
    throw "The verified cloudflared binary could not run."
}

Push-Location $RepoRoot
try {
    python -m pip install --upgrade pip
    python -m pip install -r requirements.txt "mcp[cli]==2.2.0" pyinstaller

    $PyInstallerArgs = @(
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name", "QueenMCP",
        "--collect-all", "mcp",
        "--collect-all", "mcp_types",
        "--collect-all", "uvicorn",
        "--collect-all", "starlette",
        "--collect-all", "PySide6",
        "--collect-all", "shiboken6",
        "--collect-all", "httpx2",
        "--add-binary", "vendor\cloudflared.exe;.",
        "main.py"
    )
    python -m PyInstaller @PyInstallerArgs
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller failed with exit code $LASTEXITCODE"
    }

    $PortableExe = Join-Path $RepoRoot "dist\QueenMCP.exe"
    if (-not (Test-Path $PortableExe)) {
        throw "Expected portable GUI was not created: $PortableExe"
    }

    Write-Host "Running smoke test from the packaged executable..."
    & $PortableExe --self-test
    if ($LASTEXITCODE -ne 0) {
        $SelfTestLog = Join-Path $env:TEMP "QueenMCP-self-test.log"
        if (Test-Path $SelfTestLog) {
            Get-Content $SelfTestLog
        }
        throw "Packaged QueenMCP.exe self-test failed."
    }

    $Item = Get-Item $PortableExe
    Write-Host "PASS: portable GUI executable created and self-tested."
    Write-Host ("File: {0} ({1:N1} MB)" -f $Item.FullName, ($Item.Length / 1MB))
}
finally {
    Pop-Location
}
