import os
import platform
from pathlib import Path

import psutil
from pydantic import BaseModel, ConfigDict, Field

DATA = Path(os.getenv("DATA_DIR", "data"))
ENGINE = os.getenv("STOCKFISH_PATH", "/usr/local/bin/stockfish")
SLOTS = max(1, int(os.getenv("MAX_CONCURRENT_ANALYSES", "1")))
UPLOAD = int(os.getenv("MAX_UPLOAD_SIZE_MB", "10")) * 1024**2
CGROUP = Path("/sys/fs/cgroup")


def read_limit(name: str) -> str:
    try:
        return (CGROUP / name).read_text().strip()
    except OSError:
        return ""


def resources() -> dict:
    cpu = (
        len(os.sched_getaffinity(0))
        if hasattr(os, "sched_getaffinity")
        else os.cpu_count() or 1
    )
    quota = read_limit("cpu.max").split()
    if quota and quota[0] != "max":
        cpu = min(cpu, max(1, int(quota[0]) // int(quota[1])))
    elif not quota:
        period = read_limit("cpu/cpu.cfs_period_us")
        legacy = read_limit("cpu/cpu.cfs_quota_us")
        if legacy.isdigit() and period.isdigit():
            cpu = min(cpu, max(1, int(legacy) // int(period)))
    ram = psutil.virtual_memory()
    cap = read_limit("memory.max") or read_limit("memory/memory.limit_in_bytes")
    total = min(ram.total, int(cap)) if cap.isdigit() else ram.total
    available = min(
        ram.available,
        total
        - int(
            read_limit("memory.current")
            or read_limit("memory/memory.usage_in_bytes")
            or 0
        ),
    )
    return {
        "cpu": cpu,
        "memory_mb": total >> 20,
        "available_mb": max(0, available >> 20),
        "arch": platform.machine(),
    }


def limits() -> dict:
    r = resources()
    return {
        "threads": max(
            1, min(16, int(os.getenv("STOCKFISH_THREADS", "2")), r["cpu"] // SLOTS)
        ),
        "hash_mb": min(
            2048,
            int(os.getenv("STOCKFISH_HASH_MB", "256")),
            (r["memory_mb"] - 200) // SLOTS - 300,
        ),
        "depth": min(40, int(os.getenv("STOCKFISH_MAX_DEPTH", "30"))),
        "seconds": min(300, int(os.getenv("STOCKFISH_MAX_ANALYSIS_SECONDS", "30"))),
        "multipv": 5,
    }


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    threads: int = Field(default=2, ge=1, le=16)
    hash_mb: int = Field(default=256, ge=32, le=2048)
    depth: int = Field(default=20, ge=10, le=40)
    multipv: int = Field(default=3, ge=1, le=5)
    seconds: int = Field(default=5, ge=1, le=300)

    def check(self):
        for key, maximum in limits().items():
            if getattr(self, key) > maximum:
                raise ValueError(f"{key} dépasse le plafond du serveur ({maximum})")
        return self


def defaults() -> Settings:
    return Settings(
        **{k: min(v, limits()[k]) for k, v in Settings().model_dump().items()}
    )
