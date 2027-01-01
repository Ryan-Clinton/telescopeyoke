# Set up telescopeyoke on Windows 10 or 11.
#
#   .\install.ps1
#   .\install.ps1 -Demo     the same, then opens TelescopeYoke (demo); it is
#                           what try-demo.cmd runs when it is double-clicked
#   .\install.ps1 -Weather  only the weather environment (cache\weather-venv): the
#                           rain watch's and the cloud mask's libraries. Again to mend it.
#
# If Windows says running scripts is disabled, run it this once as:
#   powershell -ExecutionPolicy Bypass -File .\install.ps1
#
# It installs the Python libraries for the Python found on PATH and creates
# config.toml. With no Python there it offers to install it (-Python: without
# asking), and the plate solver with its star database, about 400 MB (-Stars:
# without asking). It needs no administrator rights and changes no system
# setting. The camera driver and ffmpeg are installed by hand; it lists them
# at the end.
param([switch]$Demo, [switch]$Python, [switch]$Stars, [switch]$Weather)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

# Windows keeps a "python" of its own that only opens the Microsoft Store: one that answers nothing is not Python.
function Find-Python {
    $ErrorActionPreference = "Continue"
    if (Get-Command python -ErrorAction SilentlyContinue) {
        python -c "import struct, sys; print('%d.%d.%d %d %d' % (sys.version_info[:3] + (struct.calcsize('P') * 8, sys.version_info >= (3, 11))))" 2>$null
    }
}
function Find-NewPython {
    # A window opened before Python was installed does not know of it: take the PATH as it is now.
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "User") + ";" + [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + $env:Path
    Find-Python
}
$found = Find-Python
if (-not $found) { $found = Find-NewPython }
# Python's own installer can be fetched and run, for this user only. A person is asked; -Python is the yes given beforehand.
# Not winget: on a new Windows it failed with its list of packages missing (0x8a15000f, 31 December 2026).
if (-not $found -and -not $Python -and -not [Console]::IsInputRedirected) {
    Write-Host "TelescopeYoke needs Python, which this computer does not have."
    $Python = (Read-Host "Download Python 3.13 from python.org and install it now, for you only (about 30 MB)? [y/n]") -match "^\s*y"
}
if (-not $found -and $Python) {
    $setup = Join-Path $env:TEMP "python-3.13.17-amd64.exe"
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    $ProgressPreference = "SilentlyContinue"      # its progress bar makes the download many times slower
    Write-Host "Downloading Python..."
    Invoke-WebRequest -UseBasicParsing "https://www.python.org/ftp/python/3.13.17/python-3.13.17-amd64.exe" -OutFile $setup
    $signed = Get-AuthenticodeSignature $setup
    if ($signed.Status -ne "Valid" -or $signed.SignerCertificate.Subject -notmatch "O=Python Software Foundation") {
        Remove-Item $setup
        Write-Host "The download is not signed by the Python Software Foundation, so it was not run."
        exit 1
    }
    Write-Host "Installing Python..."
    Start-Process $setup -ArgumentList "/passive", "InstallAllUsers=0", "PrependPath=1" -Wait
    Remove-Item $setup
    $found = Find-NewPython
}
if (-not $found) {
    Write-Host "Python was not found. Install 64-bit Python 3.11 or newer from python.org,"
    Write-Host "ticking 'Add python.exe to PATH', then open a new window and run this again."
    Write-Host "Or run  .\install.ps1 -Python  which fetches and installs it for you."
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

# Microsoft's C++ runtime, which the weather libraries are built against and a clean Windows has not got (31 December 2026:
# all 47 packages went in, and the map library would not load). Windows asks before it goes in, as it is for every program here.
function Add-Runtime {
    if (Test-Path "$env:SystemRoot\System32\vcomp140.dll") { return $true }
    $setup = Join-Path $env:TEMP "vc_redist.x64.exe"
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    $ProgressPreference = "SilentlyContinue"
    Write-Host "Downloading Microsoft's Visual C++ runtime (25 MB)..."
    try {
        Invoke-WebRequest -UseBasicParsing "https://aka.ms/vs/17/release/vc_redist.x64.exe" -OutFile $setup
        $signed = Get-AuthenticodeSignature $setup
        if ($signed.Status -ne "Valid" -or $signed.SignerCertificate.Subject -notmatch "O=Microsoft Corporation") {
            Write-Host "The download is not signed by Microsoft, so it was not run."
            return $false
        }
        Write-Host "Installing it. Windows asks whether to allow it: say yes."
        Start-Process $setup -ArgumentList "/install", "/passive", "/norestart" -Wait
    } catch {
        Write-Host "Microsoft's Visual C++ runtime did not go in: $($_.Exception.Message)"
    } finally {
        Remove-Item $setup -ErrorAction SilentlyContinue
    }
    return Test-Path "$env:SystemRoot\System32\vcomp140.dll"
}

# The rain watch's and the cloud mask's libraries, in an environment of their own (requirements-weather.txt), as install.sh --weather makes it.
function Add-Weather {
    $inside = "cache\weather-venv\Scripts\python.exe"
    if (-not (Add-Runtime)) {
        Write-Host "The weather libraries need Microsoft's Visual C++ runtime (x64): https://aka.ms/vs/17/release/vc_redist.x64.exe"
        return $false
    }
    New-Item -ItemType Directory -Force cache | Out-Null
    # Out-Host: what a program prints inside a function would otherwise be part of its answer.
    python -m venv --system-site-packages cache\weather-venv | Out-Host
    if ($LASTEXITCODE -eq 0) { & $inside -m pip install --no-input -r requirements-weather.txt | Out-Host }
    if ($LASTEXITCODE -eq 0) { & $inside -c "import pysteps, satpy, eumdac, netCDF4, h5py, cv2" | Out-Host }
    return $LASTEXITCODE -eq 0
}
if ($Weather) {
    if (-not (Add-Weather)) {
        Write-Host "The weather libraries did not install; see the messages above. Until they do there is no rain warning."
        exit 1
    }
    Write-Host ""
    Write-Host "Done. Rain (UK, no account):  .\ty rain"
    Write-Host "Cloud mask, once, with a free EUMETSAT account:  .\ty services connect eumetsat"
    Write-Host "What answers now, and what is kept as answering:  .\ty services test"
    exit 0
}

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

# The plate solver, ASTAP, and its stars, from its author's own pages, into this user's own folder.
# One already here, or named in config.toml, is left as it is.
$lacking = @(python scripts\software.py --missing telescope stars) -match "^ASTAP"
if ($lacking -and -not $Stars -and -not [Console]::IsInputRedirected) {
    $Stars = (Read-Host "Fetch ASTAP and its stars now (about 400 MB)? It finds where the telescope points. [y/n]") -match "^\s*y"
}
if ($lacking -and $Stars) {
    $astap = Join-Path $env:LOCALAPPDATA "TelescopeYoke\astap"
    $from = "https://downloads.sourceforge.net/project/astap-program"
    New-Item -ItemType Directory -Force -Path $astap, cache | Out-Null
    $ProgressPreference = "SilentlyContinue"
    $got = $true
    foreach ($part in @("windows_installer/astap_command-line_version_win64.zip", ""), @("star_databases/d20_star_database.zip", "c1cb092cb47563ebf095988358746e0c905a16f6a9b860152bc1caf10b788252")) {
        $zip = Join-Path "cache" (Split-Path $part[0] -Leaf)
        Write-Host "Fetching $(Split-Path $part[0] -Leaf)..."
        curl.exe -sSfL --retry 3 -o $zip "$from/$($part[0])"
        # The stars never change, so they are checked against the ones TelescopeYoke has used; the program is whatever its author has out now.
        if ($LASTEXITCODE -ne 0 -or ($part[1] -and (Get-FileHash $zip -Algorithm SHA256).Hash -ne $part[1])) {
            Write-Host "It did not arrive whole, or is not the one TelescopeYoke has used: not installed. Run this again, or see docs\setup.md."
            $got = $false
        } else {
            python -I -m zipfile -e $zip $astap      # Expand-Archive takes minutes over so many files
            if ($LASTEXITCODE -ne 0) { $got = $false; Write-Host "It could not be unpacked into $astap." }
        }
        Remove-Item $zip -ErrorAction SilentlyContinue
        if (-not $got) { break }
    }
    if ($got) {
        python -c "import sys; sys.path.insert(0, 'scripts'); import config; d = sys.argv[1].replace(chr(92), '/'); config.save({('solver', 'program'): d + '/astap_cli.exe', ('solver', 'database'): d})" $astap
        if ($LASTEXITCODE -eq 0) { Write-Host "ASTAP and its stars: installed in $astap" }
    }
}

# The rain warning. A person is asked; without it nothing warns of rain, so it is also in the list at the end.
$rain = Test-Path cache\weather-venv\Scripts\python.exe
if (-not $rain -and -not [Console]::IsInputRedirected -and (Read-Host "Fetch the rain and cloud libraries now (about 300 MB)? They warn you of rain while the telescope is out; the rain radar covers the UK. [y/n]") -match "^\s*y") {
    $rain = Add-Weather
    if (-not $rain) { Write-Host "They did not install; see the messages above." }
}
$rainLine = if ($rain) { "" } else { "`n  [ ] Rain warnings (UK) and the cloud mask:  .\install.ps1 -Weather" }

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
  [ ] Plate solver, if it is still missing above:  .\install.ps1 -Stars$rainLine
  [ ] ffmpeg on PATH: for the webcam.
      Name the webcam under [webcam] in config.toml.

Then try, with nothing plugged in:
    .\ty.cmd tonight --demo
    .\ty.cmd mount --demo goto M27

and check what is ready with:
    .\ty.cmd doctor
"@
