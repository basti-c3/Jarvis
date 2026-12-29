import time

from jarvis import replies
from jarvis.Jarvis import jarvis
from jarvis.spotify.spotify_action import spotify_action
from jarvis.spotify.SpotifyApiCommunicationService import DEVICE_CACHE_SECONDS, get_spotify_api
from jarvis.spotify.spoken_names import say_title
from shared.utils import *


class SpotifyService:
    def __init__(self):
        self._prepared_at = None

    def is_prepared(self):
        return self._prepared_at is not None and time.monotonic() - self._prepared_at < DEVICE_CACHE_SECONDS

    def prepare(self):
        """Connects to Spotify and finds the player, while the command is still spoken."""
        self._prepared_at = time.monotonic()
        try:
            self.spotify_api.connect_device()
        except Exception as error:  # The command itself tries it again and reports it
            Warn(f"Could not prepare Spotify: {error}")

    @property
    def spotify_api(self):
        # Created at first use, so that a missing Spotify configuration does not disable all the other commands
        return get_spotify_api()

    def play_artist(self, artist_name):
        """Play music of an artist."""
        # Search for the artist to get their Spotify ID
        artist_id = self.spotify_api.search_artist(artist_name)
        if not artist_id:
            jarvis.say(replies.NOT_FOUND, name=artist_name)
            Warn(f"Cannot play artist: '{artist_name}' not found.")
            return

        self._play_context(f"spotify:artist:{artist_id}", replies.PLAY_ARTIST, artist_name)

    def play_track(self, track_name, artist_name=None):
        """Play a song, optionally by a given artist."""
        if artist_name is not None:
            query_str = f"track:{track_name} artist:{artist_name}"
        else:
            query_str = track_name

        track = self.spotify_api.search_track(query_str)
        if not track:
            Warn(f"Cannot play song: '{track_name}' not found.")
            jarvis.say(replies.NOT_FOUND, name=self._with_artist(track_name, artist_name))
            return

        # Without more songs the music would end after this one and there would be nothing to skip to
        track_uris = [track['uri']] + self.spotify_api.get_more_tracks(track)
        # What was found, which can be something else than what was understood
        found = say_title(track['name'], track['artists'][0]['name'] if track['artists'] else None)
        self._play(track_uris, replies.PLAY_SONG, found or "your song")

    def play_album(self, album_name, artist_name=None):
        """Play an album."""
        album_str = self._with_artist(album_name, artist_name)

        # Search for the album to get its Spotify ID
        album_id = self.spotify_api.search_album(album_name, artist_name)
        if not album_id:
            Warn(f"Cannot play album, got no id for '{album_name}'.")
            jarvis.say(replies.NOT_FOUND, name=f"the album {album_str}")
            return

        # Get the album tracks
        album_tracks = self.spotify_api.get_album_tracks(album_id)
        if not album_tracks:
            Warn(f"No album tracks found for album with ID {album_id}.")
            jarvis.say(replies.EMPTY_ALBUM, name=album_str)
            return

        album_track_uris = [track['uri'] for track in album_tracks]

        self._play(album_track_uris, replies.PLAY_ALBUM, album_str)

    def play_playlist(self, playlist_name, artist_name=None):
        """Play a playlist, both your own or public ones possible."""
        playlist_id = self.spotify_api.search_playlist(playlist_name, artist_name)
        if not playlist_id:
            Warn(f"Cannot play playlist, got no id for '{playlist_name}'.")
            jarvis.say(replies.NOT_FOUND, name=f"the playlist {playlist_name}")
            return

        self._play_context(f"spotify:playlist:{playlist_id}", replies.PLAY_PLAYLIST, playlist_name)

    def play_link(self, link):
        """Play a playlist, album or artist by its Spotify link, without saying anything if it works."""
        kind, spotify_id = link.split("?")[0].rstrip("/").split("/")[-2:]
        self._play_context(f"spotify:{kind}:{spotify_id}")

    @staticmethod
    def _with_artist(name, artist_name):
        return f"{name} by {artist_name}" if artist_name else name

    @spotify_action()
    def _play(self, track_uris, answer, name):
        """Play the songs in this order."""
        self.spotify_api.play_tracks(track_uris, shuffle=False)
        jarvis.say(answer, name=name)

    @spotify_action()
    def _play_context(self, context_uri, answer=None, name=None):
        """Play a whole artist or playlist in random order."""
        self.spotify_api.play_context(context_uri, shuffle=True)
        if answer:
            jarvis.say(answer, name=name)

    @spotify_action(replies.STOP)
    def stop_playing(self):
        """Stop playing music."""
        self.spotify_api.stop()

    def pause_silently(self):
        """For scenes. Spotify also reports an error if no music is playing, so nothing is said about it."""
        try:
            self.spotify_api.stop()
        except Exception as error:
            Warn(f"Could not pause the music, maybe nothing is playing: {error}")

    @spotify_action(replies.CONTINUE)
    def continue_playing(self):
        self.spotify_api.play()

    @spotify_action(replies.SKIP)
    def skip_song(self):
        self.spotify_api.skip()

    @spotify_action()
    def set_repeat_mode(self, on):
        self.spotify_api.repeat_mode(on)
        if on:
            jarvis.say(replies.REPEAT)
        else:
            jarvis.say(replies.REPEAT_OFF)


spotify_service = SpotifyService()
