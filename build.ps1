# 重新打包 LynkAuto.exe（需要带 tkinter 的 Python 3 + PyInstaller）
# 用法： powershell -ExecutionPolicy Bypass -File .\build.ps1 [-PythonPath "C:\Python313\python.exe"]
param(
    [string]$PythonPath = ""
)

$ErrorActionPreference = "Stop"
if ([string]::IsNullOrWhiteSpace($PythonPath)) {
    $PythonPath = Join-Path $env:LOCALAPPDATA "Programs\Python\Python313\python.exe"
}
if (-not (Test-Path -LiteralPath $PythonPath)) {
    throw "Python not found: $PythonPath . Pass -PythonPath with a full Python 3 path that includes tkinter."
}

$root = $PSScriptRoot
& $PythonPath -c "import tkinter" 2>$null
if ($LASTEXITCODE -ne 0) { throw "This Python has no tkinter: $PythonPath" }
& $PythonPath -m PyInstaller --version 2>$null
if ($LASTEXITCODE -ne 0) {
    & $PythonPath -m pip install pyinstaller
}

& $PythonPath -m PyInstaller --noconfirm --clean --onefile --windowed `
    --name LynkAuto `
    --icon (Join-Path $root "assets\app.ico") `
    --add-data (("{0};assets" -f (Join-Path $root "assets"))) `
    --distpath (Join-Path $root "_build\dist") `
    --workpath (Join-Path $root "_build\build") `
    --specpath (Join-Path $root "_build") `
    (Join-Path $root "app_main.py")

Copy-Item (Join-Path $root "_build\dist\LynkAuto.exe") (Join-Path $root "LynkAuto.exe") -Force
Write-Host "Build finished: $(Join-Path $root 'LynkAuto.exe')"
