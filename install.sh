#!/bin/bash
# NeedleLight - installer
#
# Copyright (C) 2026 Andrew Cox (SoftCox Developments)
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Run from the project folder as your normal user (not root):   bash install.sh
# Safe to run again after an update: your settings, list, slideshow loops and Roon pairing
# are kept. Upgrading from version 2 (Roon PeppyMeter Frame) carries over your hidden
# meters and visualisers and your meter slideshow, and replaces 'meter' and 'vis' with 'ndl'.

set -euo pipefail

RPF_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RPF_USER="$(id -un)"
PIPE=/tmp/rpf_peppy_pipe
PEPPYMETER_REPO=https://github.com/project-owner/PeppyMeter.git
SKINS_REPO=https://github.com/balbuze/Meter-peppymeter.git
PEPPYSPECTRUM_REPO=https://github.com/project-owner/PeppySpectrum
# Meter + spectrum skin packs (zips from the community template collection), space-separated
HYBRID_PACKS="https://raw.githubusercontent.com/foonerd/glass_templates/main/templates_peppy_spectrum/1920/1080/1920x1080_20g5.zip"
DSEG_ZIP=https://github.com/keshikan/DSEG/releases/download/v0.46/fonts-DSEG_v046.zip
NDL=/usr/local/bin/ndl

step() { echo; echo "==> $*"; }
warn() { echo "    ! $*"; }
die()  { echo; echo "ERROR: $*" >&2; exit 1; }
ask()  { # ask "question" default(Y/N) -> 0 for yes
    local reply def="$2"
    if [ ! -t 0 ]; then [ "$def" = Y ]; return; fi
    read -r -p "    $1 [$( [ "$def" = Y ] && echo Y/n || echo y/N )] " reply
    reply=${reply:-$def}
    [[ "$reply" =~ ^[Yy] ]]
}
ours() { [ -f "$1" ] && grep -q "$2" "$1"; }   # a file we installed, recognised by a phrase in it

[ "$(id -u)" -ne 0 ] || die "Run 'bash install.sh' as your normal user, not with sudo. It asks for sudo when needed."
cd "$RPF_DIR"
echo "NeedleLight $(cat VERSION) - installing in $RPF_DIR for user $RPF_USER"
# The command name: stop rather than overwrite someone else's 'ndl'.
if [ -e "$NDL" ] && ! ours "$NDL" NeedleLight; then
    die "$NDL already exists and isn't NeedleLight's. Rename or remove it, then run this again."
fi
sudo -v || die "This installer needs sudo."

step "1/11 Checking for other PeppyMeter services"
if systemctl list-unit-files peppymeter.service 2>/dev/null | grep -q '^peppymeter.service'; then
    warn "A peppymeter.service already exists. Two copies would fight over the screen and audio."
    if ask "Stop and disable peppymeter.service?" Y; then
        sudo systemctl disable --now peppymeter.service || true
    else
        warn "Left running - stop it yourself before using this one."
    fi
else
    echo "    None found."
fi

step "2/11 Installing system packages"
# pygame comes from Debian rather than the Python package site: the Python package site's
# pygame bundles its own SDL without the direct-to-screen (KMS/DRM) support a headless Pi needs.
# The EGL/GLES/Mesa libraries let SDL hand frames to the Pi's GPU.
sudo apt-get update
sudo apt-get install -y git python3-venv python3-dev build-essential libasound2-dev \
    alsa-utils fonts-dejavu-core python3-pygame bash-completion \
    libegl1 libgles2 libgbm1 libegl-mesa0 libgl1-mesa-dri
for g in audio video render; do
    if getent group "$g" >/dev/null && ! id -nG "$RPF_USER" | grep -qw "$g"; then
        sudo usermod -aG "$g" "$RPF_USER"
        echo "    Added $RPF_USER to group $g"
    fi
done

