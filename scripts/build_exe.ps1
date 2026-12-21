# Build ScopeLite.exe (onedir bundle) via PyInstaller
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Push-Location $Root
try {
    $PyInstaller = Join-Path $Root ".venv\Scripts\pyinstaller.exe"
    $IconPath = Join-Path $Root "src\scopelite\assets\scopelite.ico"
    $AssetsDir = Join-Path $Root "src\scopelite\assets"

    & $PyInstaller `
        --noconfirm `
        --clean `
        --windowed `
        --onedir `
        --name "ScopeLite" `
        --icon "$IconPath" `
        --paths "src" `
        --add-data "$AssetsDir;scopelite/assets" `
        --exclude-module PySide6.QtWebEngineCore `
        --exclude-module PySide6.QtWebEngineWidgets `
        --exclude-module PySide6.QtWebEngineQuick `
        --exclude-module PySide6.QtPdf `
        --exclude-module PySide6.QtPdfWidgets `
        --exclude-module PySide6.QtQml `
        --exclude-module PySide6.QtQuick `
        --exclude-module PySide6.Qt3DCore `
        --exclude-module PySide6.Qt3DRender `
        --exclude-module PySide6.QtCharts `
        --exclude-module PySide6.QtGraphs `
        --exclude-module tkinter `
        "src\scopelite\__main__.py"
}
finally {
    Pop-Location
}
