#!/bin/bash
#
# Linux build script for Ohio DPS CRM Dashboard
# Builds PyInstaller executables for Linux x86_64 and ARM64
# Produces standalone executable in dist/ directory
#

set -e  # Exit on error

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

# Defaults
ARCHITECTURE="${1:-x86_64}"
CLEAN="${2:-}"

# Validate architecture
case "$ARCHITECTURE" in
    x86_64|amd64)
        ARCHITECTURE="x86_64"
        ;;
    arm64|aarch64)
        ARCHITECTURE="aarch64"
        ;;
    *)
        echo "ERROR: Unsupported architecture: $ARCHITECTURE" >&2
        echo "Supported: x86_64, amd64, arm64, aarch64" >&2
        exit 1
        ;;
esac

echo "Ohio DPS CRM Dashboard - Linux Build Script"
echo "==========================================="
echo "Architecture: $ARCHITECTURE"
echo "Project Root: $PROJECT_ROOT"
echo ""

# Clean if requested
if [[ "$CLEAN" == "--clean" ]]; then
    echo "Cleaning build artifacts..."
    rm -rf "$PROJECT_ROOT/dist"
    rm -rf "$PROJECT_ROOT/build"
    rm -rf "$PROJECT_ROOT/.venv/.cache" 2>/dev/null || true
    echo "✓ Cleaned"
fi

# Ensure dist directory
mkdir -p "$PROJECT_ROOT/dist"

# Step 1: Check Python environment
echo "Step 1: Checking Python environment..."
PYTHON_EXE="$PROJECT_ROOT/.venv/bin/python"
if [[ ! -f "$PYTHON_EXE" ]]; then
    echo "ERROR: Virtual environment not found at $PYTHON_EXE"
    echo "Run: python3 -m venv .venv"
    exit 1
fi
PYTHON_VERSION=$("$PYTHON_EXE" --version)
echo "✓ Found: $PYTHON_VERSION"

# Verify Python 3.11+
PYTHON_MINOR=$("$PYTHON_EXE" -c "import sys; print(sys.version_info.minor)")
if (( PYTHON_MINOR < 11 )); then
    echo "ERROR: Python 3.11+ required, found 3.$PYTHON_MINOR"
    exit 1
fi

# Step 2: Install build dependencies
echo "Step 2: Installing build dependencies..."
"$PYTHON_EXE" -m pip install --upgrade pip setuptools wheel pyinstaller >/dev/null 2>&1
if [[ $? -ne 0 ]]; then
    echo "ERROR: Failed to install build dependencies"
    exit 1
fi
echo "✓ Dependencies installed"

# Step 3: Install project dependencies
echo "Step 3: Installing project dependencies..."
if [[ -f "$PROJECT_ROOT/requirements.txt" ]]; then
    "$PYTHON_EXE" -m pip install -r "$PROJECT_ROOT/requirements.txt" >/dev/null 2>&1
    if [[ $? -ne 0 ]]; then
        echo "ERROR: Failed to install project dependencies"
        exit 1
    fi
fi
echo "✓ Project dependencies installed"

# Step 4: Install Playwright browsers (only for native architecture builds)
echo "Step 4: Installing Playwright browsers..."
"$PYTHON_EXE" -m playwright install chromium 2>&1 | tail -n 3
if [[ $? -ne 0 ]]; then
    echo "WARNING: Failed to install Playwright browsers"
    # Don't exit here - playwright might not be available for cross-compilation
fi
echo "✓ Playwright browsers configured"

# Step 5: Build with PyInstaller
echo "Step 5: Building with PyInstaller (arch=$ARCHITECTURE)..."

OUTPUT_NAME="dashboard-$ARCHITECTURE"
TARGET_ARCH_FLAG=""

case "$ARCHITECTURE" in
    x86_64|amd64)
        TARGET_ARCH_FLAG="--target-arch=x86_64"
        ;;
    aarch64|arm64)
        TARGET_ARCH_FLAG="--target-arch=arm64"
        ;;
esac

# PyInstaller command
PYINSTALLER_CMD=(
    "-m" "PyInstaller"
    "--onefile"
    "--distpath=$PROJECT_ROOT/dist"
    "--buildpath=$PROJECT_ROOT/build"
    "--specpath=$PROJECT_ROOT"
    "--name=$OUTPUT_NAME"
    "--console"
    "--add-data=requirements.txt:."
    "--collect-all=streamlit"
    "--collect-all=playwright"
    "--collect-all=sqlalchemy"
    "$TARGET_ARCH_FLAG"
    "$PROJECT_ROOT/dashboard/app.py"
)

echo "PyInstaller command: python ${PYINSTALLER_CMD[@]}"
"$PYTHON_EXE" "${PYINSTALLER_CMD[@]}"

if [[ $? -ne 0 ]]; then
    echo "ERROR: PyInstaller build failed"
    exit 1
fi

# Verify output
OUTPUT_PATH="$PROJECT_ROOT/dist/$OUTPUT_NAME"
if [[ -f "$OUTPUT_PATH" ]]; then
    SIZE_MB=$(du -m "$OUTPUT_PATH" | cut -f1)
    chmod +x "$OUTPUT_PATH"
    echo "✓ Build succeeded!"
    echo "  Output: $OUTPUT_PATH ($SIZE_MB MB)"
    ls -lh "$OUTPUT_PATH"
    exit 0
else
    echo "ERROR: Build output not found at $OUTPUT_PATH"
    exit 1
fi
