from vq.domain.domain_context import DomainContext


class OccupancyManager(DomainContext):

    def release(self, s, k, t):
        st = s.stations[k]
        m = s.machines[st.owner]

        m.status = "completed"

        st.owner = None
        st.start = None
        st.free = None
        st.available = t

    def expire(self, s):
        for k, st in s.stations.items():
            if st.owner and st.free <= s.now:
                self.release(s, k, st.free)

    def promote(self, s):
        for k, st in s.stations.items():

            if st.owner:
                continue

            candidates = [
                (v.arrival, u)
                for u, v in s.machines.items()
                if v.target == k
                and v.status == "waiting"
                and v.arrival is not None
                and self.fresh(s, v)
                and v.speed < self.c["stop_speed"]
                and self.near(v, k)
            ]

            if candidates:
                _, u = min(candidates)
                v = s.machines[u]

                st.owner = u
                st.start = max(st.available, v.ts)
                st.free = st.start + self.c["duration"]

                v.status = "in_service"
