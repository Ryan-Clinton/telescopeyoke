# Set up telescopeyoke on Windows 10 or 11.
#
#   .\install.ps1
#   .\install.ps1 -Demo     the same, then opens TelescopeYoke (demo); it is
#                           what try-demo.cmd runs when it is double-clicked
#
# If Windows says running scripts is disabled, run it this once as:
#   powershell -ExecutionPolicy Bypass -File .\install.ps1
#
# It installs the Python libraries for the Python found on PATH and creates
# config.toml. It needs no administrator rights and changes no system setting.
# The camera driver, the plate solver and ffmpeg are installed by hand; it
# lists them at the end.
param([switch]$Demo)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

# Windows keeps a "python" of its own that only opens the Microsoft Store: one that answers nothing is not Python.
function Find-Python {
    $ErrorActionPreference = "Continue"
    if (Get-Command python -ErrorAction SilentlyContinue) {
        python -c "import struct, sys; print('%d.%d.%d %d %d' % (sys.version_info[:3] + (struct.calcsize('P') * 8, sys.version_info >= (3, 11))))" 2>$null
    }
}
$found = Find-Python
# Windows' own installer (winget) can fetch it, for this user only. A person is asked; an agent or a script, with nobody to answer, is told instead.
if (-not $found -and (Get-Command winget -ErrorAction SilentlyContinue) -and -not [Console]::IsInputRedirected) {
    Write-Host "TelescopeYoke needs Python, which this computer does not have."
    if ((Read-Host "Install Python 3.13 now, for you only, from python.org by Windows' own installer? [y/n]") -match "^\s*y") {
        winget install --exact --id Python.Python.3.13 --source winget --scope user --override "/passive InstallAllUsers=0 PrependPath=1"
        # This window was opened before Python was there: take the new PATH.
        $env:Path = [Environment]::GetEnvironmentVariable("Path", "User") + ";" + [Environment]::GetEnvironmentVariable("Path", "Machine")
        $found = Find-Python
    }
}
if (-not $found) {
    Write-Host "Python was not found. Install 64-bit Python 3.11 or newer from python.org,"
    Write-Host "ticking 'Add python.exe to PATH', then open a new window and run this again."
    exit 1
}
$version, $bits, $newEnough = $found -split " "
if ($newEnough -ne "1") {
    Write-Host "Python $version found; 3.11 or newer is needed."
    exit 1
}
if ($bits -ne "64") {
    Write-Host "Python $version is $bits-bit. The camera's library needs 64-bit Python."
    exit 1
}
Write-Host "Python $version, 64-bit: OK"

# "python -m pip", not "pip": pip on PATH may belong to a different Python.
python -m pip install .
if ($LASTEXITCODE -ne 0) {
    Write-Host "The Python libraries did not install; see the messages above."
    exit 1
}
Write-Host "Python libraries: installed"

# Settings: an install that has them in this folder keeps them here, as
# before. A fresh one keeps them, and every file made from them, in a folder
# of their own, so moving to a newer release copies nothing (config.py).
$data = Join-Path $env:LOCALAPPDATA "TelescopeYoke\data"
if (Test-Path config.toml) {
    Write-Host "config.toml: in this folder, left alone"
} elseif (Test-Path (Join-Path $data "config.toml")) {
    Write-Host "config.toml: $data, left alone"
} else {
    New-Item -ItemType Directory -Force -Path $data | Out-Null
    Copy-Item config.example.toml (Join-Path $data "config.toml")
    # What the person said before the install (.\ty onboard) goes where it is read from now on.
    $said = Join-Path $data "cache\onboard.json"
    if ((Test-Path "cache\onboard.json") -and -not (Test-Path $said)) {
        New-Item -ItemType Directory -Force -Path (Join-Path $data "cache") | Out-Null
        Move-Item "cache\onboard.json" $said
    }
    Write-Host "config.toml: created in $data from the example. Put in your own location on the application's Welcome screen, or in this file."
    Write-Host "Your frames, pictures and records will be kept beside it, apart from the program."
}

# The application's window. pywebview shows it in Windows' own WebView2
# control; without it the application uses Edge's application mode instead,
# so a failure here is not fatal.
python -m pip install pywebview
if ($LASTEXITCODE -ne 0) {
    Write-Host "pywebview did not install; TelescopeYoke will open its window with Edge instead."
}

# The optional libraries Ubuntu's installer puts in from its packages:
# astroquery for TESS light curves (pyproject's "archive"), hidapi for the
# Starlight Xpress filter wheel ("wheel"). Each is needed only for that.
python -m pip install ".[archive,wheel]"
if ($LASTEXITCODE -ne 0) {
    Write-Host "astroquery or hidapi did not install: TESS light curves and the filter wheel need them (python -m pip install astroquery hidapi)."
}

# TelescopeYoke and its demo in the Start Menu.
.\ty.cmd app --install-launcher

# Where Altair's SDK files go; they are not part of this project.
New-Item -ItemType Directory -Force vendor\altair | Out-Null

if ($Demo) {
    Write-Host ""
    Write-Host "Opening TelescopeYoke (demo): a pretend mount, camera and sky."
    Write-Host "Nothing real is connected or moved. Close its window to finish."
    Write-Host "It is in the Start Menu from now on, as TelescopeYoke (demo)."
    .\ty.cmd app --demo
    exit $LASTEXITCODE
}

# What is here now, and how to get the rest (scripts\software.toml).
Write-Host ""
.\ty.cmd software

Write-Host @"

Done. Still to do by hand:

  [ ] Your location, telescope and camera: on the Welcome screen of TelescopeYoke,
      in the Start Menu (or  .\ty.cmd app ).
  [ ] Camera: download "Altair Camera SDK" from altairastro.help (you have
      to register there) and leave the zip in Downloads. Then plug the
      camera in and run:  .\ty.cmd camera_setup
  [ ] Plate solver: ASTAP's command-line program (astap_cli.exe) and the D20
      star database, both in C:\Program Files\astap.
  [ ] ffmpeg on PATH: for the webcam.
      Name the webcam under [webcam] in config.toml.

Then try, with nothing plugged in:
    .\ty.cmd tonight --demo
    .\ty.cmd mount --demo goto M27

and check what is ready with:
    .\ty.cmd doctor
"@
