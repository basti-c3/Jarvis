from jarvis import replies
from jarvis.Jarvis import jarvis
from jarvis.spotify.ResponseError import ResponseError
from jarvis.spotify.SpotifyApiCommunicationService import PlaybackNotStartedError
from jarvis.spotify.spotify_utils import raise_spotify_response_error
from shared.utils import Warn


def spotify_action(success_message=None):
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
                jarvis.say(replies.PLAY_FAILED)
        return wrapper
    return decorator
