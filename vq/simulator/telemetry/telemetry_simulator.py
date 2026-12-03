import json
import logging
import os
import signal
import time

from vq.simulator.clock import SimulationClock
from vq.simulator.engines.fault_injector import FaultInjector
from vq.simulator.engines.simulation_engine import SimulationEngine
from vq.simulator.telemetry.telemetry_producer import TelemetryProducer

logger = logging.getLogger(__name__)


class TelemetrySimulator:

    def __init__(
        self,
        engine: SimulationEngine,
        clock: SimulationClock,
        producer: TelemetryProducer,
        fault_injector: FaultInjector,
    ):
        self.engine = engine
        self.clock = clock
        self.producer = producer
        self.fault_injector = fault_injector

        self.running = False

        self.generated_events = 0
        self.published_events = 0

    def step(self) -> None:

        now = self.clock.now

        events = self.engine.step(now)

        self.generated_events += len(events)

        events_to_publish = self.fault_injector.process(
            events,
            now,
        )

        self.producer.publish_batch(
            events_to_publish
        )

        self.published_events += len(
            events_to_publish
        )

        if now % 60 == 0:
            self._log_statistics()

        self.clock.tick()

    def _log_statistics(self) -> None:

        completed_trips = sum(
            truck.completed_trips
            for truck in self.engine.trucks.values()
        )

        logger.info(
            "ts=%s generated=%s published=%s "
            "completed_trips=%s delayed=%s",
            self.clock.now,
            self.generated_events,
            self.published_events,
            completed_trips,
            len(self.fault_injector.delayed_events),
        )

    def run(self) -> None:

        self.running = True

        logger.info(
            "Simulator started: trucks=%s stations=%s speed=%sx",
            len(self.engine.trucks),
            len(self.engine.stations),
            self.clock.speed_factor,
        )

        try:
            while self.running:

                started = time.perf_counter()

                self.step()

                elapsed = (
                    time.perf_counter() - started
                )

                self.clock.sleep(elapsed)

        finally:
            self.producer.close()

            logger.info("Simulator stopped")

    def stop(self) -> None:
        self.running = False


def main():

    logging.basicConfig(
        level=logging.INFO,
        format=("%(asctime)s " "%(levelname)s " "%(name)s " "%(message)s"),
    )

    with open("site.json", encoding="utf-8") as file:
        config = json.load(file)

    seed = int(os.getenv("SIM_SEED", "42"))

    clock = SimulationClock(
        start_ts=int(os.getenv("SIM_START_TS", str(int(time.time())))),
        speed_factor=float(os.getenv("SIM_SPEED_FACTOR", "1")),
    )

    engine = SimulationEngine(
        config=config,
        seed=seed,
    )

    fault_injector = FaultInjector(
        duplicate_probability=float(
            os.getenv("SIM_DUPLICATE_PROBABILITY", "0.02")
        ),
        delay_probability=float(os.getenv("SIM_DELAY_PROBABILITY", "0.05")),
        max_delay_seconds=int(os.getenv("SIM_MAX_DELAY_SECONDS", "60")),
        seed=seed + 1,
    )

    producer = TelemetryProducer(
        bootstrap_servers=os.getenv(
            "KAFKA_BOOTSTRAP_SERVERS",
            "kafka:29092",
        ),
    )

    simulator = TelemetrySimulator(
        engine=engine,
        clock=clock,
        producer=producer,
        fault_injector=fault_injector,
    )

    def shutdown_handler(signum, frame):
        simulator.stop()

    signal.signal(
        signal.SIGINT,
        shutdown_handler,
    )

    signal.signal(
        signal.SIGTERM,
        shutdown_handler,
    )

    simulator.run()


if __name__ == "__main__":
    main()
