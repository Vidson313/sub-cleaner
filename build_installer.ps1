# =============================================================================
# SubCleaner — Build & Package Automation Script
# =============================================================================
# This script automates the full build pipeline:
#   1. Activates virtual environment
#   2. Runs PyInstaller to create the single-file EXE
#   3. Runs Inno Setup to create the installer
#
# Prerequisites:
#   - Python 3.10+ with .venv in project root
#   - PyInstaller installed in venv:  pip install pyinstaller
#   - Inno Setup 6 installed:        https://jrsoftware.org/isdl.php
#   - xray.exe, geoip.dat, geosite.dat in project root
# =============================================================================

param(
    [switch]$SkipPyInstaller,
    [switch]$SkipInnoSetup,
    [switch]$Clean
)

$ErrorActionPreference = "Stop"
$ProjectRoot = $PSScriptRoot

Write-Host ""
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  SubCleaner Build Pipeline" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host ""

# ── Step 0: Clean previous builds ─────────────────────────────────────────
if ($Clean) {
    Write-Host "[0] Cleaning previous build artifacts..." -ForegroundColor Yellow
    if (Test-Path "$ProjectRoot\build") { Remove-Item "$ProjectRoot\build" -Recurse -Force }
    if (Test-Path "$ProjectRoot\dist")  { Remove-Item "$ProjectRoot\dist"  -Recurse -Force }
    if (Test-Path "$ProjectRoot\installer_output") { Remove-Item "$ProjectRoot\installer_output" -Recurse -Force }
    Write-Host "    Cleaned." -ForegroundColor Green
    Write-Host ""
}

# ── Step 1: Verify prerequisites ──────────────────────────────────────────
Write-Host "[1] Checking prerequisites..." -ForegroundColor Yellow

$requiredFiles = @("xray.exe", "geoip.dat", "geosite.dat", "main.py", "SubCleaner.spec")
$missingFiles = @()
foreach ($f in $requiredFiles) {
    if (-not (Test-Path "$ProjectRoot\$f")) {
        $missingFiles += $f
    }
}

if ($missingFiles.Count -gt 0) {
    Write-Host "    ERROR: Missing required files:" -ForegroundColor Red
    foreach ($f in $missingFiles) {
        Write-Host "      - $f" -ForegroundColor Red
    }
    Write-Host ""
    Write-Host "    Download xray.exe, geoip.dat, geosite.dat from:" -ForegroundColor Red
    Write-Host "    https://github.com/XTLS/Xray-core/releases" -ForegroundColor Red
    exit 1
}

# Check FONTS directory
if (-not (Test-Path "$ProjectRoot\FONTS")) {
    Write-Host "    ERROR: FONTS directory not found!" -ForegroundColor Red
    exit 1
}

Write-Host "    All required files present." -ForegroundColor Green
Write-Host ""

# ── Step 2: Activate virtual environment ──────────────────────────────────
Write-Host "[2] Activating virtual environment..." -ForegroundColor Yellow

$venvPath = "$ProjectRoot\.venv\Scripts\Activate.ps1"
if (Test-Path $venvPath) {
    & $venvPath
    Write-Host "    Virtual environment activated." -ForegroundColor Green
} else {
    Write-Host "    WARNING: .venv not found, using system Python." -ForegroundColor DarkYellow
    Write-Host "    Run: python -m venv .venv  &&  .venv\Scripts\activate  &&  pip install -r requirements.txt" -ForegroundColor DarkYellow
}
Write-Host ""

