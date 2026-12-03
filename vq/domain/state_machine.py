from vq.domain.domain_context import DomainContext
from .manager import OccupancyManager
from .utils import distance


class StateMachine(DomainContext):

    def __init__(
        self,
        cfg: dict,
        occupancy: OccupancyManager,
    ):
        super().__init__(cfg)
        self.occupancy = occupancy

    def update_machine(self, s, m, uid, ts, e):
        m.ts = ts
        m.pos = [e["lat"], e["lon"]]
        m.speed = e["speed_kmh"]

        k = m.target
        st = s.stations[k]
        near = self.near(m, k)

        if m.status in ("in_service", "completed") and not near:
            if st.owner == uid:
                self.occupancy.release(s, k, max(st.start, ts))

            m.status = "to_unloading"
            m.arrival = None

        elif (
            m.status == "to_unloading"
            and distance(m.pos, self.c["unload"]) < self.c["radius"]
        ):
            m.status = "at_unloading"

        elif (
            m.status == "at_unloading"
            and distance(m.pos, self.c["unload"]) >= self.c["radius"]
        ):
            m.status = "to_station"
            m.target = m.home
            m.trip += 1
            m.decided = False
            m.arrival = None

            k = m.target
            st = s.stations[k]
            near = self.near(m, k)

        if m.status in ("to_station", "waiting"):

            if near and m.arrival is None:
                m.arrival = ts

            if not near:
                m.arrival = None
                m.status = "to_station"

            elif m.speed < self.c["stop_speed"] or st.owner:
                m.status = "waiting"
