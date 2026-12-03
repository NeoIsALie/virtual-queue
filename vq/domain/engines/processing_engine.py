from vq.domain.engines.decision_engine import DecisionEngine
from vq.domain.domain_context import DomainContext
from vq.domain.manager import OccupancyManager
from .queue_engine import QueueEngine
from vq.domain.schemas.machine import Machine
from vq.domain.state_machine import StateMachine
from vq.domain.utils import iso


class ProcessingEngine(DomainContext):

    def __init__(self, cfg: dict):
        super().__init__(cfg)

        self.occupancy = OccupancyManager(cfg)
        self.state_machine = StateMachine(cfg, self.occupancy)
        self.queue_engine = QueueEngine(cfg)
        self.decision_engine = DecisionEngine(cfg)

    def process(self, s, e):
        self.validate(e)

        uid = e["unit_uuid"]
        ts = e["ts"]

        m = s.machines.get(uid)

        if m and ts <= m.ts:
            return []

        s.now = max(s.now, ts)

        self.occupancy.expire(s)

        if m is None:
            home = self.c["units"][uid]

            m = s.machines[uid] = Machine(
                home=home,
                target=home,
            )

        self.state_machine.update_machine(s, m, uid, ts, e)

        self.occupancy.promote(s)

        out = self.decision_engine.decide(s, m, uid)

        for k, st in s.stations.items():
            q = self.queue_engine.queue(s, k)

            if q != st.published:
                st.published = q

                payload = [
                    {
                        **r,
                        **{
                            f: iso(r[f])
                            for f in (
                                "eta",
                                "service_start",
                                "free_at",
                            )
                        },
                    }
                    for r in q
                ]

                out.append(
                    (
                        "queue.v1",
                        k,
                        {
                            "station_uuid": k,
                            "at": iso(s.now),
                            "queue": payload,
                        },
                        {},
                    )
                )

        return out


Engine = ProcessingEngine
