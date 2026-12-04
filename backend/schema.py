from typing import Literal

from pydantic import BaseModel

from .config import Settings


class JobId(BaseModel):
    id: str


class Profile(JobId):
    name: str


class Recognized(BaseModel):
    placement: str
    orientation: Literal["white", "black"]
    confidence: float


class Variation(BaseModel):
    rank: int
    cp: int | None
    mate: int | None
    san: str
    move: str
    depth: int
    nodes: int
    nps: int
    seconds: float


class Snapshot(JobId):
    status: Literal["running", "done", "cancelled", "error"]
    lines: list[Variation]
    error: str


class Entry(JobId):
    created: str
    fen: str
    settings: Settings
    result: list[Variation]


class System(BaseModel):
    cpu: int
    memory_mb: int
    available_mb: int
    arch: str
    limits: Settings
    stockfish: str
    active: int
    status: str
    benchmark: Variation | None
