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

PRECAL_AUDIOS_PATH: Path = BASE_DIR / "data/precalculated_jarvis_audios"
JARVIS_AWAKEN_PATH: Path = PRECAL_AUDIOS_PATH / "activation_sound.wav"
JARVIS_SHUTDOWN_PATH: Path = PRECAL_AUDIOS_PATH / "shuttingdowngoodbyesir.wav"
RESOURCE_DIR: Path = BASE_DIR / "src" / "resources"
SPOTIFY_TOKEN_DIR_PATH = str(RESOURCE_DIR / "spotify_tokens")
STT_MODEL_PATH = str(BASE_DIR / "models" / "vosk-model-small-en-us-0.15")

# Spotify player of the Raspberry Pi, see pi/setup_spotify.sh
SOLOIST_PATH = str(Path.home() / ".local" / "bin" / "soloist")

# Config
env_config_path = lambda env: str(BASE_DIR / f"config/{env}-env.yml")

# TTS
METADATA_FILENAME = 'metadata.csv'
RAW_DATA_DIR_NAME = 'raw_test_data'
CLEAN_DATA_DIR_NAME = 'cleaned_test_data'
VITS_MODEL_PATH = "C:/Users/basti/AppData/Local/tts/tts_models--en--ljspeech--vits/model_file.pth"
VITS_CONFIG_PATH = "C:/Users/basti/AppData/Local/tts/tts_models--en--ljspeech--vits/config.json"
XTTS_MODEL_PATH = "tts_models/multilingual/multi-dataset/xtts_v2"
DEFAULT_OUT_TEXT = "This is a generic text to be translated by this amazing new voice for testing purposes."
