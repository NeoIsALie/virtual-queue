from copy import deepcopy

import pytest


class TestEventOrder:

    def test_duplicate_event_ignored(self, engine, state, telemetry):
        event = telemetry(ts=1000)

        engine.process(state, event)

        snapshot = deepcopy(state)

        outputs = engine.process(state, event)

        assert outputs == []
        assert state == snapshot

    def test_duplicate_does_not_extend_service(self, engine, state, telemetry):
        event = telemetry(ts=1000)

        engine.process(state, event)

        for _ in range(10):
            engine.process(state, event)

        station = state.stations["S1"]

        assert station.start == 1000
        assert station.free == 1200
        assert station.owner == "T1"

    def test_duplicate_with_different_payload(self, engine, state, telemetry):
        engine.process(
            state,
            telemetry(ts=1000),
        )

        snapshot = deepcopy(state)

        outputs = engine.process(
            state,
            telemetry(
                ts=1000,
                position=(49.1300, 142.6600),
                speed=36,
            ),
        )

        assert outputs == []
        assert state == snapshot

    @pytest.mark.parametrize(
        "late_ts",
        [999, 990, 970, 940],
    )
    def test_out_of_order_event_ignored(
        self, engine, state, telemetry, late_ts
    ):
        engine.process(
            state,
            telemetry(ts=1000),
        )

        snapshot = deepcopy(state)

        outputs = engine.process(
            state,
            telemetry(
                ts=late_ts,
                position=(49.1300, 142.6600),
                speed=36,
            ),
        )

        assert outputs == []
        assert state == snapshot

    def test_new_event_updates_machine(self, engine, state, telemetry):
        engine.process(
            state,
            telemetry(ts=1000),
        )

        engine.process(
            state,
            telemetry(
                ts=1001,
                position=(49.1250, 142.6600),
                speed=36,
            ),
        )

        machine = state.machines["T1"]

        assert machine.ts == 1001
        assert machine.pos == [49.1250, 142.6600]
        assert machine.speed == 36

    def test_same_timestamp_for_different_machines(
        self, engine, state, telemetry
    ):
        engine.process(state, telemetry("T1", 1000))
        engine.process(state, telemetry("T2", 1000))

        assert len(state.machines) == 2
        assert state.machines["T1"].ts == 1000
        assert state.machines["T2"].ts == 1000

    def test_global_event_time_is_monotonic(self, engine, state, telemetry):
        engine.process(state, telemetry("T1", 1000))

        engine.process(
            state,
            telemetry(
                "T4",
                1100,
                position=(49.1210, 142.6600),
            ),
        )

        engine.process(state, telemetry("T2", 1080))

        assert state.now == 1100

    def test_late_event_from_another_machine_accepted(
        self, engine, state, telemetry
    ):
        engine.process(state, telemetry("T1", 1000))

        engine.process(
            state,
            telemetry(
                "T4",
                1020,
                position=(49.1210, 142.6600),
            ),
        )

        engine.process(state, telemetry("T2", 1010))

        assert "T2" in state.machines
        assert state.machines["T2"].ts == 1010
        assert state.now == 1020

    def test_outdated_event_does_not_release_station(
        self, engine, state, telemetry
    ):
        engine.process(state, telemetry(ts=1000))

        engine.process(
            state,
            telemetry(
                ts=990,
                position=(49.1300, 142.6600),
                speed=36,
            ),
        )

        assert state.stations["S1"].owner == "T1"
        assert state.machines["T1"].status == "in_service"

    def test_replay_is_deterministic(self, engine, telemetry):
        events = [
            telemetry("T1", 1000),
            telemetry("T2", 1001),
            telemetry("T1", 1000),
            telemetry("T2", 999),
            telemetry("T1", 1100),
            telemetry("T2", 1101),
            telemetry("T2", 1200),
        ]

        first_state = engine.initial()
        second_state = engine.initial()

        first_outputs = []
        second_outputs = []

        for event in events:
            first_outputs.extend(engine.process(first_state, event))

        for event in events:
            second_outputs.extend(engine.process(second_state, event))

        assert first_state == second_state
        assert first_outputs == second_outputs
