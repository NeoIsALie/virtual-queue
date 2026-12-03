from dataclasses import dataclass


@dataclass
class Station:
    owner: str | None = None
    start: int | None = None
    free: int | None = None
    published: list | None = None
    available: int = 0
