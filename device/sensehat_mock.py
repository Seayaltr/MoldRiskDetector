import math
import random
import time


# Fake Sense HAT class for local testing.
class SenseHatMock:
    # Start with idle state.
    def __init__(self):
        self._start = time.time()
        self._shower = False
        self._shower_start = None

    # Seconds since app started.
    def _t(self):
        return time.time() - self._start

    # Manually simulate a shower spike for N seconds.
    def trigger_shower(self, seconds=600):
        self._shower = True
        self._shower_start = time.time()
        self._shower_seconds = seconds

    # Return fake temperature in a gentle wave pattern.
    def get_temperature(self):
        base = 28 + 1.5 * math.sin(self._t() / 120.0)
        return base + random.uniform(-0.2, 0.2)

    # Return fake humidity with optional shower spikes.
    def get_humidity(self):
        base = 60 + 3 * math.sin(self._t() / 90.0)
        if self._shower:
            elapsed = time.time() - self._shower_start
            if elapsed < self._shower_seconds:
                spike = 30 + 5 * math.sin(elapsed / 10.0)
                return min(95.0, base + spike + random.uniform(-1, 1))
            else:
                self._shower = False

        return base + random.uniform(-1, 1)

    # Return fake air pressure.
    def get_pressure(self):
        return 1013.25 + random.uniform(-1, 1)

    # No-op for mock.
    def show_letter(self, *args, **kwargs):
        pass

    # No-op for mock.
    def clear(self):
        pass
