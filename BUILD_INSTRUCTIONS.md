# Build Instructions

This document describes how to build Ohio DPS CRM Dashboard for multiple platforms and architectures.

## Quick Start

### Build Locally (Windows)
```powershell
# Build for current architecture (x64)
.\scripts\build-windows.ps1

# Build for specific architecture
.\scripts\build-windows.ps1 -Architecture x64
.\scripts\build-windows.ps1 -Architecture x86
.\scripts\build-windows.ps1 -Architecture arm64

# Clean build
.\scripts\build-windows.ps1 -Architecture x64 -Clean
```

### Build Locally (Linux)
```bash
# Build for current architecture (x86_64)
bash scripts/build-linux.sh

# Build for specific architecture
bash scripts/build-linux.sh x86_64
bash scripts/build-linux.sh arm64

# Clean build
bash scripts/build-linux.sh x86_64 --clean
```

## Build Infrastructure

### Directory Structure
```
scripts/
├── build.ps1              # Universal wrapper script
├── build-windows.ps1      # Windows-specific build script
└── build-linux.sh         # Linux-specific build script

.github/
└── workflows/
    └── build.yml          # GitHub Actions CI/CD workflow

dist/
└── [build artifacts]      # Output location for built executables
```

### Build Output

#### Windows
- `dist/dashboard-x64.exe` - Windows x64 (64-bit Intel/AMD)
- `dist/dashboard-x86.exe` - Windows x86 (32-bit Intel/AMD)
- `dist/dashboard-arm64.exe` - Windows ARM64 (64-bit ARM)

#### Linux
- `dist/dashboard-x86_64` - Linux x86_64 (64-bit Intel/AMD)
- `dist/dashboard-arm64` - Linux ARM64 (64-bit ARM)

All outputs are self-contained single-file executables built with PyInstaller.

## GitHub Actions CI Workflow

The `.github/workflows/build.yml` workflow automates building for all supported platforms and architectures.

### Triggering Builds

#### Automatic Triggers
- **Push to main**: Automatically builds all platforms and architectures
- **Pull requests to main**: Runs builds to verify compatibility
- **Tag pushes (v*)**: Builds and creates a GitHub Release with artifacts

#### Manual Trigger
```bash
# Via GitHub CLI
gh workflow run build.yml

# Or use GitHub web UI:
# 1. Go to Actions tab
# 2. Select "Build" workflow
# 3. Click "Run workflow"
```

### Workflow Jobs

1. **build** (matrix): 5 parallel jobs
   - Windows x64 (runs-on: windows-latest)
   - Windows x86 (runs-on: windows-latest)
   - Windows ARM64 (runs-on: windows-latest)
   - Linux x86_64 (runs-on: ubuntu-latest)
   - Linux ARM64 (runs-on: ubuntu-latest, with QEMU emulation)

2. **test-builds**: Verifies all build artifacts
   - Downloads and checks integrity
   - Lists artifact details

3. **create-release**: Creates a GitHub Release (on tags only)
   - Publishes all artifacts to release page

4. **build-summary**: Final status report
   - Summarizes build results

## Prerequisites

### Local Build Prerequisites

#### Windows
- Python 3.11+
- MSVC or MinGW toolchain
- Virtual environment: `.venv/`
- Administrator privileges (for PyInstaller)

Setup:
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

#### Linux
- Python 3.11+
- GCC/build-tools
- Virtual environment: `.venv/`

Setup:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### GitHub Actions Prerequisites
- Repository with GitHub Actions enabled
- `.github/workflows/build.yml` committed to repository
- `scripts/` directory with build scripts committed

## Build Process Details

### Windows Build (`scripts/build-windows.ps1`)

1. **Validation**: Check Python environment and architecture
2. **Dependencies**: Upgrade pip, install setuptools, wheel, PyInstaller
3. **Project Dependencies**: Install from requirements.txt
4. **Playwright**: Install browser binaries
5. **PyInstaller**: Build single-file .exe with specified architecture

Key features:
- Supports x64, x86, and ARM64 architectures
- Uses `--onefile` for single executable distribution
- Includes Streamlit and required modules
- Optional clean build (remove old dist/, build/)

### Linux Build (`scripts/build-linux.sh`)

1. **Validation**: Check Python version, architecture support
2. **Dependencies**: Upgrade pip, install setuptools, wheel, PyInstaller
3. **Project Dependencies**: Install from requirements.txt
4. **Playwright**: Install browser binaries
5. **PyInstaller**: Build single-file executable with specified architecture

