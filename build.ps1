# Build script for PadKeyboard (PyInstaller onedir, windowed)
# Run from the repository root: .\build.ps1

$ErrorActionPreference = "Stop"

$requiredFiles = @(
    "vendor\scrcpy-win64-v5.1\scrcpy.exe",
    "vendor\scrcpy-win64-v5.1\adb.exe",
    "vendor\ViGEmBus_1.22.0_x64_x86_arm64.exe"
)

foreach ($f in $requiredFiles) {
    if (-not (Test-Path $f)) {
        Write-Error "Missing required vendor binary: $f. See vendor\README.md for download and placement instructions."
        exit 1
    }
}

if (-not (Test-Path "assets\padkeyboard.ico")) {
    Write-Host "Generating application icon..."
    python tools\make_icon.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

$appVersion = python -c "from app_info import APP_VERSION; print(APP_VERSION)"
if ($LASTEXITCODE -ne 0) {
    Write-Error "Failed to read APP_VERSION from app_info.py."
    exit 1
}
$appVersion = $appVersion.Trim()
Write-Host "Building PadKeyboard v$appVersion (onedir, windowed)..."

python -m PyInstaller `
    --noconfirm `
    --clean `
    --windowed `
    --onedir `
    --name "PadKeyboard" `
    --icon "assets\padkeyboard.ico" `
    --distpath "dist" `
    --workpath "build\pyinstaller" `
    --collect-all "vgamepad" `
    --collect-all "customtkinter" `
    --collect-all "darkdetect" `
    --hidden-import "keyboard" `
    --add-data "config.json;." `
    --add-data "assets\padkeyboard.ico;assets" `
    --add-data "vendor\scrcpy-win64-v5.1;vendor\scrcpy-win64-v5.1" `
    --add-data "LICENSE;." `
    --add-data "THIRD_PARTY_LICENSES.md;." `
    --add-data "README.md;." `
    --add-data "README.id.md;." `
    main.py

if ($LASTEXITCODE -ne 0) {
    Write-Error "PyInstaller build failed with exit code $LASTEXITCODE."
    exit $LASTEXITCODE
}

Move-Item -Force "PadKeyboard.spec" "build\PadKeyboard.spec"
Write-Host "Build succeeded: dist\PadKeyboard\PadKeyboard.exe"
