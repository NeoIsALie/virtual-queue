from vq.domain.utils import distance
from vq.simulator.schemas.truck import SimulatedTruck, Position


class MovementEngine:
    def __init__(self, speed_mps: float = 10.0):
        if speed_mps <= 0:
            raise ValueError("Speed must be positive")

        self.speed_mps = speed_mps

    def move(
        self,
        truck: SimulatedTruck,
        destination: Position,
        dt: float = 1.0,
    ) -> bool:

        remaining = distance(
            truck.position,
            destination,
        )

        if remaining == 0:
            truck.speed_kmh = 0.0
            return True

        step = self.speed_mps * dt

        if remaining <= step:
            truck.position = destination
            truck.speed_kmh = 0.0

            return True

        ratio = step / remaining

        lat, lon = truck.position
        target_lat, target_lon = destination

        truck.position = (
            lat + (target_lat - lat) * ratio,
            lon + (target_lon - lon) * ratio,
        )

        truck.speed_kmh = self.speed_mps * 3.6

        return False
