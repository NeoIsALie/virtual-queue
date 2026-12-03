class TestStateMachine:

    def test_machine_arrives_at_station(self, engine, state, telemetry):
        engine.process(
            state,
            telemetry(
                ts=1000,
                position=(49.1100, 142.6600),
                speed=36,
            ),
        )

        assert state.machines["T1"].status == "to_station"

        engine.process(
            state,
            telemetry(
                ts=1100,
                position=(49.1200, 142.6600),
                speed=0,
            ),
        )

        assert state.machines["T1"].status == "in_service"

    def test_machine_waits_at_occupied_station(self, engine, state, telemetry):
        engine.process(state, telemetry("T1", 1000))

        # Изолируем FSM от механизма рекомендаций.
        engine.process(
            state,
            telemetry(
                "T2",
                1001,
                position=(49.1100, 142.6600),
                speed=36,
            ),
        )

        state.machines["T2"].decided = True

        engine.process(
            state,
            telemetry("T2", 1010),
        )

        assert state.machines["T2"].status == "waiting"
        assert state.machines["T2"].arrival == 1010
        assert state.stations["S1"].owner == "T1"

    def test_waiting_machine_starts_service(self, engine, state, telemetry):
        engine.process(state, telemetry("T1", 1000))

        engine.process(
            state,
            telemetry(
                "T2",
                1001,
                position=(49.1100, 142.6600),
                speed=36,
            ),
        )

        state.machines["T2"].decided = True

        engine.process(state, telemetry("T2", 1010))
        engine.process(state, telemetry("T2", 1199))
        engine.process(state, telemetry("T2", 1200))

        station = state.stations["S1"]

        assert state.machines["T1"].status == "completed"
        assert state.machines["T2"].status == "in_service"

        assert station.owner == "T2"
        assert station.start == 1200
        assert station.free == 1400

    def test_full_trip(self, engine, state, telemetry, config):
        engine.process(state, telemetry(ts=1000))

        machine = state.machines["T1"]

        assert machine.status == "in_service"

        engine.process(state, telemetry(ts=1200))

        assert machine.status == "completed"

        engine.process(
            state,
            telemetry(
                ts=1203,
                position=(49.1250, 142.6600),
                speed=36,
            ),
        )

        assert machine.status == "to_unloading"

        engine.process(
            state,
            telemetry(
                ts=1500,
                position=config["unload"],
                speed=0,
            ),
        )

        assert machine.status == "at_unloading"

        engine.process(
            state,
            telemetry(
                ts=1503,
                position=(49.1490, 142.6600),
                speed=36,
            ),
        )

        assert machine.status == "to_station"
        assert machine.target == machine.home
        assert machine.trip == 1
        assert machine.decided is False
