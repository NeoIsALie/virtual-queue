from dataclasses import dataclass, field


@dataclass
class Machine:
    home: str
    target: str
    ts: int = -1
    pos: list = field(default_factory=list)
    speed: float = 0
    status: str = "to_station"
    arrival: int | None = None
    trip: int = 0
    decided: bool = False
