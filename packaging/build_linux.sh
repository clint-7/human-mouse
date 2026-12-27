#!/usr/bin/env bash
# Build the Linux app and a .tar.gz file that keeps the execute bit.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PYTHON="${PYTHON:-python3}"
VENV="${HM_BUILD_VENV:-$ROOT/.venv-build}"
SPEC="packaging/human_mouse.spec"

if [ ! -x "$VENV/bin/python" ]; then
    "$PYTHON" -m venv "$VENV"
    "$VENV/bin/python" -m pip install --upgrade pip
    "$VENV/bin/python" -m pip install -r requirements-build.txt
fi

"$VENV/bin/python" -m PyInstaller --noconfirm --clean "$SPEC"

VERSION="$("$VENV/bin/python" -c 'from human_mouse import __version__; print(__version__)')"
case "$(uname -m)" in
    x86_64 | amd64) ARCH="x64" ;;
    aarch64 | arm64) ARCH="arm64" ;;
    *) ARCH="$(uname -m)" ;;
esac

NAME="HumanMouse-${VERSION}-linux-${ARCH}"
STAGE="dist/${NAME}"
rm -rf "$STAGE"
mkdir -p "$STAGE"
cp "dist/HumanMouse" "$STAGE/HumanMouse"
chmod +x "$STAGE/HumanMouse"
tar -C dist -czf "dist/${NAME}.tar.gz" "$NAME"
rm -rf "$STAGE"

printf 'Built dist/%s.tar.gz\n' "$NAME"
