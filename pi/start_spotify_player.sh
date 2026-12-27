#!/usr/bin/env bash
# Started by jarvis-spotify.service:   start_spotify_player.sh <device name>
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
speaker="$(PYTHONPATH=src .venv/bin/python -m shared.speaker)"
exec "$HOME/.local/bin/soloist" -n "$1" --audio-device "$speaker" --ws 127.0.0.1:0 --cache-size 1000
