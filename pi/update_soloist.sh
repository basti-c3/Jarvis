#!/usr/bin/env bash
# Installs the current version of Soloist, the Spotify player made by Spotify. Every version stops working 90 days
# after it was built, so jarvis-spotify-update.timer runs this once a week.
set -euo pipefail

SOLOIST="$HOME/.local/bin/soloist"
download_dir="$(mktemp -d)"
trap 'rm -rf "$download_dir"' EXIT

curl --fail --location --silent --show-error --retry 3 --proto '=https' --proto-redir '=https' \
    -o "$download_dir/soloist.tar.gz" https://soloist-builds.spotifycdn.com/soloist_release_arm64.tar.gz
tar -xzf "$download_dir/soloist.tar.gz" -C "$download_dir"
new="$(find "$download_dir" -type f -name soloist | head -n 1)"
[ -n "$new" ] || { echo "The download does not contain the player." >&2; exit 1; }
chmod 755 "$new"
"$new" --version  # Never replace a working version with one that does not start

if cmp -s "$new" "$SOLOIST"; then
    echo "Already up to date."
    exit 0
fi
mkdir -p "$(dirname "$SOLOIST")"
install -m 755 "$new" "$SOLOIST.new"
mv -f "$SOLOIST.new" "$SOLOIST"
echo "Installed."
systemctl --user try-restart jarvis-spotify.service || true
