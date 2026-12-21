# Build PadKeyboard and its Windows installer
# Run from the repository root: .\build.ps1

$ErrorActionPreference = "Stop"

# Keep build tools' temporary files and caches inside the repository.
$buildRoot = Join-Path $PSScriptRoot "build"
$env:TEMP = Join-Path $buildRoot "temp"
$env:TMP = $env:TEMP
$env:PYINSTALLER_CONFIG_DIR = Join-Path $buildRoot "pyinstaller-cache"
$env:LOCALAPPDATA = Join-Path $buildRoot "local-appdata"
$env:APPDATA = Join-Path $buildRoot "appdata"
$env:PYTHONDONTWRITEBYTECODE = "1"
foreach ($directory in @($buildRoot, $env:TEMP, $env:PYINSTALLER_CONFIG_DIR, $env:LOCALAPPDATA, $env:APPDATA)) {
    New-Item -ItemType Directory -Force -Path $directory | Out-Null
}
Set-Location $PSScriptRoot

$compilerCommand = Get-Command "ISCC.exe" -ErrorAction SilentlyContinue
$compiler = if ($compilerCommand) { $compilerCommand.Source } else { $null }
if (-not $compiler) {
    foreach ($base in @($env:ProgramFiles, ${env:ProgramFiles(x86)})) {
        if ($base) {
            foreach ($release in @("Inno Setup 7", "Inno Setup 6")) {
                $candidate = Join-Path $base "$release\ISCC.exe"
                if (Test-Path -LiteralPath $candidate) { $compiler = $candidate; break }
            }
        }
        if ($compiler) { break }
    }
}
if (-not $compiler) {
    throw "Inno Setup compiler not found. Install Inno Setup before building the installer."
}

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
    --icon "$PSScriptRoot\assets\padkeyboard.ico" `
    --distpath "dist" `
    --workpath "build\pyinstaller" `
    --specpath "build" `
    --collect-all "vgamepad" `
    --collect-all "customtkinter" `
    --collect-all "darkdetect" `
    --hidden-import "keyboard" `
    --add-data "$PSScriptRoot\config.json;." `
    --add-data "$PSScriptRoot\assets\padkeyboard.ico;assets" `
    --add-data "$PSScriptRoot\vendor\scrcpy-win64-v5.1;vendor\scrcpy-win64-v5.1" `
    --add-data "$PSScriptRoot\LICENSE;." `
    --add-data "$PSScriptRoot\THIRD_PARTY_LICENSES.md;." `
    --add-data "$PSScriptRoot\README.md;." `
    --add-data "$PSScriptRoot\README.id.md;." `
    main.py

if ($LASTEXITCODE -ne 0) {
    Write-Error "PyInstaller build failed with exit code $LASTEXITCODE."
    exit $LASTEXITCODE
}

Write-Host "Build succeeded: dist\PadKeyboard\PadKeyboard.exe"

New-Item -ItemType Directory -Force -Path "installer_output" | Out-Null
& $compiler "/DAppVersion=$appVersion" "installer\PadKeyboard.iss"
if ($LASTEXITCODE -ne 0) {
    Write-Error "Inno Setup failed with exit code $LASTEXITCODE."
    exit $LASTEXITCODE
}
Write-Host "Installer built: installer_output\PadKeyboard-Setup-$appVersion.exe"
