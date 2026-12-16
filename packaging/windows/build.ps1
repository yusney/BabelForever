# Builds the Windows executables with PyInstaller into dist\ (Windows S4).
# Run from the repository root: powershell -ExecutionPolicy Bypass -File packaging\windows\build.ps1
$ErrorActionPreference = "Stop"
$root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Push-Location $root
try {
    python -m PyInstaller --noconfirm --clean --onefile --console --name babelforever-consola `
        --paths app packaging\windows\consola.py
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller falló (consola)" }
    python -m PyInstaller --noconfirm --clean --onefile --windowed --name BabelForever `
        --paths app packaging\windows\ventana.py
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller falló (ventana)" }
    # Release folder: what the user downloads and unzips.
    $out = Join-Path $root "dist\BabelForever-windows"
    if (Test-Path $out) { Remove-Item -Recurse -Force $out }
    New-Item -ItemType Directory -Force (Join-Path $out "addon") | Out-Null
    Copy-Item dist\BabelForever.exe, dist\babelforever-consola.exe, instalar.ps1, README.md $out
    Copy-Item -Recurse addon\BabelForever (Join-Path $out "addon\BabelForever")
    Compress-Archive -Force -Path (Join-Path $out "*") -DestinationPath (Join-Path $root "dist\BabelForever-windows.zip")
    Write-Host "Listo: dist\BabelForever-windows.zip"
} finally {
    Pop-Location
}
