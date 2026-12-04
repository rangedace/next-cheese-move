"""Board screenshot -> 64 square images, plus orientation detection."""
from __future__ import annotations

import numpy as np
from PIL import Image

SQUARE_PX = 64  # each square is normalized to this size for matching
BOARD_PX = SQUARE_PX * 8


def _autocrop_board(img: Image.Image) -> Image.Image:
    """Best-effort crop to the board by trimming near-uniform margins.

    Digital screenshots are often already the bare board. When there is a
    surrounding margin of near-uniform color, trim it so the 8x8 grid lines up.
    """
    from .grid import locate
    region = locate(img)
    if region:
        return img.crop(region)
    gray = np.asarray(img.convert("L"), dtype=np.float32)
    h, w = gray.shape
    col_var = gray.var(axis=0)
    row_var = gray.var(axis=1)

    def bounds(activity: np.ndarray) -> tuple[int, int]:
        thresh = activity.max() * 0.05
        idx = np.where(activity > thresh)[0]
        if len(idx) == 0:
            return 0, len(activity)
        return int(idx[0]), int(idx[-1] + 1)

    x0, x1 = bounds(col_var)
    y0, y1 = bounds(row_var)
    side = max(x1 - x0, y1 - y0)
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    x0 = max(0, min(cx - side // 2, w - side))
    y0 = max(0, min(cy - side // 2, h - side))
    side = min(side, w - x0, h - y0)
    return img.crop((x0, y0, x0 + side, y0 + side))


def prepare_board(image: Image.Image, autocrop: bool = True) -> Image.Image:
    """Return the board normalized to BOARD_PX x BOARD_PX RGB."""
    img = image.convert("RGB")
    if autocrop:
        img = _autocrop_board(img)
    return img.resize((BOARD_PX, BOARD_PX), Image.LANCZOS)


def split_board(board: Image.Image) -> list[Image.Image]:
    """Split a normalized board into 64 square crops (row-major, top-left first)."""
    squares: list[Image.Image] = []
    for r in range(8):
        for c in range(8):
            box = (c * SQUARE_PX, r * SQUARE_PX,
                   (c + 1) * SQUARE_PX, (r + 1) * SQUARE_PX)
            squares.append(board.crop(box))
    return squares


def split_squares(image: Image.Image, autocrop: bool = True) -> list[Image.Image]:
    return split_board(prepare_board(image, autocrop))


def _label_ink(board_gray: np.ndarray, row: int) -> float:
    """Foreground ink in the rank-label strip of left-edge square `row`.

    Rank digits on Lichess/Chess.com sit in a thin strip against the left edge.
    A thin strip (not a big corner) avoids the centered piece, so this measures
    the label, not the rook that may share the square. Ink is relative to the
    square's own background, so it is color-agnostic.
    """
    y0 = row * SQUARE_PX
    sq = board_gray[y0:y0 + SQUARE_PX, 0:SQUARE_PX]
    bg = np.median(sq[22:44, 2:7])
    ink = np.abs(sq[2:21, 2:14] - bg) > 45
    # A slightly displaced crop can leave a horizontal edge in the strip.
    ink[ink.sum(axis=1) >= 10] = False
    return float(ink.mean())


def detect_flip(board: Image.Image) -> bool | None:
    """Detect board orientation from rank labels along the left edge.

    Returns True if black is on the bottom (board shown from black's side),
    False if white is on the bottom, or None if it can't tell confidently.

    Rank labels run 8..1 top-to-bottom for white's view and 1..8 for black's.
    Digit '1' carries much less ink than '8', so comparing the top and bottom
    labels' ink decides it - no OCR, no per-font templates. Kept deliberately
    conservative: it returns None unless there is a clear, label-sized signal,
    so a coordinate-free board usually has no orientation hint.
    """
    gray = np.asarray(board.convert("L"), dtype=np.float32)
    top = _label_ink(gray, 0)
    bottom = _label_ink(gray, 7)
    hi, lo = max(top, bottom), min(top, bottom)
    # Require a real label (bounded ink, not a piece filling the strip) and a
    # clear top/bottom asymmetry.
    if hi < 0.03 or hi > 0.32 or hi - lo < hi / 3:
        return None
    return top < bottom  # less ink on top => top label is '1' => black's view


def load_image(path: str) -> Image.Image:
    return Image.open(path)
