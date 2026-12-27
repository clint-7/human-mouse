#!/usr/bin/env bash
# Build the macOS .app bundle on macOS and wrap it in a .dmg file.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [ "$(uname -s)" != "Darwin" ]; then
    echo "Build the macOS app on macOS. PyInstaller cannot cross-compile." >&2
    exit 1
fi

PYTHON="${PYTHON:-python3}"
VENV="${HM_BUILD_VENV:-$ROOT/.venv-build}"
SPEC="packaging/human_mouse.spec"

if [ ! -x "$VENV/bin/python" ]; then
    "$PYTHON" -m venv "$VENV"
    "$VENV/bin/python" -m pip install --upgrade pip
    "$VENV/bin/python" -m pip install -r requirements-build.txt
fi

"$VENV/bin/python" -m PyInstaller --noconfirm --clean "$SPEC"

APP="$ROOT/dist/Human Mouse.app"
if [ ! -d "$APP" ]; then
    echo "Expected the build to create: $APP" >&2
    exit 1
fi

# Ad-hoc signature. The app runs locally, but it is not notarized by Apple.
codesign --force --deep --sign - "$APP"

VERSION="$("$VENV/bin/python" -c 'from human_mouse import __version__; print(__version__)')"
case "$(uname -m)" in
    arm64) ARCH="arm64" ;;
    x86_64) ARCH="x64" ;;
    *) ARCH="$(uname -m)" ;;
esac

NAME="HumanMouse-${VERSION}-macos-${ARCH}"
STAGE="$(mktemp -d "${TMPDIR:-/tmp}/human-mouse-dmg.XXXXXX")"
trap 'rm -rf "$STAGE"' EXIT
cp -R "$APP" "$STAGE/"
ln -s /Applications "$STAGE/Applications"

rm -f "dist/${NAME}.dmg"
hdiutil create -quiet -volname "Human Mouse" -srcfolder "$STAGE" -ov -format UDZO "dist/${NAME}.dmg"

printf 'Built dist/%s.dmg\n' "$NAME"
