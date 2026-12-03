import pytest

from vq.domain.schemas import Machine


@pytest.fixture
def candidate(state):
    state.now = 1000

    machine = Machine(
        home="S1",
        target="S1",
        ts=1000,
        pos=[49.1205, 142.6600],
        status="to_station",
        decided=False,
    )

    state.machines["T1"] = machine

    return machine


@pytest.fixture
def busy_home_station(state):
    station = state.stations["S1"]

    station.owner = "T2"
    station.start = 1000
    station.free = 1200

    return station


class TestDecision:

    def test_recommendation_to_free_station(
        self,
        engine,
        state,
        candidate,
        busy_home_station,
    ):
        outputs = engine.decision_engine.decide(state, candidate, "T1")

        assert len(outputs) == 1

        topic, key, payload, headers = outputs[0]

        assert topic == "decision.v1"
        assert key == "T1"

        assert payload["result"] == "recommended"
        assert payload["from_station"] == "S1"
        assert payload["to_station"] == "S2"
        assert payload["gain_seconds"] >= 60

        assert candidate.target == "S2"
        assert candidate.home == "S1"
        assert candidate.decided is True

    def test_home_station_preferred_when_waits_equal(
        self, engine, state, candidate
    ):
        outputs = engine.decision_engine.decide(state, candidate, "T1")

        payload = outputs[0][2]

        assert payload["result"] == "rejected"
        assert payload["reason"] == "no_gain"
        assert candidate.target == "S1"

    @pytest.mark.parametrize(
        "gain, expected_result, expected_station",
        [
            (0, "rejected", "S1"),
            (30, "rejected", "S1"),
            (59, "rejected", "S1"),
            (60, "recommended", "S2"),
            (61, "recommended", "S2"),
            (100, "recommended", "S2"),
        ],
    )
    def test_minimum_gain(
        self,
        engine,
        state,
        candidate,
        busy_home_station,
        gain,
        expected_result,
        expected_station,
    ):
        eta = engine.decision_engine.eta(state, candidate, "S1")

        busy_home_station.free = eta + gain
        busy_home_station.start = busy_home_station.free - 200

        outputs = engine.decision_engine.decide(state, candidate, "T1")

        payload = outputs[0][2]

        assert payload["result"] == expected_result
        assert candidate.target == expected_station

    def test_stale_telemetry_rejected(
        self,
        engine,
        state,
        candidate,
        busy_home_station,
    ):
        candidate.ts = 969

        outputs = engine.decision_engine.decide(state, candidate, "T1")

        payload = outputs[0][2]

        assert payload["result"] == "rejected"
        assert payload["reason"] == "stale_telemetry"
        assert candidate.target == "S1"

    def test_outside_decision_radius(self, engine, state, candidate):
        candidate.pos = [49.1400, 142.6600]

        outputs = engine.decision_engine.decide(state, candidate, "T1")

        assert outputs == []
        assert candidate.decided is False

    def test_recommendation_only_once_per_trip(
        self,
        engine,
        state,
        candidate,
        busy_home_station,
    ):
        first = engine.decision_engine.decide(state, candidate, "T1")

        second = engine.decision_engine.decide(state, candidate, "T1")

        assert len(first) == 1
        assert second == []

    def test_recommendation_does_not_change_home_station(
        self,
        engine,
        state,
        candidate,
        busy_home_station,
    ):
        engine.decision_engine.decide(state, candidate, "T1")

        assert candidate.home == "S1"
        assert candidate.target == "S2"

    @pytest.mark.parametrize(
        "status",
        [
            "in_service",
            "completed",
            "to_unloading",
            "at_unloading",
        ],
    )
    def test_recommendation_for_invalid_status(
        self, engine, state, candidate, status
    ):
        candidate.status = status

        outputs = engine.decision_engine.decide(state, candidate, "T1")

        assert outputs == []
        assert candidate.decided is False

    def test_decision_id(
        self,
        engine,
        state,
        candidate,
        busy_home_station,
    ):
        candidate.trip = 3

        outputs = engine.decision_engine.decide(state, candidate, "T1")

        headers = outputs[0][3]

        assert headers["decision_id"] == "T1:3"
