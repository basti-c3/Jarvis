"""
Log in to Spotify, needed once at the beginning and again whenever Spotify lets the login expire (after 180 days):

    python -m jarvis.spotify.get_refresh_token_from_authorization      (or double-click spotify_login.bat)

This also copies the login to the Raspberry Pi. With --only-copy it copies the existing login without a new one.

Without a browser on this machine (e.g. a Raspberry Pi over ssh) add --paste and open the link on any other computer.

The redirect URL (see shared/paths.py) has to be registered for the app at https://developer.spotify.com/dashboard
"""
import base64
import os
import sys
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

import requests
from dotenv import load_dotenv, set_key

from jarvis.spotify.copy_login_to_pi import copy_login_to_pi
from jarvis.spotify.SpotifyApiCommunicationService import get_authorization_url, REQUEST_TIMEOUT
from shared.paths import spotify_auth_url, spotify_token_url, spotify_redirect_url, ENV_FILE_PATH, IS_RASPBERRY_PI
from shared.utils import Warn


def extract_authorization_code(user_input):
    """Accepts the whole address the browser was redirected to as well as only the code."""
    user_input = user_input.strip()
    if user_input.startswith(spotify_auth_url):
        raise ValueError("This is the link to open. Needed is the address the browser shows after you accepted, "
                         f"it starts with {spotify_redirect_url}?code=")
    if '?' not in user_input:
        return user_input
    query = urllib.parse.parse_qs(urllib.parse.urlparse(user_input).query)
    if 'code' not in query:
        raise ValueError(f"Spotify did not grant access: {query.get('error', ['no code in the address'])[0]}")
    return query['code'][0]


def wait_for_redirect(on_ready=lambda: None):
    """Waits until the browser is redirected to spotify_redirect_url and returns the path including the code."""
    redirect = urllib.parse.urlparse(spotify_redirect_url)
    answers = []

    class RedirectHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            is_redirect = urllib.parse.urlparse(self.path).path == redirect.path
            if is_redirect:
                answers.append(self.path)
            self.send_response(200 if is_redirect else 404)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            if is_redirect:
                self.wfile.write(b"Jarvis received the answer. You can close this page and return to the terminal.")

        def log_message(self, *args):  # Would print the code
            pass

    with HTTPServer((redirect.hostname, redirect.port), RedirectHandler) as server:
        on_ready()
        while not answers:  # The browser also asks for other things, like an icon
            server.handle_request()
    return answers[0]


def get_refresh_token_from_authorization(authorization_code):
    """Exchanges the code for a refresh token and stores it in the .env file. Returns whether it worked."""
    if not authorization_code:
        raise ValueError("Error in get_refresh_token_from_authorization: Please provide an authorization_code")
    client_creds = f"{os.getenv('SPOTIFY_CLIENT_ID')}:{os.getenv('SPOTIFY_CLIENT_SECRET')}"
    client_creds_b64 = base64.b64encode(client_creds.encode()).decode()

    response = requests.post(
        spotify_token_url,
        headers={"Authorization": f"Basic {client_creds_b64}"},
        data={
            "grant_type": "authorization_code",
            "code": authorization_code,
            "redirect_uri": spotify_redirect_url
        },
        timeout=REQUEST_TIMEOUT
    )
    if response.status_code != 200:
        Warn(f"Failed to get the refresh token, status: {response.status_code}, {response.text}")
        return False

    set_key(ENV_FILE_PATH, 'SPOTIFY_REFRESH_TOKEN', response.json()['refresh_token'])
    print("Successfully logged in to Spotify!")
    return True


def log_in():
    """Returns whether the login worked."""
    load_dotenv(ENV_FILE_PATH)
    url = get_authorization_url(os.getenv('SPOTIFY_CLIENT_ID'))
    print(f"Open this page and accept:\n\n{url}\n")
    try:
        if "--paste" in sys.argv:
            print("The browser then shows an error page, this is expected.")
            answer = input(f"Paste the address of that page here ({spotify_redirect_url}?code=...): ")
        else:
            print("Waiting for you to accept in the browser (Ctrl+C to cancel)...")
            answer = wait_for_redirect(on_ready=lambda: webbrowser.open(url))
        return get_refresh_token_from_authorization(extract_authorization_code(answer))
    except (ValueError, OSError) as error:
        Warn(error)
        return False


def main():
    try:
        success = "--only-copy" in sys.argv or log_in()
        if success and not IS_RASPBERRY_PI:
            success = copy_login_to_pi() is not False
    except KeyboardInterrupt:
        Warn("Cancelled.")
        success = False
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
