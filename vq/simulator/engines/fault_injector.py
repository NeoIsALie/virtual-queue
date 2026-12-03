import heapq
import random
from itertools import count


class FaultInjector:

    def __init__(
        self,
        duplicate_probability: float = 0.02,
        delay_probability: float = 0.05,
        max_delay_seconds: int = 60,
        seed: int = 42,
    ):
        if not 0 <= duplicate_probability <= 1:
            raise ValueError("Invalid duplicate probability")

        if not 0 <= delay_probability <= 1:
            raise ValueError("Invalid delay probability")

        if max_delay_seconds < 1:
            raise ValueError("Invalid maximum delay")

        self.duplicate_probability = duplicate_probability
        self.delay_probability = delay_probability
        self.max_delay_seconds = max_delay_seconds

        self.random = random.Random(seed)

        self.delayed_events = []
        self.sequence = count()

    def _schedule(
        self,
        event: dict,
        delivery_ts: int,
    ) -> None:

        heapq.heappush(
            self.delayed_events,
            (
                delivery_ts,
                next(self.sequence),
                event.copy(),
            ),
        )

    def _inject(
        self,
        event: dict,
        now: int,
    ) -> None:
        delivery_ts = now
        if self.random.random() < self.delay_probability:
            delay = self.random.randint(
                1,
                self.max_delay_seconds,
            )
            delivery_ts += delay

        self._schedule(
            event,
            delivery_ts,
        )

        if self.random.random() < self.duplicate_probability:
            duplicate_ts = self.random.randint(
                delivery_ts,
                now + self.max_delay_seconds,
            )
            self._schedule(
                event,
                duplicate_ts,
            )

    def release(self, now: int) -> list[dict]:
        events = []
        while self.delayed_events and self.delayed_events[0][0] <= now:
            _, _, event = heapq.heappop(self.delayed_events)
            events.append(event)
        return events

    def process(
        self,
        events: list[dict],
        now: int,
    ) -> list[dict]:

        for event in events:
            self._inject(event, now)

        return self.release(now)
