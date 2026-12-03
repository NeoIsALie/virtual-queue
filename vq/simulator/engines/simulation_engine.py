import logging
import random

from vq.simulator.engines.movement_engine import MovementEngine
from vq.simulator.schemas.station import PhysicalStation
from vq.simulator.schemas.truck import SimulatedTruck, Position, TruckStatus

logger = logging.getLogger(__name__)


class SimulationEngine:

    def __init__(
        self,
        config: dict,
        seed: int = 42,
    ):
        self.config = config
        self.random = random.Random(seed)

        self.movement = MovementEngine(
            speed_mps=config["speed"],
        )

        self.service_duration = config["duration"]

        self.unloading_position = tuple(config["unload"])

        self.stations = self._create_stations()
        self.trucks = self._create_trucks()

    def _create_stations(
        self,
    ) -> dict[str, PhysicalStation]:

        return {
            station_uuid: PhysicalStation(
                station_uuid=station_uuid,
                position=tuple(position),
            )
            for station_uuid, position in self.config["stations"].items()
        }

    def _create_trucks(
        self,
    ) -> dict[str, SimulatedTruck]:

        trucks = {}

        for unit_uuid, home_station in sorted(self.config["units"].items()):
            station = self.stations[home_station]

            position = self._random_position(station.position)

            trucks[unit_uuid] = SimulatedTruck(
                unit_uuid=unit_uuid,
                home_station=home_station,
                target_station=home_station,
                position=position,
            )

        return trucks

    def _random_position(
        self,
        center: Position,
    ) -> Position:

        lat, lon = center

        return (
            lat + self.random.uniform(-0.02, 0.02),
            lon + self.random.uniform(-0.02, 0.02),
        )

    def _move_to_station(
        self,
        truck: SimulatedTruck,
    ) -> None:

        station = self.stations[truck.target_station]

        arrived = self.movement.move(
            truck,
            station.position,
        )

        if arrived:
            truck.status = TruckStatus.WAITING

            station.enqueue(truck.unit_uuid)

    def _move_to_unloading(
        self,
        truck: SimulatedTruck,
    ) -> None:

        arrived = self.movement.move(
            truck,
            self.unloading_position,
        )

        if arrived:
            truck.status = TruckStatus.AT_UNLOADING

    def _finish_unloading(
        self,
        truck: SimulatedTruck,
    ) -> None:

        truck.target_station = truck.home_station
        truck.status = TruckStatus.TO_STATION

        truck.completed_trips += 1

        truck.service_started_at = None
        truck.service_finished_at = None

    def _update_truck(
        self,
        truck: SimulatedTruck,
    ) -> None:

        match truck.status:

            case TruckStatus.TO_STATION:
                self._move_to_station(truck)

            case TruckStatus.WAITING:
                truck.speed_kmh = 0.0

            case TruckStatus.IN_SERVICE:
                truck.speed_kmh = 0.0

            case TruckStatus.TO_UNLOADING:
                self._move_to_unloading(truck)

            case TruckStatus.AT_UNLOADING:
                self._finish_unloading(truck)
                self._move_to_station(truck)

    def _release_stations(
        self,
        now: int,
    ) -> None:

        for station in self.stations.values():

            if station.is_free:
                continue

            if station.busy_until > now:
                continue

            unit_uuid = station.release()

            truck = self.trucks[unit_uuid]

            truck.status = TruckStatus.TO_UNLOADING
            truck.service_finished_at = now

            logger.debug(
                "Service completed: truck=%s station=%s",
                unit_uuid,
                station.station_uuid,
            )

    def _start_service(
        self,
        now: int,
    ) -> None:

        for station in self.stations.values():

            if not station.is_free:
                continue

            if not station.queue:
                continue

            unit_uuid = station.queue.popleft()

            truck = self.trucks[unit_uuid]

            station.occupy(
                unit_uuid=unit_uuid,
                now=now,
                duration=self.service_duration,
            )

            truck.status = TruckStatus.IN_SERVICE
            truck.service_started_at = now
            truck.speed_kmh = 0.0

            logger.debug(
                "Service started: truck=%s station=%s",
                unit_uuid,
                station.station_uuid,
            )

    def step(self, now: int) -> list[dict]:

        self._release_stations(now)

        for truck in self.trucks.values():
            self._update_truck(truck)

        self._start_service(now)

        return [truck.telemetry(now) for truck in self.trucks.values()]
