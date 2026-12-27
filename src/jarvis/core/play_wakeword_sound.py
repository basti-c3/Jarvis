import threading

from shared.speaker import play_on_speaker


def play_wakeword_sound(file_path: str):
    """
    Plays a wakeword WAV file asynchronously.
    """

    def _play():
        play_on_speaker(file_path, volume=1)

    # Run in a separate thread so it doesn't block your main loop
    threading.Thread(target=_play, daemon=True).start()
