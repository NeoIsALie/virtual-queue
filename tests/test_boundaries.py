import pytest

from vq.domain.schemas import Machine


class TestBoundaries:

    @pytest.mark.parametrize(
        "age, expected",
        [
            (0, True),
            (29, True),
            (30, True),
            (31, False),
            (60, False),
        ],
    )
    def test_telemetry_freshness(self, engine, state, age, expected):
        state.now = 1000

        machine = Machine(
            home="S1",
            target="S1",
            ts=1000 - age,
        )

        assert engine.fresh(state, machine) is expected

    @pytest.mark.parametrize(
        "speed, expected_owner",
        [
            (0, "T1"),
            (0.5, "T1"),
            (0.99, "T1"),
            (1, None),
            (1.01, None),
            (36, None),
        ],
    )
    def test_stationary_speed_threshold(
        self,
        engine,
        state,
        telemetry,
        speed,
        expected_owner,
    ):
        engine.process(
            state,
            telemetry(speed=speed),
        )

        assert state.stations["S1"].owner == expected_owner

    @pytest.mark.parametrize(
        "eta_offset, expected_length",
        [
            (1799, 1),
            (1800, 1),
            (1801, 0),
        ],
    )
    def test_prediction_horizon(
        self,
        engine,
        state,
        monkeypatch,
        eta_offset,
        expected_length,
    ):
        state.now = 1000

        state.machines["T1"] = Machine(
            home="S1",
            target="S1",
            ts=1000,
            pos=[49.1210, 142.6600],
        )

        monkeypatch.setattr(
            engine.queue_engine,
            "eta",
            lambda s, m, k: s.now + eta_offset,
        )

        queue = engine.queue_engine.queue(state, "S1")

        assert len(queue) == expected_length
