from collections import deque
from dataclasses import dataclass, field

from vq.simulator.schemas.truck import Position


@dataclass
class PhysicalStation:
    station_uuid: str
    position: Position

    occupied_by: str | None = None
    busy_until: int | None = None

    queue: deque[str] = field(default_factory=deque)

    @property
    def is_free(self) -> bool:
        return self.occupied_by is None

    def enqueue(self, unit_uuid: str) -> None:
        if unit_uuid != self.occupied_by and unit_uuid not in self.queue:
            self.queue.append(unit_uuid)

    def occupy(
        self,
        unit_uuid: str,
        now: int,
        duration: int,
    ) -> None:
        if not self.is_free:
            raise RuntimeError("Station is already occupied")

        self.occupied_by = unit_uuid
        self.busy_until = now + duration

    def release(self) -> str | None:
        unit_uuid = self.occupied_by

        self.occupied_by = None
        self.busy_until = None

        return unit_uuid
