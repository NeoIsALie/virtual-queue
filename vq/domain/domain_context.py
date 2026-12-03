from math import isfinite

from .utils import distance
from vq.domain.schemas.state import State
from vq.domain.schemas.station import Station


class DomainContext:

    def __init__(self, cfg):
        self.c = cfg

    def initial(self):
        return State(stations={k: Station() for k in self.c["stations"]})

    def validate(self, e):
        if (
            e["unit_uuid"] not in self.c["units"]
            or type(e["ts"]) is not int
            or not 0 <= e["ts"] <= 253402300000
        ):
            raise ValueError("invalid unit or timestamp")

        for k, lo, hi in [
            ("lat", -90, 90),
            ("lon", -180, 180),
            ("speed_kmh", 0, 1000),
        ]:
            if (
                not isinstance(e[k], (int, float))
                or not isfinite(e[k])
                or not lo <= e[k] <= hi
            ):
                raise ValueError(k)

    def fresh(self, s, m):
        return s.now - m.ts <= self.c["freshness"]

    def near(self, m, k):
        return distance(m.pos, self.c["stations"][k]) < self.c["radius"]
