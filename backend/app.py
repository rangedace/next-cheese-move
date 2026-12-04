import asyncio
import json
import sys
from contextlib import asynccontextmanager
from typing import Literal

import chess
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from . import config, schema, store
from .analysis import AnalysisManager, position

manager = AnalysisManager()
vision_lock = asyncio.Lock()


@asynccontextmanager
async def lifespan(app):
    store.init()
    config.defaults()
    manager.idle.append(await asyncio.wait_for(manager.engine(), 15))
    try:
        yield
    finally:
        await manager.close()


app = FastAPI(
    title="ChessVision",
    version="1.0",
    lifespan=lifespan,
    openapi_url="/api/openapi.json",
)


class Analysis(BaseModel):
    fen: str = Field(max_length=128)
    settings: config.Settings


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/system", response_model=schema.System)
def system():
    return dict(
        **config.resources(),
        limits=config.limits(),
        active=manager.active,
        stockfish=manager.version,
        benchmark=manager.benchmark,
        status="ok",
    )


@app.post("/api/system/benchmark", status_code=202, response_model=schema.JobId)
async def benchmark():
    settings = config.defaults()
    settings.multipv = 1
    settings.seconds = min(3, settings.seconds)
    return {"id": manager.start(chess.Board(), settings, True).id}


@app.get("/api/settings")
def settings() -> config.Settings:
    return store.settings()


@app.put("/api/settings")
def save_settings(settings: config.Settings) -> config.Settings:
    try:
        settings.check()
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    with store.database() as db:
        db.execute(
            "INSERT OR REPLACE INTO settings VALUES(1,?)", (settings.model_dump_json(),)
        )
    return settings


@app.post("/api/analyze", status_code=202, response_model=schema.JobId)
async def analyze(data: Analysis):
    try:
        job = manager.start(position(data.fen), data.settings.check())
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {"id": job.id}


def find_job(key):
    if key not in manager.jobs:
        raise HTTPException(404, "Analyse introuvable")
    return manager.jobs[key]


@app.get("/api/analyze/{key}/stream")
async def stream(key: str):
    job = find_job(key)

    async def events():
        while True:
            yield "data: " + json.dumps(job.snapshot()) + "\n\n"
            if job.status != "running":
                break
            await asyncio.sleep(0.2)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store, no-transform", "X-Accel-Buffering": "no"},
    )


@app.delete("/api/analyze/{key}", response_model=schema.Snapshot)
async def cancel(key: str):
    job = find_job(key)
    if job.status == "running":
        job.task.cancel()
        await asyncio.gather(job.task, return_exceptions=True)
        job.status = "cancelled"
    return job.snapshot()


@app.get("/api/history", response_model=list[schema.Entry])
def history(offset: int = Query(0, ge=0)):
    with store.database() as db:
        rows = db.execute(
            "SELECT * FROM history ORDER BY rowid DESC LIMIT 50 OFFSET ?", (offset,)
        )
        return [
            dict(
                dict(row),
                settings=json.loads(row["settings"]),
                result=json.loads(row["result"]),
            )
            for row in rows
        ]


def remove(table, key):
    with store.database() as db:
        if not db.execute(f"DELETE FROM {table} WHERE id=?", (key,)).rowcount:
            raise HTTPException(404, "Élément introuvable")
    return {"deleted": key}


@app.delete("/api/history/{key}")
def delete_history(key: str):
    return remove("history", key)


@app.get("/api/templates", response_model=list[schema.Profile])
def profiles():
    with store.database() as db:
        return [{"id": "default", "name": "Lichess · cburnett"}] + [
            dict(r) for r in db.execute("SELECT id,name FROM profiles ORDER BY rowid")
        ]


@app.delete("/api/templates/{key}")
def delete_profile(key: str):
    return remove("profiles", key)


async def image_job(request, mode, profile, name, orientation, crop):
    if vision_lock.locked():
        raise HTTPException(429, "Reconnaissance occupée")
    async with vision_lock:
        proc = None
        try:
            async with asyncio.timeout(25):
                raw = bytearray()
                async for chunk in request.stream():
                    if len(raw) + len(chunk) > config.UPLOAD:
                        raise HTTPException(413, "Image trop volumineuse")
                    raw.extend(chunk)
                proc = await asyncio.create_subprocess_exec(
                    sys.executable,
                    "-m",
                    "backend.vision",
                    mode,
                    profile,
                    name,
                    orientation,
                    crop,
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE,
                )
                output, _ = await proc.communicate(bytes(raw))
                if proc.returncode:
                    raise HTTPException(422, "Image illisible")
                result = json.loads(output)
                if "error" in result:
                    raise HTTPException(422, result["error"])
                return result
        except TimeoutError as exc:
            raise HTTPException(408, "Délai de reconnaissance dépassé") from exc
        finally:
            if proc and proc.returncode is None:
                proc.kill()
                await proc.wait()


Orientation = Literal["auto", "white", "black"]


@app.post("/api/recognize", response_model=schema.Recognized)
async def recognize(
    request: Request,
    profile: str = Query("default", max_length=64),
    orientation: Orientation = "auto",
    crop: str = Query("", max_length=40),
):
    """Corps binaire PNG, JPEG ou WebP. crop optionnel en pixels x,y,côté."""
    return await image_job(request, "recognize", profile, "", orientation, crop)


@app.post("/api/calibrate", status_code=201, response_model=schema.Profile)
async def calibrate(
    request: Request,
    name: str = Query(min_length=1, max_length=64),
    orientation: Orientation = "auto",
    crop: str = Query("", max_length=40),
):
    """Envoyer une image de la position initiale pour ajouter un profil."""
    return await image_job(request, "calibrate", "", name, orientation, crop)