# ── Step 3: PyInstaller Build ────────────────────────────────────────────
if (-not $SkipPyInstaller) {
    Write-Host "[3] Running PyInstaller..." -ForegroundColor Yellow

    # Check if pyinstaller is available
    $pyinstaller = Get-Command pyinstaller -ErrorAction SilentlyContinue
    if (-not $pyinstaller) {
        Write-Host "    ERROR: PyInstaller not found!" -ForegroundColor Red
        Write-Host "    Install it: pip install pyinstaller" -ForegroundColor Red
        exit 1
    }

    Push-Location $ProjectRoot
    try {
        pyinstaller SubCleaner.spec --noconfirm
        Write-Host "    PyInstaller build complete." -ForegroundColor Green
    } finally {
        Pop-Location
    }

    # Verify output
    if (-not (Test-Path "$ProjectRoot\dist\SubCleaner.exe")) {
        Write-Host "    ERROR: SubCleaner.exe not found in dist/!" -ForegroundColor Red
        exit 1
    }

    $exeSize = (Get-Item "$ProjectRoot\dist\SubCleaner.exe").Length / 1MB
    Write-Host "    Output: dist\SubCleaner.exe ($([math]::Round($exeSize, 1)) MB)" -ForegroundColor Green
    Write-Host ""
} else {
    Write-Host "[3] Skipping PyInstaller (SkipPyInstaller flag)" -ForegroundColor DarkYellow
    if (-not (Test-Path "$ProjectRoot\dist\SubCleaner.exe")) {
        Write-Host "    ERROR: dist\SubCleaner.exe not found! Run PyInstaller first." -ForegroundColor Red
        exit 1
    }
    Write-Host ""
}

# ── Step 4: Inno Setup Build ──────────────────────────────────────────────
if (-not $SkipInnoSetup) {
    Write-Host "[4] Running Inno Setup..." -ForegroundColor Yellow

    # Find Inno Setup compiler
    $isccPaths = @(
        "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
        "${env:ProgramFiles}\Inno Setup 6\ISCC.exe",
        "${env:ProgramFiles(x86)}\Inno Setup 5\ISCC.exe",
        "${env:ProgramFiles}\Inno Setup 5\ISCC.exe"
    )

    $iscc = $null
    foreach ($p in $isccPaths) {
        if (Test-Path $p) {
            $iscc = $p
            break
        }
    }

    if (-not $iscc) {
        Write-Host "    ERROR: Inno Setup not found!" -ForegroundColor Red
        Write-Host "    Download from: https://jrsoftware.org/isdl.php" -ForegroundColor Red
        Write-Host "    Or skip with: -SkipInnoSetup" -ForegroundColor DarkYellow
        exit 1
    }

    Write-Host "    Using: $iscc" -ForegroundColor DarkGray

    Push-Location $ProjectRoot
    try {
        & $iscc "installer.iss"
        Write-Host "    Inno Setup build complete." -ForegroundColor Green
    } finally {
        Pop-Location
    }

    # Verify installer output
    $installerDir = "$ProjectRoot\installer_output"
    if (Test-Path $installerDir) {
        $installerFiles = Get-ChildItem $installerDir -Filter "SubCleaner_Setup_*.exe"
        if ($installerFiles.Count -gt 0) {
            $installer = $installerFiles[0]
            $installerSize = $installer.Length / 1MB
            Write-Host "    Output: $installerDir\$($installer.Name) ($([math]::Round($installerSize, 1)) MB)" -ForegroundColor Green
        } else {
            Write-Host "    WARNING: Installer EXE not found in installer_output/" -ForegroundColor DarkYellow
        }
    }
    Write-Host ""
} else {
    Write-Host "[4] Skipping Inno Setup (SkipInnoSetup flag)" -ForegroundColor DarkYellow
    Write-Host ""
}

# ── Summary ────────────────────────────────────────────────────────────────
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  Build Complete!" -ForegroundColor Green
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "  Next steps:" -ForegroundColor White
Write-Host "  1. Test: Run dist\SubCleaner.exe to verify" -ForegroundColor White
Write-Host "  2. Package: Upload installer_output\SubCleaner_Setup_*.exe to GitHub Releases" -ForegroundColor White
Write-Host "  3. Push: git push origin main" -ForegroundColor White
Write-Host ""