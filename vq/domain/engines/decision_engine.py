from .queue_engine import QueueEngine
from vq.domain.utils import distance, iso


class DecisionEngine(QueueEngine):
    def decide(self, s, m, uid):
        out = []

        if (
            m.status in ("to_station", "waiting")
            and not m.decided
            and distance(
                m.pos,
                self.c["stations"][m.home],
            )
            < self.c["decision_radius"]
        ):
            m.decided = True

            d = {
                "unit_uuid": uid,
                "at": iso(s.now),
                "result": "rejected",
                "reason": "stale_telemetry",
            }

            if self.fresh(s, m):
                waits = {}

                for k in s.stations:
                    eta = self.eta(s, m, k)
                    free = s.now

                    for row in self.queue(s, k, uid):
                        if row["eta"] is None or row["eta"] < eta:
                            free = row["free_at"]

                    waits[k] = max(0, free - eta)

                best = min(
                    waits,
                    key=lambda k: (
                        waits[k],
                        k != m.home,
                        distance(
                            m.pos,
                            self.c["stations"][k],
                        ),
                        k,
                    ),
                )

                gain = waits[m.home] - waits[best]

                if best != m.home and gain >= self.c["min_gain"]:
                    m.target = best
                    m.arrival = None
                    m.status = "to_station"

                    d = {
                        "unit_uuid": uid,
                        "at": iso(s.now),
                        "result": "recommended",
                        "from_station": m.home,
                        "to_station": best,
                        "gain_seconds": gain,
                    }

                else:
                    d["reason"] = "no_gain"

            out.append(
                (
                    "decision.v1",
                    uid,
                    d,
                    {"decision_id": f"{uid}:{m.trip}"},
                )
            )

        return out
