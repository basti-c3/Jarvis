import json
import os
import subprocess
import threading
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import requests
import base64

from dotenv import dotenv_values, load_dotenv, set_key

from jarvis.exceptions import SpotifyConnectionError
from shared.paths import spotify_base_url, spotify_token_url, spotify_redirect_url, spotify_auth_url, \
    SPOTIFY_TOKEN_DIR_PATH, ENV_FILE_PATH, SOLOIST_PATH
from jarvis.spotify.ResponseError import ResponseError
from jarvis.spotify.spotify_utils import print_warning_response_json_if_possible
from shared.utils import *


REQUEST_TIMEOUT = (5, 10)  # Seconds to connect / to answer. Without it a lost connection blocks Jarvis forever
DEVICE_CACHE_SECONDS = 20  # Long enough for one command, devices come and go between commands


CONNECTION_REUSE_SECONDS = 30  # A connection that was not used for longer could be dead
MORE_TRACKS_SEARCHES = 4
TRACKS_PER_SEARCH = 5  # Spotify returns no more at once, although 10 are asked for
START_TIMEOUT = 6  # Seconds until the music has to play


class PlaybackNotStartedError(Exception):
    """Spotify accepted the command, but nothing is playing."""


class SpotifyLoginRequiredError(Exception):
    def __init__(self, reason):
        super().__init__(f"{reason} Please log in again with spotify_login.bat on your computer "
                         "(Spotify requires this every 180 days). Jarvis does not have to be restarted.")


def get_authorization_url(client_id):
    """The page where the user allows Jarvis to control their Spotify account."""
    params = {
        'client_id': client_id,
        'response_type': 'code',
        'redirect_uri': spotify_redirect_url,
        'scope': 'user-read-playback-state user-modify-playback-state'
    }
    return f"{spotify_auth_url}?{urllib.parse.urlencode(params)}"


