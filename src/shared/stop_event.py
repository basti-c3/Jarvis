import threading

stop_event = threading.Event()
quit_requested = threading.Event()  # Set if Jarvis was told to stop, in contrast to stopping because of an error
