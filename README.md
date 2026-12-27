# Human Mouse

Human Mouse moves your cursor from one side of the screen to the other while you record your screen. The path is curved and uneven, the speed changes, and it pauses briefly at random. It does not click, type, or press any other key.

The app runs without Python or a setup script. Builds are self-contained programs for Windows, macOS, and Linux.

## Download and start

| System | File | What you get |
| --- | --- | --- |
| Windows 10/11, 64-bit | `HumanMouse-1.0.1-windows-x64.exe` | One program file |
| macOS 14+, Apple Silicon | `HumanMouse-1.0.1-macos-arm64.dmg` | Disk image with `Human Mouse.app` |
| macOS 14+, Intel | `HumanMouse-1.0.1-macos-x64.dmg` | Disk image with `Human Mouse.app` |
| Linux, 64-bit, X11 | `HumanMouse-1.0.1-linux-x64.tar.gz` | Compressed program file |

Get these files from one of these places:

- The GitHub **Releases** page. Push a tag such as `v1.0.1` and the included workflow attaches all four files to the release. See **Build all apps with GitHub Actions**.
- The **Actions** tab. Run the **Build downloadable apps** workflow, then download the artifact for your system. Artifacts stay for 14 days.
- A local build. See **Build the apps**; build output goes to `dist/`.

### Windows

1. Download `HumanMouse-1.0.1-windows-x64.exe` and double-click it.
2. If Windows shows **Windows protected your PC**, click **More info** → **Run anyway**. The file is not signed with a paid code-signing certificate.
3. The Human Mouse window opens. Press **F8** to start.

There is no installer and no Python needed.

If Windows shows `Could not load PyInstaller's embedded PKG archive from the executable`, the file is damaged or blocked:

1. Delete the file and download it again. Compare the SHA-256 value with `Get-FileHash .\HumanMouse-1.0.1-windows-x64.exe` in PowerShell; they must match.
2. Copy the file to a local folder such as Desktop. Open its **Properties**, tick **Unblock**, and run it from there. Do not run it from inside a ZIP file or from a network drive.
3. If your antivirus blocks or deletes the file, allow it in the antivirus settings. The file is unsigned, so an antivirus may not trust it.

### macOS

1. Download the DMG for your Mac: `macos-arm64` for Apple Silicon (M1 or newer) or `macos-x64` for Intel.
2. Open the DMG. Drag **Human Mouse** to **Applications**, then open it from **Applications**.
3. On the first open, macOS may block the app because it is ad-hoc signed, not notarized by Apple. Open **System Settings → Privacy & Security**, scroll down, and click **Open Anyway**. On older macOS versions, right-click the app and choose **Open**.
4. Give access: open **System Settings → Privacy & Security → Accessibility**, turn on **Human Mouse**, then quit and open the app again. If Human Mouse is not in the list, click **+** and add it from Applications.

Without Accessibility access, macOS blocks cursor control and global keys. The app shows a warning banner when access is missing.

### Linux

1. Download `HumanMouse-1.0.1-linux-x64.tar.gz` and extract it:

   ```bash
   tar -xzf HumanMouse-1.0.1-linux-x64.tar.gz
   ```

2. Open the `HumanMouse` file. In a file manager, choose **Run** if it asks. In a terminal:

   ```bash
   cd HumanMouse-1.0.1-linux-x64
   ./HumanMouse
   ```

3. Use an X11 (Xorg) session. On Wayland, global keys and cursor control may be blocked; log out and choose an X11/Xorg session at the login screen. The app shows a warning when it detects Wayland.
4. The program includes Qt and most display libraries. If it does not start on a minimal system, install OpenGL support, for example on Ubuntu or Debian:

   ```bash
   sudo apt install libgl1 libegl1
   ```

   If Qt still reports that the `xcb` platform plugin cannot load, also install:

   ```bash
   sudo apt install libxcb-cursor0 libxkbcommon-x11-0
   ```

   The build targets 64-bit Linux with glibc 2.34 or newer (Ubuntu 22.04 or newer, Debian 12 or newer).

## Use it

1. Press **F8** or click **Start moving**. The cursor starts moving.
2. Press **F8** again or click **Stop moving** to stop it.
3. Keep the app window open while you record. You can minimize it.

