import pytest

from vq.domain.engines import ProcessingEngine


@pytest.fixture
def config():
    return {
        "stations": {
            "S1": (49.1200, 142.6600),
            "S2": (49.1210, 142.6600),
            "S3": (49.1300, 142.6600),
            "S4": (49.1400, 142.6600),
        },
        "units": {
            "T1": "S1",
            "T2": "S1",
            "T3": "S1",
            "T4": "S2",
            "T5": "S2",
        },
        "unload": (49.1500, 142.6600),
        "speed": 10,
        "duration": 200,
        "radius": 20,
        "stop_speed": 1,
        "freshness": 30,
        "horizon": 1800,
        "decision_radius": 500,
        "min_gain": 60,
    }


@pytest.fixture
def engine(config):
    return ProcessingEngine(config)


@pytest.fixture
def state(engine):
    return engine.initial()


@pytest.fixture
def telemetry():
    def create(
        unit_uuid: str = "T1",
        ts: int = 1000,
        position: tuple = (49.1200, 142.6600),
        speed: float = 0.0,
    ) -> dict:
        return {
            "unit_uuid": unit_uuid,
            "ts": ts,
            "lat": position[0],
            "lon": position[1],
            "speed_kmh": speed,
        }

    return create