class SpotifyApiCommunicationService:
    def __init__(self):
        self.base_url = spotify_base_url
        self.token_url = spotify_token_url
        self.token_dir_path = SPOTIFY_TOKEN_DIR_PATH
        if not os.path.exists(self.token_dir_path) or len(os.listdir(self.token_dir_path)) == 0:
            Warn(f"Error: spotify token path does not exist: {os.path.abspath(self.token_dir_path)}")
        self.token_date_format = "%Y-%m-%d_%H-%M-%S"

        # Load environment variables from .env file
        load_dotenv()
        self.client_id = os.getenv('SPOTIFY_CLIENT_ID')
        self.client_secret = os.getenv('SPOTIFY_CLIENT_SECRET')
        if not self.client_id or not self.client_secret:
            raise ValueError("Error in SpotifyAPI __init__: SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET must be set")

        # Load access token
        self.refresh_token = None  # Read from the .env file when it is needed
        self._access_token_dict = None  # placeholder

        # Connect device
        self.device_id = None
        self._device_found_at = None
        self._device_lock = threading.Lock()  # A command waits for the search that was started while it was spoken

        self._session = None
        self._session_used_at = None

    @property
    def _http(self):
        """Keeps the connection open during a command, as a new one for each request takes longer than the request."""
        now = time.monotonic()
        if self._session is None or now - self._session_used_at > CONNECTION_REUSE_SECONDS:
            self._session = requests.Session()
        self._session_used_at = now
        return self._session

    def connect_device(self):
        self._ensure_device_connected()

    def _ensure_device_connected(self):
        with self._device_lock:
            self._find_device()

    def _find_device(self):
        """
        Look for a device to play at. If SPOTIFY_DEVICE is set (by pi/setup_spotify.sh), always use the device with
        that name, otherwise preferably the one that is currently active.
        """
        if self.device_id is not None and time.monotonic() - self._device_found_at < DEVICE_CACHE_SECONDS:
            return
        self.device_id = None
        wanted_name = os.getenv('SPOTIFY_DEVICE')
        if wanted_name:
            device = self._find_device_by_name(wanted_name) or self._wake_up_own_player(wanted_name)
            if device is None:
                raise SpotifyConnectionError(f"Spotify does not list the device '{wanted_name}'. Is its player running?")
        else:
            devices = [device for device in self.get_available_devices() or [] if device.get('id')]
            if not devices:
                raise SpotifyConnectionError("No devices found to play at!")
            device = next((device for device in devices if device.get('is_active')), devices[0])
        self.device_id = device['id']
        self._device_found_at = time.monotonic()

    def _find_device_by_name(self, name):
        for device in self.get_available_devices() or []:
            if device.get('id') and device['name'].strip().lower() == name.strip().lower():
                return device
        return None

    def _wake_up_own_player(self, name):
        """Spotify can forget a device that was not used for a while. The player on this machine can report itself."""
        if not os.path.exists(SOLOIST_PATH):
            return None
        try:
            subprocess.run([SOLOIST_PATH, "ctl", "activate"], capture_output=True, text=True, timeout=10, check=True)
        except (subprocess.SubprocessError, OSError) as error:
            Warn(f"The Spotify player does not respond: {getattr(error, 'stderr', '') or error}")
            return None
        for _ in range(5):
            time.sleep(1)
            device = self._find_device_by_name(name)
            if device is not None:
                return device
        return None

    def _wait_until_playing(self):
        """Spotify also accepts commands for players that are stuck, so look whether the music really plays."""
        end = time.monotonic() + START_TIMEOUT
        while True:
            time.sleep(0.7)
            try:
                response = self._http.get(f"{self.base_url}/me/player", headers=self.get_headers(), timeout=REQUEST_TIMEOUT)
            except requests.RequestException as error:
                if time.monotonic() <= end:
                    continue
                # Spotify already accepted the command, so the music most likely plays
                Warn(f"Spotify: Could not check the playback: {error}")
                return
            if response.status_code not in [200, 204]:
                Warn(f"Spotify: Could not check the playback, status: {response.status_code}")
                return
            state = response.json() if response.status_code == 200 else {}
            if (state.get('is_playing') and (state.get('device') or {}).get('id') == self.device_id
                    and (state.get('progress_ms') or 0) > 0):
                return
            if time.monotonic() > end:
                self.device_id = None  # Search again the next time
                raise PlaybackNotStartedError(f"Spotify accepted the command, but nothing is playing: "
                                              f"playing={state.get('is_playing')}, "
                                              f"device={(state.get('device') or {}).get('name')}")

    def get_available_devices(self):
        """Retrieve a list of available Spotify Connect devices."""
        url = f"{self.base_url}/me/player/devices"
        headers = self.get_headers()
        response = self._http.get(url, headers=headers, timeout=REQUEST_TIMEOUT)

        if response.status_code == 200:
            devices = response.json().get('devices', [])
            print("Found available devices:")
            for device in devices:
                print(
                    f" - {device['name']} (ID: {device['id']}) - Type: {device['type']}, Active: {device['is_active']}")
            return devices
        else:
            Warn(f"Spotify: Failed to get available devices, status: {response.status_code}")
            print_warning_response_json_if_possible(response)
            return None

    def get_access_token(self):
        """Get a new access token if needed."""
        access_token_dict = self._access_token_dict  # Might be None

        if access_token_dict is None:
            self.load_saved_token()
            access_token_dict = self._access_token_dict  # Might still be None or expired

        # Check if the current access token is expired or about to expire
        current_time = datetime.now()
        expiring_time = datetime.strptime(access_token_dict.get('expires_at', current_time),
                                          self.token_date_format) if access_token_dict is not None else None
        if access_token_dict is None or expiring_time <= current_time:
            print("Access token is None, expired or about to expire. Refreshing...")
            self.refresh_access_token()
            access_token_dict = self._access_token_dict

        return access_token_dict.get('access_token')

    def load_saved_token(self):
        now = datetime.now()
        for filename in os.listdir(self.token_dir_path):
            if filename.startswith("spotify_access_token-") and filename.endswith(".json"):
                # Extract date from filename
                date_str = filename[len("spotify_access_token-"): -len(".json")]
                try:
                    file_date = datetime.strptime(date_str, self.token_date_format)
                except ValueError:
                    Warn(f"Warning in Spotify.load_saved_token: Date format invalid, got {date_str}, expect isoformat")
                    continue

                # Check if the file is older than close to one hour (avoid overlap at the edge)
                if now - file_date >= timedelta(minutes=59):
                    os.remove(os.path.join(self.token_dir_path, filename))
                else:
                    # Read the file into a dictionary
                    with open(os.path.join(self.token_dir_path, filename), 'r') as file:
                        data = json.load(file)
                    self._access_token_dict = data
                    return

    def save_token(self):
        if self._access_token_dict is None:
            raise Exception("Error in Spotify.save_token: self._access_token_dict is None but cannot be at this point")
        current_time = datetime.now()
        # Create a timestamp in ISO format
        timestamp = current_time.strftime(self.token_date_format)

        # Construct the filename
        filename = f"spotify_access_token-{timestamp}.json"
        file_path = os.path.join(self.token_dir_path, filename)

        # Ensure the directory exists
        os.makedirs(self.token_dir_path, exist_ok=True)

        # Remove old tokens
        for filename in os.listdir(self.token_dir_path):
            if filename.startswith("spotify_access_token-") and filename.endswith(".json"):
                os.remove(os.path.join(self.token_dir_path, filename))

        # Add the time point of the token expiring
        self._access_token_dict['expires_at'] = (
                current_time + timedelta(seconds=self._access_token_dict['expires_in'])
        ).strftime(self.token_date_format)

        # Save the new token to a JSON file
        with open(file_path, 'w') as file:
            json.dump(self._access_token_dict, file, indent=4)

    def refresh_access_token(self):
        # Always read the file, so that a new login is used without restarting Jarvis
        self.refresh_token = (dotenv_values(ENV_FILE_PATH).get('SPOTIFY_REFRESH_TOKEN')
                              or os.getenv('SPOTIFY_REFRESH_TOKEN'))
        if not self.refresh_token:
            raise SpotifyLoginRequiredError("There is no Spotify login yet.")

        client_creds = f"{self.client_id}:{self.client_secret}"
        client_creds_b64 = base64.b64encode(client_creds.encode()).decode()

        request_data = {
            "grant_type": "refresh_token",
            "refresh_token": self.refresh_token
        }
        request_headers = {
            "Authorization": f"Basic {client_creds_b64}",
            "Content-Type": "application/x-www-form-urlencoded"
        }

        response = requests.post(self.token_url, headers=request_headers, data=request_data, timeout=REQUEST_TIMEOUT)

        if response.status_code == 200:
            self._access_token_dict = response.json()
            # Spotify can replace the refresh token. The old one stops working then, so it has to be stored
            new_refresh_token = self._access_token_dict.pop('refresh_token', None)
            if new_refresh_token and new_refresh_token != self.refresh_token:
                self.refresh_token = new_refresh_token
                set_key(ENV_FILE_PATH, 'SPOTIFY_REFRESH_TOKEN', new_refresh_token)
            self.save_token()
        elif 'invalid_grant' in response.text:
            raise SpotifyLoginRequiredError("The Spotify login has expired or was revoked.")
        else:
            raise Exception(f"Error refreshing access token, status {response.status_code}: {response.text}")

    def get_headers(self):
        """Generate headers for Spotify API requests using the access token."""
        access_token = self.get_access_token()
        if not access_token:
            raise Exception("Spotify access token is None. Pleases obtain the token first")
        return {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }

    def get_album_tracks(self, album_id):
        """Get all tracks for an album using its Spotify ID."""
        self._ensure_device_connected()
        url = f"{self.base_url}/albums/{album_id}/tracks"
        return self.get_tracks_by_query(url)

    def get_tracks_by_query(self, url, results_key='items'):
        self._ensure_device_connected()
        headers = self.get_headers()
        params = {
            "market": "DE"  # Adjust market if needed
        }
        response = self._http.get(url, headers=headers, params=params, timeout=REQUEST_TIMEOUT)

        if response.status_code == 200:
            results = response.json()
            tracks = results.get(results_key, [])  # Use 'items' for the list of tracks
            return tracks
        else:
            Warn(f"Failed to get tracks for url {url}: {response.status_code}")
            return None

    def search(self, query, types='track,artist,album,playlist', limit=10, offset=0):
        """Search for content on Spotify across multiple types."""
        self._ensure_device_connected()
        url = f"{self.base_url}/search"
        headers = self.get_headers()
        params = {
            'q': query,
            'type': types,
            'limit': limit,
            'offset': offset
        }

        response = self._http.get(url, headers=headers, params=params, timeout=REQUEST_TIMEOUT)

        if response.status_code == 200:
            results = response.json()
            return results
        else:
            Warn(f"Spotify: Search failed for url {url}, status: {response.status_code}")
            return None

    def search_track(self, query_str):
        """Search for a song by name and return its Spotify ID."""
        self._ensure_device_connected()
        results = self.search(query_str, types="track")
        if results is not None:
            items = results.get('tracks', {}).get('items', [])
            if items:
                track = items[0]
                return track
            else:
                print(f"No track found with the name '{query_str}'")
                return None
        return None

    def get_more_tracks(self, track):
        """URIs of other songs by the artist of the given track. Empty if there are none or the search fails."""
        uris = {track['name'].lower(): None}  # Only one version of each song
        try:
            artist = track['artists'][0]

            def search(offset):
                try:
                    results = self.search(f'artist:"{artist["name"]}"', types="track", offset=offset) or {}
                except requests.RequestException as error:  # Keep what the other searches find
                    Warn(f"Could not find more songs: {error}")
                    return []
                return results.get('tracks', {}).get('items', [])

            offsets = [TRACKS_PER_SEARCH * number for number in range(MORE_TRACKS_SEARCHES)]
            with ThreadPoolExecutor(max_workers=len(offsets)) as pool:
                pages = list(pool.map(search, offsets))
            for others in pages:
                for other in others:
                    if other and artist['id'] in [a['id'] for a in other['artists']]:  # Not only a similar name
                        uris.setdefault(other['name'].lower(), other['uri'])
        except (KeyError, IndexError) as error:
            Warn(f"Could not find more songs: {error}")
        return [uri for uri in uris.values() if uri]

    def search_artist(self, artist_name):
        """Search for an artist by name and return their Spotify ID."""
        self._ensure_device_connected()
        results = self.search(artist_name, types="artist")
        if results is not None:
            items = results.get('artists', {}).get('items', [])
            if items:
                artist_id = items[0]['id']
                return artist_id
            else:
                Warn(f"No artist found with the name '{artist_name}'")
                return None
        return None

    def search_album(self, album_name, artist_name=None):
        """Search for an album by name and return its Spotify ID."""
        self._ensure_device_connected()
        if artist_name is not None:
            query_str = f'artist:"{artist_name}" album:"{album_name}"'
        else:
            query_str = album_name

        results = self.search(query_str, types="album")
        if results is not None:
            items = results.get('albums', {}).get('items', [])
            if items:
                album_id = items[0]['id']
                return album_id
            else:
                print(f"No album found with the name '{album_name}'")
                return None
        return None

    def search_playlist(self, playlist_name, artist_name=None):
        """Search for a playlist by name and return its Spotify ID."""
        self._ensure_device_connected()
        if artist_name is not None:
            query_str = f'artist:"{artist_name}" track:"{playlist_name}"'
            types = "track"  # When given artist_name as well ("some chilly music from Shakira"), search for tracks
        else:
            query_str = playlist_name
            types = "playlist"

        results = self.search(query_str, types=types)
        if results is not None:
            items = [item for item in results.get('playlists', {}).get('items', []) if item]  # Can contain None
            if items:
                playlist_id = items[0]['id']
                return playlist_id
            else:
                Warn(f"No playlist found with the name '{playlist_name}'")
                return None
        return None

    def play_tracks(self, track_uris, shuffle):
        """Play a list of track URIs, always beginning with the first one."""
        self._start_playback({"uris": track_uris, "offset": {"position": 0}}, shuffle)

    def play_context(self, context_uri, shuffle):
        """Play a whole artist, playlist or album by its URI, for example "spotify:artist:<id>"."""
        self._start_playback({"context_uri": context_uri}, shuffle)

    def _start_playback(self, body, shuffle):
        """Start playing the given content on the connected device."""
        self._ensure_device_connected()
        url = f"{self.base_url}/me/player/play"
        headers = self.get_headers()

        url += f"?device_id={self.device_id}"

        # Always set it, as the device remembers the state of the last time
        shuffle_url = (f"{self.base_url}/me/player/shuffle?state={'true' if shuffle else 'false'}"
                       f"&device_id={self.device_id}")
        shuffle_response = self._http.put(shuffle_url, headers=headers, timeout=REQUEST_TIMEOUT)
        if shuffle_response.status_code not in [200, 204]:
            Warn(f"Failed to set shuffle, status: {shuffle_response.status_code}")
            print_warning_response_json_if_possible(shuffle_response)

        # Make the request
        response = self._http.put(url, headers=headers, json=body, timeout=REQUEST_TIMEOUT)

        if response.status_code not in [200, 204]:
            raise ResponseError(response)
        self._wait_until_playing()

    def stop(self):
        """Stop playback on the currently connected device."""
        self._ensure_device_connected()
        if self.device_id is None:
            raise ConnectionError("No connected device found to stop playback.")

        url = f"{self.base_url}/me/player/pause?device_id={self.device_id}"
        headers = self.get_headers()
        response = self._http.put(url, headers=headers, timeout=REQUEST_TIMEOUT)

        if response.status_code not in [200, 204]:
            raise ResponseError(response)

    def play(self):
        """Play the currently selected music, whatever that is."""
        self._ensure_device_connected()
        if self.device_id is None:
            raise ConnectionError("No connected device found to play at.")

        url = f"{self.base_url}/me/player/play?device_id={self.device_id}"
        headers = self.get_headers()
        response = self._http.put(url, headers=headers, timeout=REQUEST_TIMEOUT)

        if response.status_code not in [200, 204]:
            raise ResponseError(response)

    def skip(self):
        """Skip the current song."""
        self._ensure_device_connected()
        if self.device_id is None:
            raise ConnectionError("No connected device found to skip at.")

        url = f"{self.base_url}/me/player/next?device_id={self.device_id}"
        headers = self.get_headers()
        response = self._http.post(url, headers=headers, timeout=REQUEST_TIMEOUT)

        if response.status_code not in [200, 204]:
            raise ResponseError(response)

    def repeat_mode(self, on):
        """Set the repeat mode, so that the song will be repeated a lot."""
        self._ensure_device_connected()
        if self.device_id is None:
            raise ConnectionError("No connected device found to repeat at.")

        url = f"{self.base_url}/me/player/repeat?state={'track' if on else 'off'}&device_id={self.device_id}"

        headers = self.get_headers()
        response = self._http.put(url, headers=headers, timeout=REQUEST_TIMEOUT)

        if response.status_code not in [200, 204]:
            raise ResponseError(response)


_spotify_api = None


def get_spotify_api() -> SpotifyApiCommunicationService:
    global _spotify_api
    if _spotify_api is None:
        _spotify_api = SpotifyApiCommunicationService()
    return _spotify_api