The toggle key works in any app. You can choose F6–F12, Pause, or Scroll Lock in the window. The **Speed** slider changes the travel speed and the length of the pauses. A warning banner appears if the toggle key or the mouse cannot start, or if macOS still needs Accessibility access. If the global key fails, the Start/Stop button still works.

## Build the apps

PyInstaller builds an app for the operating system it runs on. You cannot build the Windows `.exe` or the macOS `.app` on Linux. Run the steps on each system, or use the included GitHub Actions workflow to build all four files at once.

You need Python 3.10 or newer (3.12 is used for the builds) and internet access for the first package install. Each build script creates its own `.venv-build` folder and installs the packages from `requirements-build.txt`. The scripts only install packages when `.venv-build` does not exist yet; delete that folder to force a clean install.

### Windows

From the project folder in PowerShell:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File packaging\build_windows.ps1
```

The script creates `.venv-build`, installs the build packages, and runs PyInstaller. Output: `dist\HumanMouse-1.0.1-windows-x64.exe`.

Manual steps:

```powershell
py -3.12 -m venv .venv-build
.venv-build\Scripts\python.exe -m pip install --upgrade pip
.venv-build\Scripts\python.exe -m pip install -r requirements-build.txt
.venv-build\Scripts\python.exe -m PyInstaller --noconfirm --clean packaging\human_mouse.spec
```

Output: `dist\HumanMouse.exe`. The file is one self-contained program. The spec adds the app icon and Windows version details.

### macOS

From the project folder in Terminal:

```bash
bash packaging/build_macos.sh
```

The script creates `.venv-build`, builds `dist/Human Mouse.app`, signs it ad-hoc, and makes a DMG with an Applications shortcut. Output: `dist/HumanMouse-1.0.1-macos-arm64.dmg` on Apple Silicon, or `dist/HumanMouse-1.0.1-macos-x64.dmg` on Intel. The DMG matches the Mac that builds it. Xcode Command Line Tools are needed for `codesign` and `hdiutil` (`xcode-select --install`).

Manual steps:

```bash
python3 -m venv .venv-build
.venv-build/bin/python -m pip install --upgrade pip
.venv-build/bin/python -m pip install -r requirements-build.txt
.venv-build/bin/python -m PyInstaller --noconfirm --clean packaging/human_mouse.spec
codesign --force --deep --sign - "dist/Human Mouse.app"
ARCH="$(uname -m)"; if [ "$ARCH" = "x86_64" ]; then ARCH=x64; fi
hdiutil create -volname "Human Mouse" -srcfolder "dist/Human Mouse.app" -ov -format UDZO "dist/HumanMouse-1.0.1-macos-${ARCH}.dmg"
```

The app needs macOS 14 or newer. The ad-hoc signature avoids an "app is damaged" error, but does not remove the first-open warning. To share the app without the **Open Anyway** step, sign it with an Apple Developer ID and notarize it. The included workflow does not do this.

### Linux

From the project folder in Terminal:

```bash
bash packaging/build_linux.sh
```

The script creates `.venv-build`, builds `dist/HumanMouse`, and packs it into `dist/HumanMouse-1.0.1-linux-x64.tar.gz` (or `-linux-arm64` on ARM). The tar file keeps the execute permission. On Ubuntu or Debian, install `python3-venv` first if needed (`sudo apt install python3-venv`).

Manual steps:

```bash
python3 -m venv .venv-build
.venv-build/bin/python -m pip install --upgrade pip
.venv-build/bin/python -m pip install -r requirements-build.txt
.venv-build/bin/python -m PyInstaller --noconfirm --clean packaging/human_mouse.spec
```

Output: `dist/HumanMouse`.

If PyInstaller reports `Python shared library ('libpython3.12.so.1.0') was not found`, install the shared library for your Python (for example `sudo apt install python3-dev` or `libpython3.12`) or use a Python build that includes it. Build on the oldest Linux version you want to support: the C library (glibc) is not included in the program. To bundle more X11 libraries, install them first. The `Install Linux X11 libraries` step in `.github/workflows/build.yml` lists the packages used for the release build.

### Build all apps with GitHub Actions

The workflow is in `.github/workflows/build.yml`. It builds four files on native runners:

- `HumanMouse-windows-x64` on Windows
- `HumanMouse-linux-x64` on Ubuntu 22.04
- `HumanMouse-macos-arm64` on Apple Silicon macOS
- `HumanMouse-macos-x64` on Intel macOS

To build without those computers:

1. Push the project to GitHub.
2. Open the repository's **Actions** tab, select **Build downloadable apps**, and click **Run workflow**.
3. When the run finishes, download each artifact from the run page.

To publish a release for other people:

```bash
git tag v1.0.1
git push origin v1.0.1
```

The workflow builds all four files, creates the `v1.0.1` GitHub Release if needed, and attaches the files to it. No signing secrets are required. The Windows program is unsigned and the macOS apps are ad-hoc signed, so the first-open notes above apply.

## Run from source

You can still run the Python source without building:

- **Windows:** double-click `run.bat`.
- **macOS and Linux:** run `./run.sh`.

The first run creates `.venv`, installs the packages from `requirements.txt`, and opens the window. You need Python 3.10 or newer. On Linux, use an X11 session. On macOS, Accessibility access belongs to Terminal or Python when you run from source, not to Human Mouse.

Manual start:

```bash
python -m venv .venv
# Windows: .venv\Scripts\python.exe -m pip install -r requirements.txt
# macOS/Linux: .venv/bin/python -m pip install -r requirements.txt
# Windows: .venv\Scripts\python.exe main.py
# macOS/Linux: .venv/bin/python main.py
```

## What the motion does

- Each trip goes to a random point near the left or right edge, at a random height, then alternates sides. The height changes enough between trips to avoid a straight-line loop.
- The path is a curved Bezier line with a small sideways drift, not a straight line.
- Speed follows a smooth start–fast middle–slow finish curve, with timing changes and slight variation between trips.
- Each trip takes a different time. A trip normally takes about 1.5–2.5 seconds on a 1920-wide screen at 1.0× speed.
- After each trip the cursor rests for 0.35–1.15 seconds (scaled by speed). About 40% of trips also have a short hesitation in the middle.
- Targets stay 2 pixels inside the screen, so the cursor does not touch the exact edge.

This keeps the cursor active. It does not fix recording apps that stop for other reasons, such as missing audio, a blocked screen-capture permission, or a time limit.

## Files

| File | Purpose |
| --- | --- |
| `main.py` | Launcher |
| `human_mouse/app.py` | Qt window and Start/Stop logic |
| `human_mouse/motion.py` | Path generation and timing |
| `human_mouse/mover.py` | Background cursor worker |
| `human_mouse/backends.py` | Screen size, cursor control, and global keys per OS |
| `human_mouse/assets/` | Window icon, app icons, and dropdown arrow |
| `packaging/human_mouse.spec` | PyInstaller build definition |
| `packaging/build_windows.ps1` | Windows build script |
| `packaging/build_macos.sh` | macOS build and DMG script |
| `packaging/build_linux.sh` | Linux build and tar.gz script |
| `packaging/version_info.txt` | Windows version details |
| `packaging/make_icons.py` | Rebuilds icon files from `icon.svg` (needs Pillow) |
| `requirements.txt`, `requirements-build.txt` | Packages for running and for building |
| `.github/workflows/build.yml` | Builds all four apps and publishes tagged releases |
| `run.bat`, `run.sh` | Run from source with one step |

## Testing note

The app was tested on Linux with Python 3.12 and PySide6 6.12.1: motion checks, window flow with a fake cursor and hotkey, and real X11 cursor and F8 checks on a virtual display. The packaged Linux program from `packaging/build_linux.sh` was also run on a virtual 1280×720 X11 display: the window opened, F8 started the cursor, the cursor crossed to the right side inside the screen bounds, F8 stopped it, and it stayed still until the next F8 press.

The Windows and macOS builds use the pynput input path and could not be run in the Linux test environment. The GitHub Actions workflow built all four files, but the Windows and macOS programs were not run here. The Windows build uses Python 3.12 and PyInstaller 6.22.3.
