#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Cross-platform Windows build script for Ohio DPS CRM Dashboard
    
.DESCRIPTION
    Builds PyInstaller executables for Windows x64, x86, and ARM64.
    Produces standalone .exe files in dist/ directory.
    
.PARAMETER Architecture
    Target architecture: x64, x86, or arm64 (default: x64)
    
.PARAMETER Clean
    Clean dist/ and build/ directories before building
    
.EXAMPLE
    .\scripts\build-windows.ps1 -Architecture x64
    .\scripts\build-windows.ps1 -Architecture x86 -Clean
    .\scripts\build-windows.ps1 -Architecture arm64
#>

param(
    [Parameter(Mandatory=$false)]
    [ValidateSet("x64", "x86", "arm64")]
    [string]$Architecture = "x64",
    
    [Parameter(Mandatory=$false)]
    [switch]$Clean
)

$ErrorActionPreference = "Stop"
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectRoot = Split-Path -Parent $scriptDir

Write-Host "Ohio DPS CRM Dashboard - Windows Build Script" -ForegroundColor Cyan
Write-Host "==============================================" -ForegroundColor Cyan
Write-Host "Architecture: $Architecture" -ForegroundColor Yellow
Write-Host "Project Root: $projectRoot" -ForegroundColor Yellow
Write-Host ""

# Clean if requested
if ($Clean) {
    Write-Host "Cleaning build artifacts..." -ForegroundColor Yellow
    Remove-Item -Path "$projectRoot/dist" -Recurse -ErrorAction SilentlyContinue
    Remove-Item -Path "$projectRoot/build" -Recurse -ErrorAction SilentlyContinue
    Remove-Item -Path "$projectRoot/.venv/.cache" -Recurse -ErrorAction SilentlyContinue
    Write-Host "Cleaned." -ForegroundColor Green
}

# Ensure dist directory exists
New-Item -ItemType Directory -Path "$projectRoot/dist" -ErrorAction SilentlyContinue | Out-Null

# Step 1: Verify Python environment
Write-Host "Step 1: Checking Python environment..." -ForegroundColor Cyan
$pythonExe = "$projectRoot/.venv/Scripts/python.exe"
if (-not (Test-Path $pythonExe)) {
    Write-Host "ERROR: Virtual environment not found at $pythonExe" -ForegroundColor Red
    Write-Host "Run: python -m venv .venv" -ForegroundColor Yellow
    exit 1
}
$pythonVersion = & $pythonExe --version 2>&1
Write-Host "✓ Found: $pythonVersion" -ForegroundColor Green

# Step 2: Install/upgrade build dependencies
Write-Host "Step 2: Installing build dependencies..." -ForegroundColor Cyan
& $pythonExe -m pip install --upgrade pip setuptools wheel pyinstaller 2>&1 | Select-Object -Last 3
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Failed to install build dependencies" -ForegroundColor Red
    exit 1
}
Write-Host "✓ Dependencies installed" -ForegroundColor Green

# Step 3: Install project dependencies
Write-Host "Step 3: Installing project dependencies..." -ForegroundColor Cyan
& $pythonExe -m pip install -r "$projectRoot/requirements.txt" 2>&1 | Select-Object -Last 3
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Failed to install project dependencies" -ForegroundColor Red
    exit 1
}
Write-Host "✓ Project dependencies installed" -ForegroundColor Green

# Step 4: Install Playwright browsers
Write-Host "Step 4: Installing Playwright browsers..." -ForegroundColor Cyan
& $pythonExe -m playwright install chromium 2>&1 | Select-Object -Last 3
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Failed to install Playwright browsers" -ForegroundColor Red
    exit 1
}
Write-Host "✓ Playwright browsers installed" -ForegroundColor Green

# Step 5: Build with PyInstaller
Write-Host "Step 5: Building with PyInstaller (arch=$Architecture)..." -ForegroundColor Cyan

$outputExe = "dashboard-$Architecture.exe"
$onefile = "--onefile"

# Determine architecture-specific flags
$archFlags = @()
switch ($Architecture) {
    "x64" {
        $archFlags = @("--target-arch=x64")
    }
    "x86" {
        $archFlags = @("--target-arch=x86")
    }
    "arm64" {
        $archFlags = @("--target-arch=arm64")
    }
}

$pyinstallerCmd = @(
    "-m", "PyInstaller",
    "$onefile",
    "--distpath=$projectRoot/dist",
    "--buildpath=$projectRoot/build",
    "--specpath=$projectRoot",
    "--name=$($outputExe -replace '\.exe$', '')",
    "--console",
    "--add-data=requirements.txt:.",
    "--collect-all=streamlit",
    "--collect-all=playwright",
    "--collect-all=sqlalchemy"
) + $archFlags + @("$projectRoot/dashboard/app.py")

Write-Host "PyInstaller command: python $($pyinstallerCmd -join ' ')" -ForegroundColor Gray
& $pythonExe @pyinstallerCmd
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: PyInstaller build failed" -ForegroundColor Red
    exit 1
}

$outputPath = "$projectRoot/dist/$outputExe"
if (Test-Path $outputPath) {
    $size = (Get-Item $outputPath).Length / 1MB
    Write-Host "✓ Build succeeded!" -ForegroundColor Green
    Write-Host "  Output: $outputPath ($([math]::Round($size, 2)) MB)" -ForegroundColor Green
    exit 0
} else {
    Write-Host "ERROR: Build output not found at $outputPath" -ForegroundColor Red
    exit 1
}
