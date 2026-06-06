param (
    [switch]$Build
)

$ErrorActionPreference = "Stop"

# Get current script path and project root
$projectRoot = Resolve-Path "$PSScriptRoot\.."
$desktopPath = [System.IO.Path]::Combine($env:USERPROFILE, "Desktop")

Write-Host "===================================================" -ForegroundColor Cyan
Write-Host "  Ohio DPS Triage CRM - Desktop Deployer" -ForegroundColor Cyan
Write-Host "===================================================" -ForegroundColor Cyan
Write-Host "Project Root: $projectRoot"
Write-Host "Desktop Path: $desktopPath"
Write-Host ""

if ($Build) {
    # Option 1: Build a self-contained PyInstaller executable and copy it
    Write-Host "[+] Option: Standalone Executable Build requested..." -ForegroundColor Yellow
    
    # Run the Windows build script
    $buildScript = Join-Path $projectRoot "scripts\build-windows.ps1"
    if (Test-Path $buildScript) {
        Write-Host "[+] Running build script..."
        & $buildScript -Architecture x64
        
        $builtExe = Join-Path $projectRoot "dist\dashboard-x64.exe"
        if (Test-Path $builtExe) {
            $destPath = Join-Path $desktopPath "Ohio_DPS_CRM_Dashboard.exe"
            Write-Host "[+] Copying built executable to Desktop: $destPath" -ForegroundColor Green
            Copy-Item -Path $builtExe -Destination $destPath -Force
            Write-Host "[✓] Standalone executable deployed to Desktop successfully!" -ForegroundColor Green
        } else {
            Write-Error "Could not find built executable at $builtExe"
        }
    } else {
        Write-Error "Could not find build script at $buildScript"
    }
} else {
    # Option 2: Create a Desktop shortcut pointing to local launcher_x64.exe (Instant)
    Write-Host "[+] Option: Creating Desktop shortcut (Instant)..." -ForegroundColor Yellow
    
    $launcherPath = Join-Path $projectRoot "launcher_x64.exe"
    if (-not (Test-Path $launcherPath)) {
        # Fallback to standard launcher if x64 specific is missing
        $launcherPath = Join-Path $projectRoot "launcher.exe"
    }
    
    if (Test-Path $launcherPath) {
        $shortcutPath = Join-Path $desktopPath "Ohio DPS CRM.lnk"
        Write-Host "[+] Creating shortcut at: $shortcutPath"
        
        try {
            $wshShell = New-Object -ComObject WScript.Shell
            $shortcut = $wshShell.CreateShortcut($shortcutPath)
            $shortcut.TargetPath = $launcherPath
            $shortcut.WorkingDirectory = $projectRoot
            $shortcut.Description = "Ohio DPS Triage CRM Dashboard"
            $shortcut.IconLocation = "$launcherPath,0"
            $shortcut.Save()
            Write-Host "[✓] Desktop shortcut created successfully!" -ForegroundColor Green
            Write-Host "    Double-click the shortcut on your Desktop to run the application." -ForegroundColor Green
        } catch {
            Write-Error "Failed to create shortcut: $_"
        }
    } else {
        Write-Error "Launcher executable not found at $launcherPath"
    }
}
