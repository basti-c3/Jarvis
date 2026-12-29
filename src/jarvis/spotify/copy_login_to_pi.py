"""Copies the Spotify login of this computer into the .env file of Jarvis on the Raspberry Pi, using ssh."""
import json
import subprocess

from dotenv import dotenv_values, set_key

from shared.paths import ENV_FILE_PATH
from shared.utils import Warn

DEFAULT_HOST = "jarvis.local"
DEFAULT_DIR = "~/Jarvis"

# Runs on the Pi. Replaces only the line of the refresh token and keeps everything else in the file
REMOTE_SCRIPT = '''
import os, sys, tempfile
jarvis_dir = os.path.expanduser(DATA["dir"])
if not os.path.isdir(os.path.join(jarvis_dir, "src", "jarvis")):
    sys.exit("Jarvis was not found in " + jarvis_dir)
path = os.path.join(jarvis_dir, ".env")
lines, mode = [], 0o600
if os.path.exists(path):
    mode = os.stat(path).st_mode & 0o777
    with open(path, encoding="utf-8") as file:
        lines = file.read().splitlines()
lines = [line for line in lines if line.split("=")[0].strip() != "SPOTIFY_REFRESH_TOKEN"]
lines.append("SPOTIFY_REFRESH_TOKEN='" + DATA["token"] + "'")
handle, temp_path = tempfile.mkstemp(dir=jarvis_dir)
with os.fdopen(handle, "w", encoding="utf-8") as file:
    file.write("\\n".join(lines) + "\\n")
os.chmod(temp_path, mode)
os.replace(temp_path, path)
'''


def ask_for_pi():
    """Asks once where Jarvis is on the Pi and remembers it. Returns None if there is no Pi to copy to."""
    print("\nThe login can also be copied to your Raspberry Pi. You are asked this only once.")
    user = input("User name on the Pi (just press Enter to skip): ").strip()
    if not user:
        return None
    host = input(f"Address of the Pi [{DEFAULT_HOST}]: ").strip() or DEFAULT_HOST
    jarvis_dir = input(f"Folder of Jarvis on the Pi [{DEFAULT_DIR}]: ").strip() or DEFAULT_DIR
    target = f"{user}@{host}"
    set_key(ENV_FILE_PATH, "PI_SSH_TARGET", target)
    set_key(ENV_FILE_PATH, "PI_JARVIS_DIR", jarvis_dir)
    return target, jarvis_dir


def copy_login_to_pi():
    """Returns whether the Pi has the current login now, or None if no Pi is set up."""
    settings = dotenv_values(ENV_FILE_PATH)
    if not settings.get("SPOTIFY_REFRESH_TOKEN"):
        Warn("There is no Spotify login to copy yet.")
        return False
    if settings.get("PI_SSH_TARGET"):
        pi = settings["PI_SSH_TARGET"], settings.get("PI_JARVIS_DIR") or DEFAULT_DIR
    else:
        pi = ask_for_pi()
    if pi is None:
        return None
    target, jarvis_dir = pi

    print(f"Copying the login to {target} (it may ask for the password of the Pi)...")
    # The token is sent as input: as an argument every user of the Pi could see it in the list of processes
    data = json.dumps({"dir": jarvis_dir, "token": settings["SPOTIFY_REFRESH_TOKEN"]})
    result = subprocess.run(["ssh", "-o", "ConnectTimeout=10", "--", target, "python3 -"],
                            input=f"DATA = {data}\n{REMOTE_SCRIPT}".encode())
    if result.returncode != 0:
        Warn("The Pi was not updated. The login is saved on this computer, so you do not have to log in again. "
             "When the Pi is reachable, start spotify_login.bat with --only-copy")
        Warn(f"The address of the Pi can be changed in {ENV_FILE_PATH} (PI_SSH_TARGET, PI_JARVIS_DIR).")
        return False
    print("The Pi has the new login. Jarvis uses it automatically, no restart needed.")
    return True
