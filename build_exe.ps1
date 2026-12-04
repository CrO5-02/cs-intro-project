param(
    [string]$Python = "python"
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host "[1/3] Install PyInstaller ..."
& $Python -m pip install -r requirements-build.txt
if ($LASTEXITCODE -ne 0) { throw "pip install failed" }

Write-Host "[2/3] Run 17 tests ..."
& $Python -m unittest discover -s tests
if ($LASTEXITCODE -ne 0) { throw "tests failed" }

Write-Host "[3/3] Build one-file EXE ..."
& $Python -m PyInstaller --noconfirm --clean --onefile --windowed `
    --name "逻辑门电路演示器" `
    --distpath dist --workpath build --specpath build `
    app.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }

$exe = Join-Path $PSScriptRoot "dist\逻辑门电路演示器.exe"
Write-Host ""
Write-Host "Done: $exe"
Get-Item $exe | Select-Object Name, Length, LastWriteTime
Write-Host "SHA256:" (Get-FileHash $exe -Algorithm SHA256).Hash