step "3/11 Fetching PeppyMeter, the meter skins and PeppySpectrum"
fetch() { # fetch FOLDER REPO
    if [ -d "$1/.git" ]; then echo "    $1 already present"; else git clone --depth 1 "$2" "$1"; fi
}
fetch PeppyMeter "$PEPPYMETER_REPO"
fetch skins "$SKINS_REPO"
fetch PeppySpectrum "$PEPPYSPECTRUM_REPO"

step "4/11 Python environment (a few minutes the first time)"
echo "    (Orange 'Retrying' warnings mean a download was interrupted and pip is trying again - let it carry on.)"
[ -x venv/bin/python ] || python3 -m venv --system-site-packages venv
# The environment must see Debian's pygame (see step 2), so allow system packages and
# remove any pygame installed into the environment by an earlier version of this installer.
sed -i 's/^include-system-site-packages = false/include-system-site-packages = true/' venv/pyvenv.cfg
if compgen -G "venv/lib/python3*/site-packages/pygame" >/dev/null; then
    venv/bin/pip uninstall -y pygame
fi
venv/bin/pip install --upgrade pip
venv/bin/pip install numpy pyalsaaudio roonapi requests pillow
venv/bin/python -c "import pygame, os; print('    pygame', pygame.version.ver, 'with SDL', '.'.join(map(str, pygame.get_sdl_version())), 'from', os.path.dirname(pygame.__file__))" 2>/dev/null | grep -v 'Hello from' || die "pygame could not be loaded"

step "5/11 Settings"
if [ -f settings.conf ]; then
    echo "    Keeping your settings.conf"
    # Version 2's name for the extension in Roon becomes NeedleLight, unless you chose your own.
    if grep -q '^extension_name *= *Frame Display Bridge *$' settings.conf; then
        sed -i 's/^extension_name *= *Frame Display Bridge *$/extension_name = NeedleLight/' settings.conf
        echo "    The extension's name in Roon is now NeedleLight"
    fi
else
    cp settings.conf.example settings.conf
    echo "    Created settings.conf"
