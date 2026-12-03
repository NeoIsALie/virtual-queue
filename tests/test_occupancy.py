import pytest


class TestStationOccupancy:

    def test_station_occupied(self, engine, state, telemetry):
        engine.process(state, telemetry())

        station = state.stations["S1"]
        machine = state.machines["T1"]

        assert station.owner == "T1"
        assert station.start == 1000
        assert station.free == 1200
        assert machine.status == "in_service"

    def test_moving_machine_does_not_occupy_station(
        self, engine, state, telemetry
    ):
        engine.process(
            state,
            telemetry(speed=36),
        )

        assert state.stations["S1"].owner is None

    def test_machine_outside_station_radius(self, engine, state, telemetry):
        engine.process(
            state,
            telemetry(position=(49.1250, 142.6600)),
        )

        assert state.stations["S1"].owner is None

    def test_station_cannot_have_two_owners(self, engine, state, telemetry):
        engine.process(state, telemetry("T1", 1000))
        engine.process(state, telemetry("T2", 1001))

        assert state.stations["S1"].owner == "T1"

        owners = [
            machine
            for machine in state.machines.values()
            if machine.target == "S1" and machine.status == "in_service"
        ]

        assert len(owners) == 1

    @pytest.mark.parametrize(
        "ts, expected_owner, expected_status",
        [
            (1199, "T1", "in_service"),
            (1200, None, "completed"),
            (1201, None, "completed"),
        ],
    )
    def test_service_duration(
        self,
        engine,
        state,
        telemetry,
        ts,
        expected_owner,
        expected_status,
    ):
        engine.process(state, telemetry(ts=1000))
        engine.process(state, telemetry(ts=ts))

        assert state.stations["S1"].owner == expected_owner
        assert state.machines["T1"].status == expected_status

    def test_station_released_when_machine_leaves(
        self, engine, state, telemetry
    ):
        engine.process(state, telemetry(ts=1000))

        engine.process(
            state,
            telemetry(
                ts=1050,
                position=(49.1250, 142.6600),
                speed=36,
            ),
        )

        station = state.stations["S1"]

        assert station.owner is None
        assert station.start is None
        assert station.free is None
        assert state.machines["T1"].status == "to_unloading"

    def test_station_released_by_global_event_time(
        self, engine, state, telemetry
    ):
        engine.process(state, telemetry("T1", 1000))

        engine.process(
            state,
            telemetry(
                "T4",
                1200,
                position=(49.1210, 142.6600),
            ),
        )

        assert state.now == 1200
        assert state.stations["S1"].owner is None
        assert state.machines["T1"].status == "completed"
        assert state.stations["S2"].owner == "T4"

    def test_completed_machine_does_not_occupy_again(
        self, engine, state, telemetry
    ):
        engine.process(state, telemetry(ts=1000))
        engine.process(state, telemetry(ts=1200))
        engine.process(state, telemetry(ts=1201))

        assert state.stations["S1"].owner is None
        assert state.machines["T1"].status == "completed"
