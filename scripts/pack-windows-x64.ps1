$ErrorActionPreference = "Stop"

# Paths configuration
$projectRoot = Resolve-Path "$PSScriptRoot\.."
$stagingDir = Join-Path $projectRoot "staging_x64"
$zipFile = Join-Path $projectRoot "ohio_dps_crm_x64.zip"

Write-Host "===================================================" -ForegroundColor Cyan
Write-Host "  Ohio DPS Triage CRM - Windows x64 Packager" -ForegroundColor Cyan
Write-Host "===================================================" -ForegroundColor Cyan
Write-Host "Project Root: $projectRoot"
Write-Host "Staging Dir:  $stagingDir"
Write-Host "Output Zip:   $zipFile"
Write-Host ""

# Clean previous zip or staging directory
if (Test-Path $zipFile) {
    Write-Host "[+] Removing existing zip archive..." -ForegroundColor Yellow
    Remove-Item -Path $zipFile -Force
}
if (Test-Path $stagingDir) {
    Write-Host "[+] Removing existing staging folder..." -ForegroundColor Yellow
    Remove-Item -Path $stagingDir -Recurse -Force
}

# Create staging directory
New-Item -ItemType Directory -Path $stagingDir | Out-Null
Write-Host "[OK] Created staging directory." -ForegroundColor Green

# Define files and folders to package
$itemsToPackage = @(
    "dashboard",
    "db",
    "ingestion",
    "processing",
    "leads_crm.db",
    "setup.bat",
    "requirements.txt",
    "INDEX.md",
    "AGENT.md"
)

# Verify required binary environments exist
$requiredBins = @("python_embed", "playwright_browsers")
foreach ($bin in $requiredBins) {
    $path = Join-Path $projectRoot $bin
    if (-not (Test-Path $path)) {
        Write-Error "Required binary folder '$bin' is missing from $projectRoot. Please ensure embedded python and playwright browsers are present."
    }
}

# Copy binary runtime environments
foreach ($bin in $requiredBins) {
    Write-Host "[+] Copying $bin to staging..." -ForegroundColor Yellow
    $src = Join-Path $projectRoot $bin
    $dest = Join-Path $stagingDir $bin
    Copy-Item -Path $src -Destination $dest -Recurse -Force
}

# Copy standard project items
foreach ($item in $itemsToPackage) {
    $src = Join-Path $projectRoot $item
    if (Test-Path $src) {
        Write-Host "[+] Copying $item to staging..." -ForegroundColor Yellow
        $dest = Join-Path $stagingDir $item
        Copy-Item -Path $src -Destination $dest -Recurse -Force
    } else {
        Write-Warning "Item '$item' was not found in project root."
    }
}

# Handle launcher_x64.exe -> launcher.exe in staging
$launcherSrc = Join-Path $projectRoot "launcher_x64.exe"
if (-not (Test-Path $launcherSrc)) {
    $launcherSrc = Join-Path $projectRoot "launcher.exe"
}

if (Test-Path $launcherSrc) {
    $launcherDest = Join-Path $stagingDir "launcher.exe"
    Write-Host "[+] Copying $launcherSrc as launcher.exe..." -ForegroundColor Yellow
    Copy-Item -Path $launcherSrc -Destination $launcherDest -Force
} else {
    Write-Error "Launcher executable not found!"
}

# Compress staging directory into ZIP
Write-Host ""
Write-Host "[+] Compressing staging directory into ZIP..." -ForegroundColor Yellow
Compress-Archive -Path "$stagingDir\*" -DestinationPath $zipFile -Force
Write-Host "[OK] Compression completed successfully!" -ForegroundColor Green

# Cleanup staging directory
Write-Host "[+] Cleaning up staging directory..." -ForegroundColor Yellow
Remove-Item -Path $stagingDir -Recurse -Force

Write-Host ""
Write-Host "===================================================" -ForegroundColor Green
Write-Host "  ZIP Package Created Successfully at:" -ForegroundColor Green
Write-Host "  $zipFile" -ForegroundColor Green
Write-Host "===================================================" -ForegroundColor Green
