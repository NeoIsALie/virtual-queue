import json

from dataclasses import asdict

from vq.domain.schemas import State


class TestStateRecovery:

    def test_empty_state_serialization(self, state):
        payload = json.dumps(asdict(state))

        restored = State.restore(json.loads(payload))

        assert restored == state

    def test_occupied_station_restored(self, engine, state, telemetry):
        engine.process(state, telemetry(ts=1000))

        state.next_offset = 42

        payload = json.dumps(asdict(state))

        restored = State.restore(json.loads(payload))

        assert restored == state
        assert restored.next_offset == 42
        assert restored.stations["S1"].owner == "T1"
        assert restored.stations["S1"].free == 1200

    def test_processing_after_recovery(self, engine, state, telemetry):
        engine.process(state, telemetry(ts=1000))

        restored = State.restore(json.loads(json.dumps(asdict(state))))

        event = telemetry(ts=1200)

        original_outputs = engine.process(state, event)
        restored_outputs = engine.process(restored, event)

        assert restored == state
        assert restored_outputs == original_outputs

    def test_duplicate_after_recovery(self, engine, state, telemetry):
        event = telemetry(ts=1000)

        engine.process(state, event)

        restored = State.restore(json.loads(json.dumps(asdict(state))))

        outputs = engine.process(restored, event)

        assert outputs == []
        assert restored == state