fi
if ! grep -q '^device *= *[^ ]' settings.conf; then
    mapfile -t cards < <(arecord -l 2>/dev/null | sed -n 's/^card [0-9]*: \([^ ]*\) \[.*/\1/p' | sort -u)
    if [ ${#cards[@]} -eq 1 ]; then
        sed -i "s|^device *=.*|device = plughw:CARD=${cards[0]},DEV=0|" settings.conf
        echo "    Audio capture device: plughw:CARD=${cards[0]},DEV=0"
    elif [ ${#cards[@]} -eq 0 ]; then
        warn "No audio capture device found. Plug in the USB capture device, then set"
        warn "[audio] device in settings.conf (see 'arecord -l')."
    else
        warn "Several capture devices found (${cards[*]}). Set [audio] device in settings.conf,"
        warn "e.g. device = plughw:CARD=${cards[0]},DEV=0"
    fi
fi
[ -f meter_folders.txt ] || cp default_meter_folders.txt meter_folders.txt
touch meter_strip.txt vis_strip.txt

step "6/11 Configuring PeppyMeter"
venv/bin/python configure_peppymeter.py

step "7/11 Visualiser skins"
venv/bin/python vis_make_skins.py | grep -v 'pygame\|Hello from'
# Gelo5's meter + spectrum designs and the digital-clock font they were drawn for. Not part
# of this project: downloaded from their own homes, like the meter skins. If a download
# fails the rest still works; run this installer again later to try again.
venv/bin/python - "$HYBRID_PACKS" "$DSEG_ZIP" <<'PYEOF' || warn "Could not fetch everything; the rest still works. Run install.sh again later to retry."
import io, os, sys, urllib.request, zipfile
packs, dseg = sys.argv[1].split(), sys.argv[2]
ok = True
def fetch(url):
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read()
os.makedirs("vis_hybrid", exist_ok=True)
for url in packs:
    name = os.path.basename(url)[:-4]
    if os.path.isdir(os.path.join("vis_hybrid", name, "templates")):
        print(f"    meter + spectrum designs ({name}) already present")
        continue
    try:
        print(f"    downloading the meter + spectrum designs ({name}, about 30 MB) ...", flush=True)
        z = zipfile.ZipFile(io.BytesIO(fetch(url)))
        bad = [n for n in z.namelist() if n.startswith("/") or ".." in n.split("/")]
        if bad:
            raise ValueError("unexpected file names in the zip")
        z.extractall("vis_hybrid")
        print(f"    {name} installed")
    except Exception as e:
        ok = False
        print(f"    {name}: {e}")
font = os.path.join("vis_fonts", "DSEG7Classic-Italic.ttf")
if os.path.isfile(font):
    print("    clock font already present")
else:
    try:
        z = zipfile.ZipFile(io.BytesIO(fetch(dseg)))
        member = [n for n in z.namelist() if n.endswith("/DSEG7Classic-Italic.ttf")][0]
        os.makedirs("vis_fonts", exist_ok=True)
        with open(font, "wb") as f:
            f.write(z.read(member))
        print("    clock font installed")
    except Exception as e:
        ok = False
        print(f"    clock font: {e} (a plain font will be used for the time)")
sys.exit(0 if ok else 1)
PYEOF

step "8/11 Installing the ndl command and the services"
# Version 2 had two commands, 'meter' and 'vis'. Remove them, but only if they are ours:
# other programs use those names too.
for old in /usr/local/bin/meter /usr/local/bin/vis; do
    if ours "$old" "Roon PeppyMeter Frame"; then
        sudo rm -f "$old"
        echo "    Removed version 2's $(basename "$old") command (now: ndl)"
    fi
done
sudo rm -f /etc/sudoers.d/roon-peppymeter-frame-vis /etc/systemd/system/rpf-audio.service.d/vis.conf
sudo rmdir /etc/systemd/system/rpf-audio.service.d 2>/dev/null || true

sudo tee "$NDL" >/dev/null <<EOF
#!/bin/sh
# NeedleLight - the ndl command (installed by install.sh; the program is ndl.py)
exec /usr/bin/python3 "$RPF_DIR/ndl.py" "\$@"
EOF
sudo chmod 755 "$NDL"
other=$(type -ap ndl | grep -vx "$NDL" | head -n 1 || true)
[ -z "$other" ] || warn "Another program called ndl is at $other; NeedleLight's ($NDL) comes first."

sudo tee /etc/bash_completion.d/ndl >/dev/null <<'EOF'
# NeedleLight: Tab completion for the ndl command
_ndl() {
    local cur=${COMP_WORDS[COMP_CWORD]}
    if [ "$COMP_CWORD" -eq 1 ]; then
        COMPREPLY=($(compgen -W "all hide unhide keep reset next prev random slideshow strip shift --help --version" -- "$cur"))
    elif [ "${COMP_WORDS[1]}" = slideshow ]; then
        COMPREPLY=($(compgen -W "off --shuffle --save --delete $(ndl _loops 2>/dev/null)" -- "$cur"))
    elif [ "${COMP_WORDS[1]}" = strip ] && [ "$COMP_CWORD" -eq 2 ]; then
        COMPREPLY=($(compgen -W "clear dim black off" -- "$cur"))
    fi
}
complete -F _ndl ndl
EOF

make_fifo="/bin/sh -c '[ -p $PIPE ] || { rm -f $PIPE; mkfifo -m 666 $PIPE; }'"
unit() { sudo tee "/etc/systemd/system/$1.service" >/dev/null; }

unit rpf-audio <<EOF
[Unit]
Description=NeedleLight - audio capture (meter levels and spectrum data)
After=sound.target

[Service]
Type=simple
User=$RPF_USER
WorkingDirectory=$RPF_DIR
Environment=PYTHONUNBUFFERED=1
ExecStartPre=$make_fifo
ExecStart=$RPF_DIR/venv/bin/python $RPF_DIR/vis_audio_hub.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

unit rpf-roon <<EOF
[Unit]
Description=NeedleLight - Roon bridge (extension)
Wants=network-online.target
After=network-online.target

[Service]
Type=simple
User=$RPF_USER
WorkingDirectory=$RPF_DIR
Environment=PYTHONUNBUFFERED=1
RuntimeDirectory=roon-peppymeter-frame
RuntimeDirectoryPreserve=yes
ExecStart=$RPF_DIR/venv/bin/python $RPF_DIR/roon_bridge.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

unit rpf-display <<EOF
[Unit]
Description=NeedleLight - meters display
Wants=rpf-audio.service
After=rpf-audio.service rpf-roon.service

[Service]
Type=simple
User=$RPF_USER
WorkingDirectory=$RPF_DIR/PeppyMeter
Environment=SDL_VIDEODRIVER=kmsdrm SDL_RENDER_DRIVER=opengles2 PYTHONUNBUFFERED=1
ExecStartPre=$make_fifo
ExecStart=$RPF_DIR/venv/bin/python $RPF_DIR/frame_display.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

unit rpf-vis <<EOF
[Unit]
Description=NeedleLight - visualiser display
Wants=rpf-audio.service
After=rpf-audio.service rpf-roon.service rpf-display.service
# Only one program can drive the screen: starting this stops the meters, and starting the
# meters stops this.
Conflicts=rpf-display.service

[Service]
Type=simple
User=$RPF_USER
WorkingDirectory=$RPF_DIR
Environment=SDL_VIDEODRIVER=kmsdrm SDL_RENDER_DRIVER=opengles2 PYTHONUNBUFFERED=1
ExecStart=$RPF_DIR/venv/bin/python $RPF_DIR/vis_spectrum_display.py
Restart=always
RestartSec=5
EOF
# No [Install] section on purpose: the meters start at boot, then rpf-restore brings back a
# visualiser if that was the last thing chosen.

unit rpf-restore <<EOF
[Unit]
Description=NeedleLight - after a restart, show what was last chosen
After=rpf-display.service rpf-roon.service

[Service]
Type=oneshot
User=$RPF_USER
ExecStart=$NDL _restore

[Install]
WantedBy=multi-user.target
EOF

unit rpf-slideshow <<EOF
[Unit]
Description=NeedleLight - slideshow (ndl slideshow)
After=rpf-display.service rpf-roon.service

[Service]
Type=simple
User=$RPF_USER
Environment=PYTHONUNBUFFERED=1
ExecStart=$NDL _loop
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

SUDOERS_TMP=$(mktemp)
c=/usr/bin/systemctl
echo "$RPF_USER ALL=(root) NOPASSWD: $c restart rpf-display, $c restart rpf-vis, $c enable --now rpf-slideshow, $c disable --now rpf-slideshow, $c restart rpf-slideshow" > "$SUDOERS_TMP"
if sudo visudo -cf "$SUDOERS_TMP" >/dev/null; then
    sudo install -m 440 -o root -g root "$SUDOERS_TMP" /etc/sudoers.d/roon-peppymeter-frame
    echo "    'ndl' can switch the display without a password"
else
    warn "sudoers rule failed its check and was not installed; 'ndl' will ask for your password"
fi
rm -f "$SUDOERS_TMP"
sudo systemctl daemon-reload
sudo systemctl enable rpf-audio rpf-roon rpf-display rpf-restore >/dev/null 2>&1
/usr/bin/python3 ndl.py _setup

step "9/11 HDMI output mode"
CMDLINE=/boot/firmware/cmdline.txt
W=$(sed -n 's/^width *= *//p' settings.conf | tr -d ' '); W=${W:-1920}
H=$(sed -n 's/^height *= *//p' settings.conf | tr -d ' '); H=${H:-1080}
if [ ! -f "$CMDLINE" ]; then
    warn "$CMDLINE not found - skipping. Set your screen to ${W}x${H} yourself."
elif grep -q 'video=HDMI' "$CMDLINE"; then
    echo "    Already set: $(grep -o 'video=HDMI[^ ]*' "$CMDLINE")"
else
    echo "    Without this, the Pi may run the screen at the TV's own preferred mode (often 4K at 30 Hz)."
    if ask "Set HDMI-A-1 to ${W}x${H} at 60 Hz? (takes effect after a reboot)" Y; then
        sudo cp "$CMDLINE" "$CMDLINE.rpf-backup"
        sudo sed -i "1 s/\$/ video=HDMI-A-1:${W}x${H}@60/" "$CMDLINE"
        echo "    Done (backup: $CMDLINE.rpf-backup)"
        REBOOT_NEEDED=1
    fi
fi

step "10/11 Starting"
ZONES_FILE=/run/roon-peppymeter-frame/zones.txt
rm -f "$ZONES_FILE"
sudo systemctl restart rpf-roon rpf-audio
sleep 3
sudo systemctl restart rpf-display
sleep 2
if systemctl is-enabled --quiet rpf-slideshow 2>/dev/null; then
    sudo systemctl restart rpf-slideshow
else
    "$NDL" _restore
fi
sleep 3
for s in rpf-audio rpf-roon rpf-display rpf-vis rpf-slideshow; do
    state=$(systemctl is-active $s || true)
    case "$s:$state" in rpf-vis:inactive|rpf-slideshow:inactive) continue ;; esac
    printf '    %-14s %s\n' "$s" "$state"
done

step "11/11 Connecting to Roon"
EXT_NAME=$(sed -n 's/^extension_name *= *//p' settings.conf | tr -d '\r')
EXT_NAME=${EXT_NAME:-NeedleLight}
ZONE=$(sed -n 's/^zone *= *//p' settings.conf | tr -d '\r')
if [ -n "$ZONE" ]; then
    echo "    Following zone: $ZONE (from settings.conf)"
elif [ ! -t 0 ]; then
    warn "Not running interactively - connect to Roon yourself (see below)."
else
    echo "    In Roon, open Settings > Extensions and click Enable next to \"$EXT_NAME\"."
    echo "    (If it's already enabled, there's nothing to do.)"
    echo "    Waiting for Roon... press Enter to skip and do this later."
    for _ in $(seq 150); do
        [ -s "$ZONES_FILE" ] && break
        if read -r -t 2; then break; fi
    done
    if [ -s "$ZONES_FILE" ]; then
        mapfile -t zones < "$ZONES_FILE"
        echo "    Connected. Which zone should NeedleLight follow?"
        for i in "${!zones[@]}"; do printf '      %d) %s\n' $((i + 1)) "${zones[$i]}"; done
        n=""
        while true; do
            if ! read -r -p "    Zone number: " n; then n=""; break; fi
            if [[ "$n" =~ ^[0-9]+$ ]] && [ "$n" -ge 1 ] && [ "$n" -le ${#zones[@]} ]; then break; fi
            echo "    Please enter a number from 1 to ${#zones[@]}."
        done
        if [ -n "$n" ]; then
            ZONE="${zones[$((n - 1))]}"
            Z="$ZONE" awk '/^zone *=/ { print "zone = " ENVIRON["Z"]; next } { print }' settings.conf > settings.conf.tmp
            mv settings.conf.tmp settings.conf
            sudo systemctl restart rpf-roon
            echo "    Following zone: $ZONE"
        fi
    else
        warn "Skipped - you can do this later (see below)."
    fi
fi

echo
echo "Installed."
if [ -z "$ZONE" ]; then
    echo "To finish connecting to Roon:"
    echo "  1. In Roon: Settings > Extensions > enable \"$EXT_NAME\"."
    echo "  2. List the zones Roon can see:"
    echo "        journalctl -u rpf-roon -n 20 --no-pager"
    echo "     Put one in settings.conf under [roon] (zone = ...), then:"
    echo "        sudo systemctl restart rpf-roon"
fi
echo "Play some music. 'ndl' lists what NeedleLight can show; 'ndl -h' shows what it can do."
echo "(Tab completion for ndl starts in your next login.)"
if [ "${REBOOT_NEEDED:-0}" = 1 ]; then echo "Reboot when convenient (sudo reboot) to apply the HDMI mode."; fi
echo
