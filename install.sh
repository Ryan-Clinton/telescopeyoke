#!/usr/bin/env bash
# Set up telescopeyoke on Ubuntu or Debian.
#
#   ./install.sh            what the planner, the application and a telescope need
#   ./install.sh --planner  only what the night planner and demo need
#   ./install.sh --demo     the same as --planner, then opens TelescopeYoke (demo)
#   ./install.sh --weather  only the weather environment (cache/weather-venv): the rain
#                           watch and the cloud mask need it (docs/setup.md, "Rain and cloud")
#   ./install.sh --check    install nothing; report what is present and connected
#   ./install.sh --plan ... install nothing; say what it would add with the options after it
#
# Added to the first, as many as are wanted (what each is: ./ty software):
#   --stars     ASTAP's star database, about 400 MB
#   --camera    INDI's driver for the camera in config.toml
#   --guiding   PHD2          --pictures  Siril, from Flathub          --ekos  KStars, from Flathub
#   --all       the five above
#   --no-window on a computer with no screen: leaves out the application's window
#
# What is needed is one list, scripts/software.toml. Only what is missing is
# installed. A KStars, PHD2, Siril or ASTAP already here is never moved to
# another version, nor an INDI that KStars or a driver built here depends on: a
# group that would do that is left out, and said. Run again after a
# break, it goes on from where it was. Run it as yourself: it asks for
# administrator rights (sudo) only for the steps that need them. It never opens
# or moves the telescope.
set -euo pipefail
cd "$(dirname "$0")"

if [ "$(id -u)" = 0 ] && [ -n "${SUDO_USER:-}" ]; then
    echo "Run this as yourself, without sudo: your settings and pictures would belong to root. It asks for sudo where it needs it." >&2
    exit 1
fi
step="starting"
trap 'echo "The installer stopped while $step. What was done stays; run it again and it goes on from there." >&2' ERR

if [ "${1:-}" = "--check" ]; then
    exec ./ty doctor
fi

# Python 3.11 or newer (tomllib): Ubuntu 22.04's 3.10 and Debian 11's 3.9
# would install everything and then fail on the first command.
if ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
    echo "TelescopeYoke needs Python 3.11 or newer; this python3 is $(python3 -V 2>&1 || echo missing)." >&2
    echo "Ubuntu 24.04 or Debian 12 (or newer) have it." >&2
    exit 1
fi

# The rain watch's and the cloud mask's libraries, in an environment of their
# own beside the distribution's (requirements-weather.txt). Run again, it
# mends or updates what is there.
if [ "${1:-}" = "--weather" ]; then
    venv=cache/weather-venv
    mkdir -p cache
    if ! python3 -m venv --system-site-packages "$venv"; then
        echo "Python's venv module is missing: sudo apt-get install python3-venv, then this again." >&2
        exit 1
    fi
    "$venv/bin/pip" install --no-input -r requirements-weather.txt
    echo
    echo "Done. Rain (UK, no account):  ./ty rain"
    echo "Cloud mask, once, with a free EUMETSAT account:  ./ty services connect eumetsat"
    echo "then:  ./ty clouds --approach"
    echo "What answers now, and what is kept as answering:  ./ty services test"
    exit 0
fi

planner_only=false
open_demo=false
plan=false
window=(window)
extras=()
for option in "$@"; do
    case "$option" in
        --planner) planner_only=true ;;
        --demo) planner_only=true; open_demo=true ;;
        --plan) plan=true ;;
        --no-window) window=() ;;
        --stars|--camera|--guiding|--pictures|--ekos) extras+=("${option#--}") ;;
        --weather) echo "Ask for --weather by itself. It adds Python libraries (requirements-weather.txt) in a folder of their own, cache/weather-venv, and nothing to the system." >&2; exit 2 ;;
        --all) extras=(stars camera guiding pictures ekos) ;;
        *) echo "Not an option of this installer: $option (they are at the top of install.sh)" >&2; exit 2 ;;
    esac
done
if $plan; then
    exec python3 scripts/software.py --plan ${extras[@]+"${extras[@]}"}
fi
groups=(core ${window[@]+"${window[@]}"})
$planner_only || groups+=(telescope)
wants() { [[ " ${extras[*]-} " == *" $1 "* ]]; }

