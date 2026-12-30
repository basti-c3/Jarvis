"""What the reports have in common: they get something from the internet, and then say it."""
from concurrent.futures import ThreadPoolExecutor


class Report:
    def __init__(self):
        """Already starts to look it up, while Jarvis still says his greeting."""
        pool = ThreadPoolExecutor(max_workers=1)
        self._result = pool.submit(self.look_up)
        pool.shutdown(wait=False)

    @staticmethod
    def look_up():
        raise NotImplementedError

    def say(self):
        raise NotImplementedError
