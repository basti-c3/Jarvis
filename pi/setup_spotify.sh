#!/usr/bin/env bash
# Makes the Raspberry Pi a Spotify player and lets Jarvis always play there. Run pi/setup.sh first.
#   bash pi/setup_spotify.sh             install or repair, can be run again at any time
#   bash pi/setup_spotify.sh --new-key   enter another Soloist API key
#   bash pi/setup_spotify.sh --remove    undo, Jarvis plays at the active Spotify device again
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."
JARVIS_DIR="$PWD"
DEVICE_NAME="Jarvis"
SOLOIST="$HOME/.local/bin/soloist"
KEY_MARKER="$HOME/.local/share/soloist/.jarvis-key-set"
UNIT_DIR="$HOME/.config/systemd/user"
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"

step() { printf '\n==> %s\n' "$1"; }
fail() { printf '\nERROR: %s\n' "$1" >&2; exit 1; }

[ "$(id -u)" -ne 0 ] || fail "Please run this as your normal user, without sudo."
[ "$(uname -m)" = "aarch64" ] || fail "A 64 bit Raspberry Pi OS is needed, this is $(uname -m)."
[ -x .venv/bin/python ] || fail "Run this first: bash pi/setup.sh"

if [ "${1:-}" = "--remove" ]; then
    systemctl --user disable --now jarvis-spotify.service jarvis-spotify-update.timer || true
    rm -f "$UNIT_DIR"/jarvis-spotify.service "$UNIT_DIR"/jarvis-spotify-update.{service,timer} \
          "$UNIT_DIR/jarvis.service.d/spotify.conf"
    systemctl --user daemon-reload
    systemctl --user restart jarvis.service
    echo "Removed. Jarvis plays at the active Spotify device again."
    exit 0
fi

step "Installing PipeWire, which lets Jarvis and the music share the speaker"
sudo apt-get update
sudo apt-get install -y pipewire pipewire-bin pipewire-pulse wireplumber curl

step "Downloading the Spotify player from Spotify"
bash pi/update_soloist.sh

if [ ! -f "$KEY_MARKER" ] || [ "${1:-}" = "--new-key" ]; then
    step "Soloist API key"
    echo "Create your key at https://developer.spotify.com/dashboard/soloist (needs Premium) and paste it here."
    "$SOLOIST" setup-api-key
    mkdir -p "$(dirname "$KEY_MARKER")"
    touch "$KEY_MARKER"
fi

step "Looking for the speaker"
# Jarvis must not use the speaker while PipeWire looks at it for the first time
systemctl --user stop jarvis.service jarvis-tts.service jarvis-stt.service jarvis-spotify.service 2>/dev/null || true
systemctl --user enable --now pipewire.socket pipewire-pulse.socket wireplumber.service
PYTHONPATH=src .venv/bin/python -m shared.speaker || {
    systemctl --user start jarvis.service
    fail "PipeWire does not find the Anker. Jarvis runs like before, but music cannot play here yet."
}

step "Installing the services"
mkdir -p "$UNIT_DIR/jarvis.service.d"
for unit in jarvis-spotify.service jarvis-spotify-update.service jarvis-spotify-update.timer; do
    sed -e "s|@JARVIS_DIR@|$JARVIS_DIR|g" -e "s|@DEVICE_NAME@|$DEVICE_NAME|g" "pi/$unit" > "$UNIT_DIR/$unit"
done
cat > "$UNIT_DIR/jarvis.service.d/spotify.conf" <<CONF
# Written by pi/setup_spotify.sh
[Unit]
Wants=jarvis-spotify.service
After=wireplumber.service

[Service]
Environment=SPOTIFY_DEVICE=$DEVICE_NAME
# PipeWire has to look at the Anker before Jarvis uses its microphone
ExecStartPre=-$JARVIS_DIR/.venv/bin/python -m shared.speaker
CONF
systemctl --user daemon-reload
systemctl --user enable --quiet jarvis-spotify.service
systemctl --user enable --quiet --now jarvis-spotify-update.timer
systemctl --user restart jarvis-spotify.service
systemctl --user restart jarvis.service

step "Connecting to your Spotify account"
if ! "$SOLOIST" ctl now >/dev/null 2>&1; then
    echo "Open Spotify on your phone or computer (same network), tap the devices symbol, choose \"$DEVICE_NAME\""
    echo "and play a song. Waiting up to 5 minutes..."
    for _ in $(seq 100); do
        sleep 3
        "$SOLOIST" ctl now >/dev/null 2>&1 && break
    done
fi
"$SOLOIST" ctl now >/dev/null 2>&1 || fail "Not connected yet. Run this again, or look at the log:
  sudo journalctl -n 50 _SYSTEMD_USER_UNIT=jarvis-spotify.service"

cat <<DONE

Done. Jarvis now always plays on the Anker. Say "Jarvis, play some chilling music".

  Music volume:  $SOLOIST ctl volume 40
  Log:           sudo journalctl -f _SYSTEMD_USER_UNIT=jarvis-spotify.service
  Undo:          bash pi/setup_spotify.sh --remove
DONE
