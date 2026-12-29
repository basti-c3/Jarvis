import platform
from pathlib import Path

spotify_base_url = "https://api.spotify.com/v1"
spotify_token_url = "https://accounts.spotify.com/api/token"
spotify_redirect_url = 'http://127.0.0.1:3000/callback'  # Spotify does not allow "localhost" anymore
spotify_auth_url = 'https://accounts.spotify.com/authorize'
BASE_DIR: Path = Path(__file__).resolve().parents[2]
SRC_DIR: Path = BASE_DIR / "src"
ENV_FILE_PATH = str(BASE_DIR / ".env")

machine = platform.machine().lower()
IS_RASPBERRY_PI = machine in ("aarch64", "arm64", "armv7l")

RESOURCE_DIR: Path = BASE_DIR / "src" / "resources"
JARVIS_AWAKEN_PATH: Path = RESOURCE_DIR / "activation_sound.wav"
VOICE_DIR: Path = BASE_DIR / "models" / "jarvis_voice"
SPOTIFY_TOKEN_DIR_PATH = str(RESOURCE_DIR / "spotify_tokens")
STT_MODEL_PATH = str(BASE_DIR / "models" / "vosk-model-small-en-us-0.15")

# Spotify player of the Raspberry Pi, see pi/setup_spotify.sh
SOLOIST_PATH = str(Path.home() / ".local" / "bin" / "soloist")

# Config
env_config_path = lambda env: str(BASE_DIR / f"config/{env}-env.yml")
