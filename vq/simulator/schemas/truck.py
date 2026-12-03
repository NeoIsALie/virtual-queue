from dataclasses import dataclass
from enum import StrEnum

Position = tuple[float, float]


class TruckStatus(StrEnum):
    TO_STATION = "to_station"
    WAITING = "waiting"
    IN_SERVICE = "in_service"
    TO_UNLOADING = "to_unloading"
    AT_UNLOADING = "at_unloading"


@dataclass
class SimulatedTruck:
    unit_uuid: str
    home_station: str
    target_station: str
    position: Position

    speed_kmh: float = 0.0
    status: TruckStatus = TruckStatus.TO_STATION

    service_started_at: int | None = None
    service_finished_at: int | None = None

    completed_trips: int = 0

    def telemetry(self, ts: int) -> dict:
        return {
            "unit_uuid": self.unit_uuid,
            "ts": ts,
            "lat": self.position[0],
            "lon": self.position[1],
            "speed_kmh": self.speed_kmh,
        }
