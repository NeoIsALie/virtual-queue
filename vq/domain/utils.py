from math import radians, sin, cos, asin, sqrt
from datetime import datetime, timezone


def distance(a, b):
    x, y = map(radians, a)
    u, v = map(radians, b)
    return (
        6371000
        * 2
        * asin(
            min(
                1,
                sqrt(
                    sin((u - x) / 2) ** 2
                    + cos(x) * cos(u) * sin((v - y) / 2) ** 2
                ),
            )
        )
    )


def iso(t):
    return (
        datetime.fromtimestamp(t, timezone.utc)
        .isoformat()
        .replace("+00:00", "Z")
        if t is not None
        else None
    )
