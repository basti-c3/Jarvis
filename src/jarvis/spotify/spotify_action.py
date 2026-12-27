from jarvis.Jarvis import jarvis
from jarvis.spotify.ResponseError import ResponseError
from jarvis.spotify.SpotifyApiCommunicationService import PlaybackNotStartedError
from jarvis.spotify.spotify_utils import raise_spotify_response_error
from shared.utils import Warn


def spotify_action(success_message: str = None):
    """Decorator to wrap Spotify commands with uniform error handling."""
    def decorator(func):
        def wrapper(self, *args, **kwargs):
            try:
                result = func(self, *args, **kwargs)
                if success_message:
                    jarvis.say(success_message)
                return result
            except ResponseError as error:
                raise_spotify_response_error(error.args[0])
            except PlaybackNotStartedError as error:
                Warn(error)
                jarvis.say("I apologize, but something went wrong when trying to play something from Spotify.")
        return wrapper
    return decorator