Key features:
- Supports x86_64 and ARM64 architectures
- Uses `--onefile` for single executable distribution
- Includes Streamlit and required modules
- Optional clean build (remove old dist/, build/)

## Reproducibility

Builds are reproducible when:
1. Python version is fixed (3.11)
2. Dependencies are pinned in requirements.txt
3. Build scripts use deterministic options
4. CI/CD uses the same Python version across runs

Non-reproducible factors (expected):
- Build timestamps embedded by PyInstaller
- Binary layout may vary per build environment
- Playwright browser versions depend on latest available

## Retrieving Artifacts

### From GitHub Actions

1. **Web UI**:
   - Go to Actions tab
   - Select workflow run
   - Download artifacts from "Artifacts" section

2. **GitHub CLI**:
   ```bash
   # List artifacts from latest run
   gh run list --workflow=build.yml --limit=1
   gh run download <run-id> --dir=./downloads
   ```

3. **API**:
   ```bash
   # Get artifacts
   curl -H "Authorization: token $GITHUB_TOKEN" \
     https://api.github.com/repos/{owner}/{repo}/actions/runs/{run_id}/artifacts
   ```

### From Release

```bash
# Download specific artifact
gh release download <tag> --pattern "dashboard-x64.exe"

# Or use wget/curl
wget https://github.com/{owner}/{repo}/releases/download/{tag}/dashboard-x64.exe
```

## Troubleshooting

### Build Failure: "Virtual environment not found"

**Windows**:
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**Linux**:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Build Failure: "PyInstaller build failed"

Check:
1. Virtual environment is activated
2. All dependencies installed: `pip install -r requirements.txt`
3. Python version is 3.11+
4. Playwright browsers installed: `python -m playwright install chromium`

### Build Failure: "Playwright browsers failed"

Solution:
```powershell
# Windows
.\.venv\Scripts\Activate.ps1
python -m playwright install chromium

# Linux
source .venv/bin/activate
python -m playwright install chromium
```

### Cross-compilation ARM64 on Linux

The workflow uses QEMU for ARM64 cross-compilation. This is slow but works for validation. For production ARM64 builds, consider:
- Using native ARM64 runners (GitHub hosted or self-hosted)
- Cross-compilation toolchain (arm-linux-gnueabihf)

## Configuration

### Adding New Platforms

Edit `.github/workflows/build.yml` to add new matrix entries:

```yaml
- platform: linux
  runner: ubuntu-latest
  arch: armv7
  script: scripts/build-linux.sh
  build_args: armv7
  artifact_name: dashboard-armv7
```

### Changing Python Version

1. Update `.github/workflows/build.yml`:
   ```yaml
   - uses: actions/setup-python@v4
     with:
       python-version: '3.12'
   ```

2. Ensure local environment matches:
   ```bash
   python3.12 -m venv .venv
   ```

### Configuring PyInstaller Options

Edit `scripts/build-windows.ps1` or `scripts/build-linux.sh`:

```powershell
# Windows example
$pyinstallerCmd = @(
    ...
    "--hidden-import=streamlit.components",
    "--collect-all=extra_module",
    ...
)
```

## Advanced Topics

### Self-Hosted Runners

For ARM64 native builds, set up self-hosted runners:

1. Add self-hosted runner to repository
2. Update workflow matrix:
   ```yaml
   - platform: linux
     runner: [self-hosted, linux, arm64]
     arch: arm64
   ```

### Release Automation

Automate releases by tagging commits:

```bash
git tag -a v1.0.0 -m "Release v1.0.0"
git push origin v1.0.0
```

This triggers `create-release` job automatically.

### Artifact Retention

Configure artifact retention in workflow (default 90 days):

```yaml
- uses: actions/upload-artifact@v4
  with:
    retention-days: 365  # Store for 1 year
```

## References

- [PyInstaller Documentation](https://pyinstaller.org/)
- [GitHub Actions Matrix Strategy](https://docs.github.com/en/actions/using-jobs/using-a-matrix-for-your-jobs)
- [GitHub Actions Artifacts](https://docs.github.com/en/actions/using-workflows/storing-workflow-data-as-artifacts)
- [Streamlit Deployment Guide](https://docs.streamlit.io/library/get-started)

---

For issues or questions, refer to BUILD_ORDER.md or project documentation.
