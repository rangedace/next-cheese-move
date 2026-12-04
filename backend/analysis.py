import asyncio
import json
import time
import uuid
from collections import deque
from dataclasses import dataclass, field

import chess
import chess.engine
from fastapi import HTTPException

from . import config, store


def position(fen: str) -> chess.Board:
    if len(fen.split()) != 6:
        raise ValueError("Le FEN doit contenir six champs")
    board = chess.Board(fen)
    if not board.is_valid():
        raise ValueError(
            "Position illégale. Vérifiez les rois, le trait et les droits spéciaux."
        )
    if board.is_game_over():
        raise ValueError("Partie terminée : " + board.result())
    return board


@dataclass
class Job:
    id: str
    status: str = "running"
    lines: dict = field(default_factory=dict)
    error: str = ""
    task: asyncio.Task | None = None

    def snapshot(self):
        return {
            "id": self.id,
            "status": self.status,
            "lines": [self.lines[i] for i in sorted(self.lines)],
            "error": self.error,
        }


class AnalysisManager:
    def __init__(self):
        self.started = deque()
        self.jobs = {}
        self.idle = []
        self.version = ""
        self.benchmark = None

    async def engine(self):
        transport, engine = await chess.engine.popen_uci([config.ENGINE])
        self.version = engine.id["name"]
        return transport, engine

    @property
    def active(self):
        return sum(j.status == "running" for j in self.jobs.values())

    def start(self, board, settings, benchmark=False):
        if self.active >= config.SLOTS:
            raise HTTPException(429, "Moteur occupé. Réessayez après cette analyse.")
        now = time.monotonic()
        while self.started and self.started[0] < now - 60:
            self.started.popleft()
        if len(self.started) >= 30:
            raise HTTPException(429, "Limite de 30 démarrages par minute atteinte")
        self.started.append(now)
        if len(self.jobs) >= 80:
            for key, old in list(self.jobs.items()):
                if old.status != "running":
                    del self.jobs[key]
                    break
        job = Job(uuid.uuid4().hex)
        self.jobs[job.id] = job
        job.task = asyncio.create_task(self.run(job, board, settings, benchmark))
        return job

    async def run(self, job, board, settings, benchmark):
        transport = None
        try:
            async with asyncio.timeout(settings.seconds + 12):
                transport, engine = (
                    self.idle.pop() if self.idle else await self.engine()
                )
                await engine.configure(
                    {"Threads": settings.threads, "Hash": settings.hash_mb}
                )
                limit = chess.engine.Limit(time=settings.seconds, depth=settings.depth)
                result = await engine.analysis(
                    board, limit, multipv=settings.multipv, game=job.id
                )
                start = time.monotonic()
                line_count = min(settings.multipv, board.legal_moves.count())
                batch = {}
                with result:
                    async for info in result:
                        pv = info.get("pv")
                        if not pv or "score" not in info:
                            continue
                        score = info["score"].white()
                        rank = info.get("multipv", 1)
                        if rank == 1:
                            batch = {}
                        if info.get("lowerbound") or info.get("upperbound"):
                            continue
                        batch[rank] = {
                            "rank": rank,
                            "cp": score.score(),
                            "mate": score.mate(),
                            "san": board.variation_san(pv[:16]),
                            "move": pv[0].uci(),
                            "depth": info.get("depth", 0),
                            "nodes": info.get("nodes", 0),
                            "nps": info.get("nps", 0),
                            "seconds": round(time.monotonic() - start, 2),
                        }
                        # Stockfish streams one rank at a time and may finish
                        # with a partial iteration. Publish comparable scores
                        # together, keeping the previous complete iteration.
                        if (
                            len(batch) == line_count
                            and len({line["depth"] for line in batch.values()}) == 1
                            and len({line["move"] for line in batch.values()})
                            == line_count
                        ):
                            job.lines = batch.copy()
                self.idle.append((transport, engine))
                transport = None
            if benchmark:
                self.benchmark = job.lines.get(1)
            else:
                with store.database() as db:
                    db.execute(
                        "INSERT INTO history(id,fen,settings,result) VALUES(?,?,?,?)",
                        (
                            job.id,
                            board.fen(),
                            settings.model_dump_json(),
                            json.dumps(job.snapshot()["lines"]),
                        ),
                    )
            job.status = "done"
        except asyncio.CancelledError:
            job.status = "cancelled"
        except Exception:
            import logging

            logging.getLogger(__name__).exception("Stockfish analysis failed")
            job.status, job.error = "error", "Erreur du moteur ou délai dépassé"
        finally:
            if transport:
                transport.close()
                await engine.returncode

    async def close(self):
        tasks = [j.task for j in self.jobs.values() if j.task and not j.task.done()]
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        for transport, engine in self.idle:
            transport.close()
            await engine.returncode
        self.idle.clear()
