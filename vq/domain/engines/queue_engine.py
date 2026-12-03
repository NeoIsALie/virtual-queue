from math import ceil

from vq.domain.domain_context import DomainContext
from vq.domain.utils import distance


class QueueEngine(DomainContext):

    def eta(self, s, m, k):
        if m.status == "waiting" and m.target == k and m.arrival is not None:
            return m.arrival

        d = distance(
            m.pos,
            self.c["stations"][k],
        )

        if m.status in ("to_unloading", "at_unloading"):
            d = distance(m.pos, self.c["unload"]) + distance(
                self.c["unload"],
                self.c["stations"][k],
            )

        return s.now + ceil(d / self.c["speed"])

    def queue(self, s, k, exclude=None):
        st = s.stations[k]

        result = []
        free = s.now

        if st.owner and st.owner != exclude:
            result.append(
                {
                    "unit_uuid": st.owner,
                    "eta": None,
                    "service_start": st.start,
                    "free_at": st.free,
                    "wait_seconds": 0,
                }
            )

            free = st.free

        candidates = []

        for uid, m in s.machines.items():

            if (
                uid in (exclude, st.owner)
                or not self.fresh(s, m)
                or m.status in ("in_service", "completed")
            ):
                continue

            target = (
                m.home
                if m.status in ("to_unloading", "at_unloading")
                else m.target
            )

            if target != k:
                continue

            eta = self.eta(s, m, k)

            if eta <= s.now + self.c["horizon"]:
                candidates.append((eta, uid))

        for eta, uid in sorted(candidates):
            start = max(eta, free)
            free = start + self.c["duration"]

            result.append(
                {
                    "unit_uuid": uid,
                    "eta": eta,
                    "service_start": start,
                    "free_at": free,
                    "wait_seconds": start - eta,
                }
            )

        return result
