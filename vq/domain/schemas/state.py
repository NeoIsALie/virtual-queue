from dataclasses import field, dataclass

from vq.domain.schemas.machine import Machine
from vq.domain.schemas.station import Station


@dataclass
class State:
    now: int = 0
    next_offset: int = 0
    machines: dict = field(default_factory=dict)
    stations: dict = field(default_factory=dict)

    @classmethod
    def restore(cls, data):
        return cls(
            data["now"],
            data["next_offset"],
            {k: Machine(**v) for k, v in data["machines"].items()},
            {k: Station(**v) for k, v in data["stations"].items()},
        )