# add GROUP...: the packages these need that are not here. Rehearsed first:
# nothing an observatory here already runs on may change. Fails, with the
# reason in $why, where that cannot be done; $why alone names what no package
# brings. Each step has its own check: set -e is off inside a function whose
# result is tested.
add() {
    local packages rehearsal changed
    why=""
    if ! packages="$(python3 scripts/software.py --packages "$@" 2>cache/install-by-hand.txt)"; then
        why="$*: what to install could not be worked out: $(tail -1 cache/install-by-hand.txt)"
        return 1
    fi
    if [ -s cache/install-by-hand.txt ]; then why="$(cat cache/install-by-hand.txt)"; fi
    [ -n "$packages" ] || { [ -z "$why" ]; return; }
    # shellcheck disable=SC2086  # a list of package names, one word each
    if ! rehearsal="$(LC_ALL=C apt-get -s install $packages 2>&1)"; then
        why="$*: nothing installed, as the packages do not go together on this system: $(grep -E 'Depends|E:' <<<"$rehearsal" | head -2 | tr -s ' \n' ' ')"
        return 1
    fi
    if ! changed="$(python3 scripts/software.py --disturbed <<<"$rehearsal")"; then
        why="$*: nothing installed, as what it would change here could not be checked"
        return 1
    fi
    if [ -n "$changed" ]; then
        why="$*: nothing installed, as it would change or remove what is already here: $changed"
        return 1
    fi
    echo "Installing: ${packages//$'\n'/ }"
    # shellcheck disable=SC2086
    if ! sudo apt-get install -y $packages; then
        why="$*: installing the packages failed (see above). Run this again"
        return 1
    fi
}

mkdir -p cache
skipped=()
failed=false        # an extra was tried and did not go in: the last line and the exit code say so
extra=()
for group in ${extras[@]+"${extras[@]}"}; do
    case "$group" in stars|pictures|ekos) continue ;; esac       # not packages: below
    why="$(python3 scripts/software.py --refused "$group")"
    if [ -n "$why" ]; then skipped+=("$why"); else extra+=("$group"); fi
done

