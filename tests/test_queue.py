from vq.domain.schemas import Machine


class TestQueue:

    def test_empty_queue(self, engine, state):
        assert engine.queue_engine.queue(state, "S1") == []

    def test_single_machine(self, engine, state):
        state.now = 1000

        state.machines["T1"] = Machine(
            home="S1",
            target="S1",
            ts=1000,
            pos=[49.1200, 142.6600],
            status="waiting",
            arrival=1000,
        )

        queue = engine.queue_engine.queue(state, "S1")

        assert len(queue) == 1
        assert queue[0]["unit_uuid"] == "T1"
        assert queue[0]["eta"] == 1000
        assert queue[0]["service_start"] == 1000
        assert queue[0]["free_at"] == 1200
        assert queue[0]["wait_seconds"] == 0

    def test_queue_order_by_arrival(self, engine, state):
        state.now = 1020

        for uid, arrival in [
            ("T3", 1020),
            ("T1", 1000),
            ("T2", 1010),
        ]:
            state.machines[uid] = Machine(
                home="S1",
                target="S1",
                ts=1020,
                pos=[49.1200, 142.6600],
                status="waiting",
                arrival=arrival,
            )

        queue = engine.queue_engine.queue(state, "S1")

        assert [row["unit_uuid"] for row in queue] == ["T1", "T2", "T3"]

    def test_queue_service_intervals(self, engine, state):
        state.now = 1000

        for uid in ["T1", "T2", "T3"]:
            state.machines[uid] = Machine(
                home="S1",
                target="S1",
                ts=1000,
                pos=[49.1200, 142.6600],
                status="waiting",
                arrival=1000,
            )

        queue = engine.queue_engine.queue(state, "S1")

        assert [row["service_start"] for row in queue] == [1000, 1200, 1400]

        assert [row["free_at"] for row in queue] == [1200, 1400, 1600]

        assert [row["wait_seconds"] for row in queue] == [0, 200, 400]

    def test_occupied_station_queue(self, engine, state):
        state.now = 1050

        station = state.stations["S1"]
        station.owner = "T1"
        station.start = 1000
        station.free = 1200

        state.machines["T2"] = Machine(
            home="S1",
            target="S1",
            ts=1050,
            pos=[49.1200, 142.6600],
            status="waiting",
            arrival=1050,
        )

        queue = engine.queue_engine.queue(state, "S1")

        assert len(queue) == 2

        assert queue[0]["unit_uuid"] == "T1"
        assert queue[0]["free_at"] == 1200

        assert queue[1]["unit_uuid"] == "T2"
        assert queue[1]["service_start"] == 1200
        assert queue[1]["free_at"] == 1400
        assert queue[1]["wait_seconds"] == 150

    def test_queue_order_by_eta(self, engine, state):
        state.now = 1000

        for uid, position in [
            ("T1", [49.1250, 142.6600]),
            ("T2", [49.1210, 142.6600]),
            ("T3", [49.1230, 142.6600]),
        ]:
            state.machines[uid] = Machine(
                home="S1",
                target="S1",
                ts=1000,
                pos=position,
                status="to_station",
            )

        queue = engine.queue_engine.queue(state, "S1")

        assert [row["unit_uuid"] for row in queue] == ["T2", "T3", "T1"]

    def test_equal_eta_order_is_deterministic(self, engine, state):
        state.now = 1000

        for uid in ["T3", "T2", "T1"]:
            state.machines[uid] = Machine(
                home="S1",
                target="S1",
                ts=1000,
                pos=[49.1210, 142.6600],
                status="to_station",
            )

        queue = engine.queue_engine.queue(state, "S1")

        assert [row["unit_uuid"] for row in queue] == ["T1", "T2", "T3"]

    def test_other_station_machine_excluded(self, engine, state):
        state.now = 1000

        state.machines["T4"] = Machine(
            home="S2",
            target="S2",
            ts=1000,
            pos=[49.1200, 142.6600],
        )

        assert engine.queue_engine.queue(state, "S1") == []

    def test_stale_machine_excluded(self, engine, state):
        state.now = 1100

        state.machines["T1"] = Machine(
            home="S1",
            target="S1",
            ts=1069,
            pos=[49.1200, 142.6600],
        )

        assert engine.queue_engine.queue(state, "S1") == []

    def test_machine_outside_horizon_excluded(self, engine, state):
        state.now = 1000

        state.machines["T1"] = Machine(
            home="S1",
            target="S1",
            ts=1000,
            pos=[50.1200, 142.6600],
        )

        assert engine.queue_engine.queue(state, "S1") == []

    def test_exclude_candidate_from_queue(self, engine, state):
        state.now = 1000

        state.machines["T1"] = Machine(
            home="S1",
            target="S1",
            ts=1000,
            pos=[49.1210, 142.6600],
        )

        queue = engine.queue_engine.queue(
            state,
            "S1",
            exclude="T1",
        )

        assert queue == []
