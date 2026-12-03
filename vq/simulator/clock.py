import time


class SimulationClock:
    def __init__(
        self,
        start_ts: int,
        speed_factor: float = 1.0,
    ):
        if speed_factor <= 0:
            raise ValueError("speed_factor must be positive")

        self._now = start_ts
        self.speed_factor = speed_factor

    @property
    def now(self) -> int:
        return self._now

    def tick(self) -> int:
        self._now += 1
        return self._now

    def sleep(self, elapsed: float = 0.0) -> None:
        delay = max(
            0.0,
            1.0 / self.speed_factor - elapsed,
        )

        time.sleep(delay)
