"""Download Stockfish on first use and query it for the best move."""
from __future__ import annotations

import platform
import zipfile
from pathlib import Path
from urllib.request import urlopen, Request

import chess
import chess.engine

BIN_DIR = Path(__file__).resolve().parent / "engine_bin"

# Official Stockfish release assets. Generic x86-64 build first: it runs on any
# 64-bit CPU (the avx2/bmi2 builds crash on unsupported hardware).
_WINDOWS_ASSETS = [
    "https://github.com/official-stockfish/Stockfish/releases/download/sf_17/stockfish-windows-x86-64.zip",
    "https://github.com/official-stockfish/Stockfish/releases/download/sf_16.1/stockfish-windows-x86-64.zip",
    "https://github.com/official-stockfish/Stockfish/releases/download/sf_17/stockfish-windows-x86-64-sse41-popcnt.zip",
]
_LINUX_ASSETS = [
    "https://github.com/official-stockfish/Stockfish/releases/download/sf_17/stockfish-ubuntu-x86-64.tar",
]


def _find_local_engine() -> Path | None:
    if not BIN_DIR.exists():
        return None
    pattern = "*.exe" if platform.system() == "Windows" else "stockfish*"
    for p in BIN_DIR.rglob(pattern):
        if p.is_file() and "stockfish" in p.name.lower():
            return p
    return None


def _download(url: str, dest: Path) -> None:
    req = Request(url, headers={"User-Agent": "chessvision"})
    with urlopen(req, timeout=120) as resp, open(dest, "wb") as f:
        f.write(resp.read())


def ensure_stockfish() -> Path:
    """Return a path to a Stockfish binary, downloading it if necessary."""
    local = _find_local_engine()
    if local:
        return local

    BIN_DIR.mkdir(parents=True, exist_ok=True)
    assets = _WINDOWS_ASSETS if platform.system() == "Windows" else _LINUX_ASSETS
    last_err: Exception | None = None
    for url in assets:
        archive = BIN_DIR / url.rsplit("/", 1)[-1]
        try:
            print(f"Downloading Stockfish: {url}")
            _download(url, archive)
            if archive.suffix == ".zip":
                with zipfile.ZipFile(archive) as z:
                    z.extractall(BIN_DIR)
            else:  # .tar
                import tarfile
                with tarfile.open(archive) as t:
                    t.extractall(BIN_DIR)
            archive.unlink(missing_ok=True)
            found = _find_local_engine()
            if found:
                if platform.system() != "Windows":
                    found.chmod(0o755)
                return found
        except Exception as e:  # noqa: BLE001 - try the next asset
            last_err = e
            print(f"  failed: {e}")
    raise RuntimeError(f"Could not obtain Stockfish binary. Last error: {last_err}")


def best_move(board: chess.Board, movetime: float = 1.0,
              depth: int | None = None) -> dict:
    """Return {move, san, ponder, score, mate} for the position."""
    engine_path = ensure_stockfish()
    limit = chess.engine.Limit(depth=depth) if depth else chess.engine.Limit(time=movetime)
    with chess.engine.SimpleEngine.popen_uci(str(engine_path)) as eng:
        info = eng.analyse(board, limit)
    pv = info.get("pv", [])
    move = pv[0] if pv else None
    score = info.get("score")
    result = {
        "move": move.uci() if move else None,
        "san": board.san(move) if move else None,
        "ponder": pv[1].uci() if len(pv) > 1 else None,
        "score": None,
        "mate": None,
    }
    if score is not None:
        rel = score.pov(board.turn)  # centipawns from side-to-move POV
        if rel.is_mate():
            result["mate"] = rel.mate()
        else:
            result["score"] = rel.score()  # centipawns, side-to-move POV
    return result