missing="$(python3 scripts/software.py --missing "${groups[@]}" ${extra[@]+"${extra[@]}"})"
if [ -n "$missing" ]; then
    echo "Missing here: ${missing//$'\n'/, }"
    step="reading the list of packages (is there a network?)"
    sudo apt-get update
    # The makers' own repositories first, so that INDI comes from one place only.
    ppas=""
    [ ${#extra[@]} = 0 ] || ppas="$(python3 scripts/software.py --ppas "${extra[@]}")"
    if [ -n "$ppas" ]; then
        step="adding ${ppas//$'\n'/ and }"
        command -v add-apt-repository >/dev/null || sudo apt-get install -y software-properties-common
        for ppa in $ppas; do sudo add-apt-repository -y "$ppa"; done
    fi
    step="installing the packages"
    if ! add "${groups[@]}"; then
        echo "Stopped. $why" >&2
        exit 1
    fi
    [ -z "$why" ] || skipped+=("$why")
    for group in ${extra[@]+"${extra[@]}"}; do
        add "$group" || failed=true
        [ -z "$why" ] || skipped+=("$why")
    done
fi

# Settings: an install that has them in this folder keeps them here, as
# before. A fresh one keeps them, and every file made from them, in a folder
# of their own, so moving to a newer release copies nothing (config.py).
data="${XDG_DATA_HOME:-$HOME/.local/share}/telescopeyoke/data"
if [ -f config.toml ]; then
    echo "Settings: config.toml in this folder, left alone"
elif [ -f "$data/config.toml" ]; then
    echo "Settings: $data/config.toml, left alone"
else
    mkdir -p "$data"
    cp config.example.toml "$data/config.toml"
    # What the person said before the install (./ty onboard) goes where it is read from now on.
    if [ -f cache/onboard.json ] && [ ! -e "$data/cache/onboard.json" ]; then
        mkdir -p "$data/cache"
        mv cache/onboard.json "$data/cache/onboard.json"
    fi
    # So do the jobs already started, this installer among them, with a link where they were for those still running
    # (31 December 2026: an agent's install vanished from ./ty jobs half way through). A move within one disk only.
    if [ -d cache/jobs ] && [ ! -L cache/jobs ] && [ ! -e "$data/cache/jobs" ] && [ "$(stat -c %d cache/jobs)" = "$(stat -c %d "$data")" ]; then
        mkdir -p "$data/cache"
        mv cache/jobs "$data/cache/jobs" && ln -s "$data/cache/jobs" cache/jobs
    fi
    echo "Created $data/config.toml from the example. Edit it and put in your own location."
    echo "Your frames, pictures and records will be kept beside it, apart from the program."
fi

# TelescopeYoke and its demo in the applications menu.
step="making the applications menu's entries"
./ty app --install-launcher

if $planner_only; then
    echo
    echo "Done. Start TelescopeYoke (demo) from the applications menu, or try:  ./ty tonight --demo"
    echo "Then, with your location set:  ./ty tonight"
    echo "Check the setup at any time with:  ./ty doctor"
    if $open_demo; then
        echo
        echo "Opening TelescopeYoke (demo): a pretend mount, camera and sky. Nothing real is connected or moved."
        exec ./ty app --demo
    fi
    exit 0
fi

step="adding the device rules"
if [ -d /etc/udev/rules.d ] && command -v udevadm >/dev/null; then
    # The filter wheel's /dev/hidraw is root's alone unless a rule opens it.
    echo 'SUBSYSTEM=="hidraw", ATTRS{idVendor}=="1278", ATTRS{idProduct}=="0920", MODE="0666"' |
        sudo tee /etc/udev/rules.d/99-sxwheel.rules >/dev/null
    # ModemManager probes every new serial port as a possible modem, and holds
    # the handset's lead (FTDI 0403:6015) while it does (15 November 2026: it
    # had ttyUSB0 each time the lead came back): told to leave it alone.
    echo 'ATTRS{idVendor}=="0403", ATTRS{idProduct}=="6015", ENV{ID_MM_DEVICE_IGNORE}="1"' |
        sudo tee /etc/udev/rules.d/99-ty-handset.rules >/dev/null
    # The guide camera (Altair GPCAM) is root's too, where INDI's Altair driver has not brought its own rule
    # (31 December 2026: "refused starting the stream" on a new Ubuntu). This one camera, for the group a desktop user is in.
    echo 'SUBSYSTEM=="usb", ATTR{idVendor}=="16d0", ATTR{idProduct}=="0b2a", MODE="0660", GROUP="plugdev"' |
        sudo tee /etc/udev/rules.d/90-ty-guidecam.rules >/dev/null
    sudo udevadm control --reload-rules
    sudo udevadm trigger --subsystem-match=usb --attr-match=idVendor=16d0 --attr-match=idProduct=0b2a || true
else
    echo "No device rules added: this system has no udev (Ubuntu inside Windows, or a container)."
fi

# Serial access to the mount's handset.
step="giving access to the serial ports"
if ! id -nG "$USER" | grep -qw dialout; then
    sudo usermod -aG dialout "$USER"
    echo "Added $USER to the dialout group. Log out and back in for it to take effect."
fi

# The star database: ASTAP's own package, checked against the sum in software.toml.
if wants stars && [ -n "$(python3 scripts/software.py --missing stars)" ]; then
    step="fetching the star database"
    read -r url sum < <(python3 -c 'import sys; sys.path.insert(0, "scripts"); import software
print(*next((i["url"], i["sha256"]) for i in software.items() if i["group"] == "stars"))')
    command -v curl >/dev/null || sudo apt-get install -y --no-upgrade --no-remove curl
    mkdir -p cache
    file=cache/d20_star_database.deb
    # A part fetched before is gone on with; the whole of it is not fetched twice.
    whole() { [ -e "$file" ] && echo "$sum  $file" | sha256sum -c --status; }
    whole || { echo "The star database is about 390 MB, from a site that can be slow: 5 to 20 minutes."; curl -fL --retry 3 -C - -o "$file" "$url"; }
    if ! whole; then
        rm -f "$file"
        echo "The star database did not arrive whole, or is not the one TelescopeYoke has used: not installed. Run this again, or see docs/setup.md, step 2." >&2
        exit 1
    fi
    step="installing the star database"
    sudo dpkg -i "$file"
    rm -f "$file"
fi

# Siril and KStars as their own makers build them, for this user alone; one already here is left as it is.
for group in pictures ekos; do
    wants $group && [ -n "$(python3 scripts/software.py --missing $group)" ] || continue
    case $group in pictures) app=org.siril.Siril ;; ekos) app=org.kde.kstars ;; esac
    step="installing $app from Flathub"
    command -v flatpak >/dev/null || sudo apt-get install -y --no-upgrade --no-remove flatpak
    flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
    flatpak install --user -y --noninteractive flathub $app
done

step="checking what is here now"
echo
python3 scripts/software.py
for why in ${skipped[@]+"${skipped[@]}"}; do echo; echo "Not done: $why"; done
echo
./ty doctor --offline --skip-handset || true

cat <<'NEXT'

Done. Next, open TelescopeYoke: it is in the applications menu, or

    ./ty app

Its Welcome screen shows what was found on this computer and what is left: your
location, telescope and camera, anything still missing, the weather, and
working it from a Claude or ChatGPT chat. No file needs editing.
(With a coding agent, ask it to help you set up TelescopeYoke instead.)

Before leaving a telescope outside, the rain watch and cloud mask:
    ./install.sh --weather (docs/setup.md, "Rain and cloud")

Then try, with nothing plugged in:
    ./ty tonight --demo
    ./ty mount --demo goto M27

and check what is ready with:
    ./ty doctor
NEXT
if $failed; then
    echo
    echo "Not everything asked for went in: see \"Not done\" above. Run it again once that is put right." >&2
    trap - ERR
    exit 1
fi
