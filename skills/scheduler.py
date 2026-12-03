"""skills/scheduler.py - fila de publicacao com intervalos e aprender dos horarios."""
import random
import time

from config import SETTINGS
from core import constants

MIN_INTERVAL = SETTINGS["defaults"]["min_message_interval_minutes"] * 60


class Scheduler:
    def __init__(self):
        self.last_published = {}

    def next_slot(self, channel, today):
        """Retorna (weekday, hour) do proximo slot disponivel para o canal."""
        hours = SETTINGS["channels"][channel]["hours"]
        now = time.localtime()
        # começa a partir de 30 min a partir de agora
        base = now[3] + 30 / 60  # hora + 30min
        # ja passou o horario hoje?
        for h in hours:
            h_int = int(h)
            if h_int > now.tm_hour:
                return (now.tm_wday, h)
            if h_int == now.tm_hour:
                mi = int((h - int(h)) * 60)
                if mi >= now.tm_min + 1:
                    return (now.tm_wday, h)
        # loop para amanha
        for h in hours:
            return ((now.tm_wday + 1) % 7, h)
        return (now.tm_wday, random.choice(hours))

    def can_publish(self, channel, now=None):
        now = now or time.localtime()
        last = self.last_published.get(channel, 0)
        return (time.time() - last) >= MIN_INTERVAL

    def mark_published(self, channel):
        self.last_published[channel] = time.time()


def pick_weekday_hour():
    return (random.randint(0, 6), random.choice(constants.INITIAL_HOURS["instagram"]))


if __name__ == "__main__":
    s = Scheduler()
    print(s.next_slot("instagram", None))
