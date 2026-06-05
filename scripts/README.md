# Build Scripts

This directory contains build scripts for Ohio DPS CRM Dashboard.

## Files

- **build.ps1** - Universal wrapper that detects OS and delegates to platform-specific script
- **build-windows.ps1** - PowerShell script for Windows builds (x64, x86, ARM64)
- **build-linux.sh** - Bash script for Linux builds (x86_64, ARM64)

## Usage

### Quick Start
```powershell
# Windows
.\build.ps1 -Architecture x64

# Linux
bash build-linux.sh x86_64
```

### Full Options
```powershell
# Windows - all architectures
.\build-windows.ps1 -Architecture x64
.\build-windows.ps1 -Architecture x86
.\build-windows.ps1 -Architecture arm64

# Windows - with clean
.\build-windows.ps1 -Architecture x64 -Clean

# Linux - all architectures
bash build-linux.sh x86_64
bash build-linux.sh arm64

# Linux - with clean
bash build-linux.sh x86_64 --clean
```

## Output

All builds produce single-file executables in `dist/`:
- `dist/dashboard-x64.exe` (Windows x64)
- `dist/dashboard-x86.exe` (Windows x86)
- `dist/dashboard-arm64.exe` (Windows ARM64)
- `dist/dashboard-x86_64` (Linux x86_64)
- `dist/dashboard-arm64` (Linux ARM64)

## Requirements

### Windows
- Python 3.11+ with virtual environment (`.venv/`)
- MSVC toolchain
- Administrator access (for PyInstaller)

### Linux
- Python 3.11+ with virtual environment (`.venv/`)
- GCC build tools
- libssl-dev, libffi-dev

### Both
- All dependencies from `requirements.txt` installed
- Playwright browsers: `python -m playwright install chromium`

## See Also

- [BUILD_INSTRUCTIONS.md](../BUILD_INSTRUCTIONS.md) - Comprehensive build guide
- [.github/workflows/build.yml](../.github/workflows/build.yml) - CI/CD configuration
- [pyproject.toml](../pyproject.toml) - Python project metadata
