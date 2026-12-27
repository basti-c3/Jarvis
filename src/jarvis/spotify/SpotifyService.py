from jarvis.Jarvis import jarvis
from jarvis.spotify.SpotifyCommandTypes import PlayType
from jarvis.spotify.spotify_action import spotify_action
from jarvis.spotify.SpotifyApiCommunicationService import get_spotify_api
from shared.utils import *


class SpotifyService:
    @property
    def spotify_api(self):
        # Created at first use, so that a missing Spotify configuration does not disable all the other commands
        return get_spotify_api()

    def play_artist(self, artist_name):
        """Play music of an artist."""
        # Search for the artist to get their Spotify ID
        artist_id = self.spotify_api.search_artist(artist_name)
        if not artist_id:
            # jarvis.say(f"Sorry, but I did not find artist {artist_name}.")
            jarvis.say(f"Sorry Sir, but I did not find that artist.")
            Warn(f"Cannot play artist: '{artist_name}' not found.")
            return

        self._play_context(f"spotify:artist:{artist_id}", shuffle=True)

    def play_track(self, track_name, artist_name=None):
        """Play a song, optionally by a given artist."""
        if artist_name is not None:
            query_str = f"track:{track_name} artist:{artist_name}"
        else:
            query_str = track_name

        play_content_str = f"{track_name} by {artist_name}" if artist_name else track_name

        track = self.spotify_api.search_track(query_str)
        if not track:
            Warn(f"Cannot play song: '{track_name}' not found.")
            # jarvis.say(f"Sorry, but I did not find the song {play_content_str}.")
            jarvis.say("Sorry Sir, but I could not find that song.")
            return

        # Without more songs the music would end after this one and there would be nothing to skip to
        track_uris = [track['uri']] + self.spotify_api.get_more_tracks(track)
        self._play(track_uris, PlayType.track, play_content_str, shuffle=False)

    def play_album(self, album_name, artist_name=None):
        """Play an album."""
        play_content_str = f'{album_name} by {artist_name}' if artist_name else album_name

        # Search for the album to get its Spotify ID
        album_id = self.spotify_api.search_album(album_name, artist_name)
        if not album_id:
            Warn(f"Cannot play album, got no id for '{album_name}'.")
            # jarvis.say(f"Sorry, but I did not find the album {play_content_str}.")
            jarvis.say("Sorry Sir, but I did not find that album by id.")
            return

        # Get the album tracks
        album_tracks = self.spotify_api.get_album_tracks(album_id)
        if not album_tracks:
            Warn(f"No album tracks found for album with ID {album_id}.")
            # jarvis.say(f"Sorry, but I did not find any tracks for album {play_content_str}.")
            jarvis.say("Sorry Sir, but I did not find that album.")
            return

        album_track_uris = [track['uri'] for track in album_tracks]

        self._play(album_track_uris, PlayType.album, play_content_str, shuffle=False)

    def play_playlist(self, playlist_name, artist_name=None):
        """Play a playlist, both your own or public ones possible."""
        playlist_id = self.spotify_api.search_playlist(playlist_name, artist_name)
        if not playlist_id:
            Warn(f"Cannot play playlist, got no id for '{playlist_name}'.")
            # jarvis.say(f"Sorry, but I did not find the playlist {play_content_str}.")
            jarvis.say("Sorry Sir, but I did not find that playlist.")
            return

        self._play_context(f"spotify:playlist:{playlist_id}", shuffle=True)

    @spotify_action("Certainly, Sir. Playing from Spotify now!")
    def _play(self, track_uris, play_type, play_content_str, shuffle=True):
        """Send the play command."""
        self.spotify_api.play_tracks(track_uris, shuffle)

    @spotify_action("Certainly, Sir. Playing from Spotify now!")
    def _play_context(self, context_uri, shuffle=True):
        """Send the play command for a whole artist or playlist."""
        self.spotify_api.play_context(context_uri, shuffle)

    @spotify_action("Of course, Sir!")
    def stop_playing(self):
        """Stop playing music."""
        self.spotify_api.stop()

    @spotify_action("Most certainly, Sir! Enjoy!")
    def continue_playing(self):
        self.spotify_api.play()

    @spotify_action("Alright, skipping the song!")
    def skip_song(self):
        self.spotify_api.skip()

    @spotify_action()
    def set_repeat_mode(self, on):
        self.spotify_api.repeat_mode(on)
        if on:
            jarvis.say("Alright, let's make an infinite loop of this song!")
        else:
            jarvis.say("Turning repeat mode off again.")


spotify_service = SpotifyService()
