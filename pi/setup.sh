#!/usr/bin/env bash
# Installs Jarvis on a Raspberry Pi (64 bit Raspberry Pi OS) and starts it automatically at every boot.
# Can be run again at any time, for example after "git pull":   bash pi/setup.sh
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."
JARVIS_DIR="$PWD"
MODEL="vosk-model-small-en-us-0.15"
UNIT_DIR="$HOME/.config/systemd/user"
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"

step() { printf '\n==> %s\n' "$1"; }
fail() { printf '\nERROR: %s\n' "$1" >&2; exit 1; }

[ "$(id -u)" -ne 0 ] || fail "Please run this as your normal user, without sudo."
[ "$(uname -m)" = "aarch64" ] || fail "A 64 bit Raspberry Pi OS is needed, this is $(uname -m)."
python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' || fail "Python 3.10 or newer is needed."
if [ ! -f .env ]; then
    cp pi/env.example .env
    chmod 600 .env
    fail "There was no .env file yet. Copy the one from your computer or fill in $JARVIS_DIR/.env, then run this again."
fi

step "Installing system packages"
sudo apt-get update
sudo apt-get install -y python3-venv libportaudio2 espeak-ng iputils-arping curl unzip

step "Installing Python packages"
[ -x .venv/bin/python ] || python3 -m venv .venv
.venv/bin/python -m pip install --quiet --upgrade pip
.venv/bin/python -m pip install --quiet -e .

if [ ! -f "models/$MODEL/am/final.mdl" ]; then
    step "Downloading the speech recognition model (40 MB)"
    download_dir="$(mktemp -d)"
    trap 'rm -rf "$download_dir"' EXIT
    curl -fL --retry 3 -o "$download_dir/model.zip" "https://alphacephei.com/vosk/models/$MODEL.zip"
    unzip -q "$download_dir/model.zip" -d models
fi

step "Installing the services"
mkdir -p "$UNIT_DIR"
for unit in jarvis jarvis-stt jarvis-tts; do
    sed "s|@JARVIS_DIR@|$JARVIS_DIR|g" "pi/$unit.service" > "$UNIT_DIR/$unit.service"
done
systemctl --user daemon-reload
systemctl --user stop jarvis.service jarvis-stt.service jarvis-tts.service

step "Checking everything, you should hear \"At your service, Sir\""
.venv/bin/python -m jarvis.check || fail "Fix the problems marked with FAIL above, then run this again."

step "Starting Jarvis"
sudo loginctl enable-linger "$USER"  # Start at boot, not only when somebody logs in
systemctl --user enable --quiet jarvis.service
systemctl --user restart jarvis.service
sleep 8
systemctl --user --no-pager --lines=0 status jarvis-stt jarvis-tts jarvis || true
for unit in jarvis-stt jarvis-tts jarvis; do
    systemctl --user is-active --quiet "$unit" || fail "$unit is not running. See: sudo journalctl -n 50 _SYSTEMD_USER_UNIT=$unit.service"
done

cat <<DONE

Jarvis is running and will start at every boot. Say "Jarvis, skip this song".

  Logs:     sudo journalctl -f _SYSTEMD_USER_UNIT=jarvis.service _SYSTEMD_USER_UNIT=jarvis-stt.service _SYSTEMD_USER_UNIT=jarvis-tts.service
  Restart:  systemctl --user restart jarvis
  Stop:     systemctl --user stop jarvis
DONE
