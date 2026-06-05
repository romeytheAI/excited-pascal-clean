#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Universal build script wrapper for cross-platform builds
    
.DESCRIPTION
    Detects OS and delegates to appropriate build script.
    Supports Windows and Linux builds.
    
.PARAMETER Architecture
    Target architecture: x64, x86, arm64
    
.PARAMETER Clean
    Clean build artifacts before building
    
.EXAMPLE
    .\scripts\build.ps1 -Architecture x64 -Clean
#>

param(
    [Parameter(Mandatory=$false)]
    [ValidateSet("x64", "x86", "arm64")]
    [string]$Architecture = "x64",
    
    [Parameter(Mandatory=$false)]
    [switch]$Clean
)

$ErrorActionPreference = "Stop"

# Detect OS
$isWindows = $PSVersionTable.PSVersion.Major -ge 6 -and $PSVersionTable.Platform -eq "Win32NT" -or 
             $PSVersionTable.PSVersion.Major -lt 6

if ($isWindows -or $env:OS -eq "Windows_NT") {
    Write-Host "Detected Windows OS - delegating to Windows build script" -ForegroundColor Yellow
    $scriptPath = Join-Path $PSScriptRoot "build-windows.ps1"
    if ($Clean) {
        & $scriptPath -Architecture $Architecture -Clean
    } else {
        & $scriptPath -Architecture $Architecture
    }
} else {
    Write-Host "Detected Unix-like OS - delegating to Linux build script" -ForegroundColor Yellow
    $scriptPath = Join-Path $PSScriptRoot "build-linux.sh"
    bash $scriptPath $Architecture $(if ($Clean) { "--clean" })
}
