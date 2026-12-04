"""One bounded recognition/calibration worker. Input image travels over stdin only."""

import io
import json
import sys
import uuid
from pathlib import Path

import chess
from PIL import Image, UnidentifiedImageError

from chessvision import detect, fen, recognize

from . import config, store


def process(
    raw: bytes, mode: str, profile: str, name: str, orientation: str, crop: str
):
    with Image.open(io.BytesIO(raw), formats=("PNG", "JPEG", "WEBP")) as img:
        w, h = img.size
        if (
            w * h > 12_000_000
            or max(w, h) > 8192
            or min(w, h) < 64
            or getattr(img, "n_frames", 1) != 1
        ):
            raise ValueError("Dimensions ou animation non prises en charge")
        if crop:
            x, y, side = map(int, crop.split(","))
            if min(x, y) < 0 or side < 64 or x + side > w or y + side > h:
                raise ValueError("Zone de sélection invalide")
            img = img.crop((x, y, x + side, y + side))
        boards = [detect.prepare_board(img, not crop)]
        if mode == "recognize" and not crop and abs(w - h) <= max(w, h) * 0.02:
            # A screenshot already cropped to the board can retain a thin frame.
            # Compare both alignments so a small crop error cannot shift all pieces.
            boards.append(detect.prepare_board(img, autocrop=False))
    flip = orientation == "black"
    if mode == "calibrate":
        board = boards[0]
        squares = detect.split_board(board)
        if orientation == "auto":
            flip = detect.detect_flip(board)
        ordered = squares[::-1] if flip else squares
        library = recognize.build_from_start_position(ordered)
        symbols = recognize.recognize_symbols(ordered, library)

        if fen.grid_to_placement(symbols) != chess.Board().board_fen():
            raise ValueError(
                "Vérifiez la position initiale, le cadrage et l’orientation"
            )
        import numpy as np

        buffer = io.BytesIO()
        np.savez_compressed(
            buffer,
            empty_threshold=[library.empty_threshold],
            **{f"piece_{s}": t for s, t in library.pieces.items()},
        )
        key = uuid.uuid4().hex
        with store.database() as db:
            db.execute(
                "INSERT INTO profiles VALUES(?,?,?)", (key, name, buffer.getvalue())
            )
        return {"id": key, "name": name}
    sources = [
        Path("chessvision/templates.npz"),
        *Path("chessvision").glob("cburnett-*.npz"),
    ]
    if profile != "default":
        with store.database() as db:
            row = db.execute(
                "SELECT data FROM profiles WHERE id=?", (profile,)
            ).fetchone()
        if row is None:
            raise ValueError("Profil inconnu")
        sources = [io.BytesIO(row[0])]
    libraries = [recognize.TemplateLibrary.load(source) for source in sources]
    candidates = []
    for candidate in boards:
        candidate_squares = detect.split_board(candidate)
        for library in libraries:
            scored = [library.match(sq) for sq in candidate_squares]
            candidates.append((candidate, scored))
    board, scored = max(
        candidates, key=lambda match: sum(score for _, score in match[1])
    )
    symbols = [s for s, _ in scored]
    if orientation == "auto":
        flip = detect.detect_flip(board)
        # Test both sides to move; a screenshot provides no evidence for either.
        plausible = []
        for reverse in (False, True):
            arrangement = fen.grid_to_placement(symbols[::-1] if reverse else symbols)
            if any(
                chess.Board(f"{arrangement} {side} - - 0 1").is_valid()
                for side in ("w", "b")
            ):
                plausible.append(reverse)
        if len(plausible) == 1:
            flip = plausible[0]
    return {
        "placement": fen.grid_to_placement(symbols[::-1] if flip else symbols),
        "orientation": "black" if flip else "white",
        "confidence": round(sum(v for _, v in scored) / 64, 3),
    }


if __name__ == "__main__":
    try:
        print(
            json.dumps(process(sys.stdin.buffer.read(config.UPLOAD + 1), *sys.argv[1:]))
        )
    except (
        ValueError,
        OSError,
        Image.DecompressionBombError,
        UnidentifiedImageError,
    ) as exc:
        print(json.dumps({"error": str(exc)}))
