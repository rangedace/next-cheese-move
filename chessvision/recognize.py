"""Template-based piece recognition.

Calibration: from one screenshot of the standard starting position we learn a
grayscale template for each of the 12 piece kinds.

To stay robust to board theme, last-move highlights and coordinate labels, every
square is processed in *background-subtracted* form: the background level is
estimated from the square's own border ring (the piece sits in the middle), then
subtracted. An empty square becomes near-flat; an occupied square keeps the
piece silhouette. Matching and empty-detection then work regardless of the
square color, so a piece learned on a dark square still matches on a light or
highlighted one.
"""
from __future__ import annotations

from pathlib import Path

import chess
import numpy as np
from PIL import Image

SQUARE_PX = 64
MARGIN = 6            # px of border ring used for background / trimmed from core
MATCH_PX = 26
PIECES = "PNBRQKpnbrqk"  # the 12 distinct piece kinds


# a8 (top-left in standard orientation) is a light square. Kept for callers.
def is_light(row: int, col: int) -> bool:
    return (row + col) % 2 == 0


def _gray(square: Image.Image) -> np.ndarray:
    return np.asarray(square.convert("L").resize((SQUARE_PX, SQUARE_PX)),
                      dtype=np.float32)


def _background(gray: np.ndarray) -> float:
    """Estimate the square's background level from its four corners (median).

    Corners are used rather than the full border ring because pieces are
    centered: on a blurred screenshot a neighboring piece bleeds across the
    shared edge (mid-border) but rarely reaches the corners, so corner sampling
    keeps the background estimate clean.
    """
    c = MARGIN + 4
    corners = np.concatenate([
        gray[:c, :c].ravel(), gray[:c, -c:].ravel(),
        gray[-c:, :c].ravel(), gray[-c:, -c:].ravel(),
    ])
    return float(np.median(corners))


def _core(gray: np.ndarray) -> np.ndarray:
    """Background-subtracted central region (border trimmed to drop labels)."""
    resid = gray - _background(gray)
    return resid[MARGIN:-MARGIN, MARGIN:-MARGIN]


def _energy(core: np.ndarray) -> float:
    return float(np.mean(np.abs(core)))


def _normalize(vec: np.ndarray) -> np.ndarray:
    v = vec.ravel() - vec.mean()
    n = np.linalg.norm(v)
    return v / n if n > 1e-6 else v


def _match_vector(core: np.ndarray) -> np.ndarray:
    """Reduce sensitivity to thin outlines shifting between aligned captures."""
    resized = Image.fromarray(core).resize((MATCH_PX, MATCH_PX), Image.Resampling.BILINEAR)
    return _normalize(np.asarray(resized))


class TemplateLibrary:
    def __init__(self, pieces: dict[str, np.ndarray], empty_threshold: float):
        # pieces: {symbol: background-subtracted core template (float array)}
        self.pieces = pieces
        self.empty_threshold = empty_threshold
        self._norm = {s: _match_vector(t) for s, t in pieces.items()}

    def classify(self, square: Image.Image) -> str:
        """Return a piece symbol (P, n, ...) or '.' for an empty square."""
        return self.match(square)[0]

    def match(self, square: Image.Image) -> tuple[str, float]:
        """Symbol and heuristic similarity, from zero to one."""
        core = _core(_gray(square))
        energy = _energy(core)
        if energy < self.empty_threshold:
            return ".", 1 - energy / self.empty_threshold
        probe = _match_vector(core)
        best_sym, best_score = ".", -np.inf
        for sym, tmpl in self._norm.items():
            score = float(np.dot(probe, tmpl))  # cosine similarity == NCC
            if score > best_score:
                best_sym, best_score = sym, score
        return best_sym, max(0.0, min(1.0, best_score))

    def save(self, path: str) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        data = {f"piece_{s}": t for s, t in self.pieces.items()}
        data["empty_threshold"] = np.array([self.empty_threshold], dtype=np.float32)
        np.savez_compressed(path, **data)

    @classmethod
    def load(cls, path: str) -> "TemplateLibrary":
        d = np.load(path)
        pieces = {s: d[f"piece_{s}"] for s in PIECES if f"piece_{s}" in d}
        return cls(pieces, float(d["empty_threshold"][0]))


def recognize_symbols(squares: list[Image.Image],
                      lib: "TemplateLibrary") -> list[str]:
    """Classify 64 square crops (row-major, top row first) into piece symbols."""
    return [lib.classify(sq) for sq in squares]


def build_from_start_position(squares: list[Image.Image]) -> TemplateLibrary:
    """Calibrate from 64 crops of the standard starting position (white on bottom)."""
    board = chess.Board()  # start position

    piece_cores: dict[str, list[np.ndarray]] = {p: [] for p in PIECES}
    empty_energies: list[float] = []
    piece_energies: list[float] = []
    for row in range(8):
        for col in range(8):
            core = _core(_gray(squares[row * 8 + col]))
            piece = board.piece_at(chess.square(col, 7 - row))  # row 0 = rank 8
            if piece is None:
                empty_energies.append(_energy(core))
            else:
                piece_cores[piece.symbol()].append(core)
                piece_energies.append(_energy(core))

    pieces = {s: np.mean(v, axis=0) for s, v in piece_cores.items() if v}

    # Threshold sits between the loudest empty square and the quietest piece.
    hi_empty = max(empty_energies) if empty_energies else 0.0
    lo_piece = min(piece_energies) if piece_energies else hi_empty + 1.0
    threshold = (hi_empty + lo_piece) / 2.0
    return TemplateLibrary(pieces, threshold)
