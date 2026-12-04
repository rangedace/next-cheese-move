"""Exercise the published frontend, same-origin API, SSE and persistent history."""

import json
import sys
import urllib.request

base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:3000"


def request(path, data=None, method=None):
    raw = json.dumps(data).encode() if data is not None else None
    return urllib.request.urlopen(
        urllib.request.Request(
            base + path,
            raw,
            method=method,
            headers={"Content-Type": "application/json"},
        ),
        timeout=30,
    )


assert b"ChessVision" in request("/").read()
settings = json.load(request("/api/settings"))
settings.update(seconds=1, hash_mb=32, threads=1)
fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
key = json.load(request("/api/analyze", {"fen": fen, "settings": settings}))["id"]
events = [
    json.loads(line[6:])
    for line in request(f"/api/analyze/{key}/stream")
    if line.startswith(b"data: ")
]
assert events[-1]["status"] == "done", events[-1]
assert events[-1]["lines"][0]["nodes"] > 0
assert any(r["id"] == key for r in json.load(request("/api/history")))
request("/api/history/" + key, method="DELETE").close()
print("Frontend, Stockfish, SSE and SQLite OK")
