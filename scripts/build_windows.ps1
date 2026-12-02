$ErrorActionPreference = "Stop"

$CloudflaredVersion = "2026.11.2"
$CloudflaredUrl = "https://github.com/cloudflare/cloudflared/releases/download/$CloudflaredVersion/cloudflared-windows-amd64.exe"
$CloudflaredSha256 = "555b46c85582461d189cac30d14ad05480d612613801be9f110b8ce08c5b2113"
$VendorDir = Join-Path $PSScriptRoot "..\vendor"
$CloudflaredPath = Join-Path $VendorDir "cloudflared.exe"

New-Item -ItemType Directory -Force -Path $VendorDir | Out-Null

if (-not (Test-Path $CloudflaredPath)) {
    Write-Host "Downloading cloudflared $CloudflaredVersion..."
    Invoke-WebRequest -Uri $CloudflaredUrl -OutFile $CloudflaredPath
}

$ActualHash = (Get-FileHash -Path $CloudflaredPath -Algorithm SHA256).Hash.ToLowerInvariant()
if ($ActualHash -ne $CloudflaredSha256) {
    Remove-Item -Force $CloudflaredPath
    throw "cloudflared SHA-256 verification failed. Expected $CloudflaredSha256, got $ActualHash"
}

python -m pip install --upgrade pip
python -m pip install -r (Join-Path $PSScriptRoot "..\requirements.txt") pyinstaller

Push-Location (Join-Path $PSScriptRoot "..")
try {
    pyinstaller --noconfirm --clean --onefile --windowed --name QueenMCP --collect-all mcp --collect-all uvicorn --collect-all starlette --collect-all PySide6 --add-binary "vendor\cloudflared.exe;." main.py
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller failed with exit code $LASTEXITCODE"
    }
}
finally {
    Pop-Location
}

Write-Host "Portable GUI executable created: dist\QueenMCP.exe"
