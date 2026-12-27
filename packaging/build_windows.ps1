# Build HumanMouse.exe on Windows. Run from any folder:
#   powershell -NoProfile -ExecutionPolicy Bypass -File packaging\build_windows.ps1
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$Venv = Join-Path $Root ".venv-build"
$VenvPython = Join-Path $Venv "Scripts\python.exe"

function Invoke-Checked {
    param(
        [Parameter(Mandatory = $true)][string]$Exe,
        [Parameter(Mandatory = $true)][string[]]$Arguments
    )
    & $Exe @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Command failed with exit code $($LASTEXITCODE): $Exe $($Arguments -join ' ')"
    }
}

if (-not (Test-Path $VenvPython)) {
    # Use Python 3.12, the version used for the downloadable builds. The py
    # launcher picks the newest Python by default, which may be too new for
    # PyInstaller. In GitHub Actions, setup-python puts Python 3.12 on PATH
    # as "python".
    $PythonExe = "python"
    $PythonArgs = @()
    if (Get-Command py -ErrorAction SilentlyContinue) {
        & py -3.12 -c "import sys" 2>$null
        if ($LASTEXITCODE -eq 0) {
            $PythonExe = "py"
            $PythonArgs = @("-3.12")
        }
    }
    Invoke-Checked $PythonExe ($PythonArgs + @("-m", "venv", $Venv))
    Invoke-Checked $VenvPython @("-m", "pip", "install", "--upgrade", "pip")
    Invoke-Checked $VenvPython @("-m", "pip", "install", "-r", "requirements-build.txt")
}

Invoke-Checked $VenvPython @("-m", "PyInstaller", "--noconfirm", "--clean", "packaging\human_mouse.spec")

$Version = (& $VenvPython -c "from human_mouse import __version__; print(__version__)").Trim()
if ($LASTEXITCODE -ne 0) {
    throw "Could not read the app version."
}

$Out = Join-Path $Root "dist\HumanMouse-$Version-windows-x64.exe"
Copy-Item (Join-Path $Root "dist\HumanMouse.exe") $Out -Force
Write-Host "Built dist\HumanMouse-$Version-windows-x64.exe"
