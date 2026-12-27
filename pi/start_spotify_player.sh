#!/usr/bin/env bash
# Started by jarvis-spotify.service:   start_spotify_player.sh <device name>
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

# After booting the Pi needs a moment to get online. The player signs in only once when it starts and does not try again
# later, so wait until Spotify answers. This also waits for the correct time, as the connection is refused without it.
until curl --silent --output /dev/null --max-time 5 https://api.spotify.com/; do
    [ -n "${waiting:-}" ] || echo "Waiting for the internet..."
    waiting=1
    sleep 3
done

speaker="$(PYTHONPATH=src .venv/bin/python -m shared.speaker)"
# The player does not remember its volume. Without this it would start at 40, which is loud on the Anker
volume="$(sed -n 's/^MUSIC_VOLUME=["'"'"']\{0,1\}\([0-9]\{1,3\}\).*/\1/p' .env | tail -n 1)"

# While Jarvis listens he turns down this stream. PipeWire must not remember that for the next one
export PIPEWIRE_PROPS='{ state.restore-props = false }'
exec "$HOME/.local/bin/soloist" -n "$1" --audio-device "$speaker" --ws 127.0.0.1:0 --cache-size 1000 \
    --initial-volume "${volume:-20}"
