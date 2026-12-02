$ErrorActionPreference = "Stop"
python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller
pyinstaller --noconfirm --clean --windowed --name QueenMCP --collect-all mcp --collect-all uvicorn --collect-all starlette main.py
Write-Host "Build complete: dist/QueenMCP/QueenMCP.exe"
