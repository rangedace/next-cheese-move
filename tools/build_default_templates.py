"""Build the shipped default template library from the cburnett piece set.

python-chess embeds the 'cburnett' SVG artwork - the same set Lichess uses by
default (and Chess.com's "Neo"/others differ, so those still need calibration).
We render a starting-position board with MuPDF (PyMuPDF), which rasterizes the
SVG cleanly, then calibrate from it. The result works on Lichess screenshots
out of the box.

    python tools/build_default_templates.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import chess
import chess.svg
import fitz  # PyMuPDF
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from chessvision import detect, recognize  # noqa: E402

OUT = "chessvision/templates.npz"


def render_board(board: chess.Board, size: int = 512, coordinates: bool = False,
                 colors: dict | None = None) -> Image.Image:
    kwargs: dict = {"size": size, "coordinates": coordinates}
    if colors:
        kwargs["colors"] = colors
    svg = chess.svg.board(board, **kwargs)
    doc = fitz.open(stream=svg.encode(), filetype="svg")
    pix = doc[0].get_pixmap(dpi=180)  # oversample; detect downsizes to 512
    return Image.frombytes("RGB", [pix.width, pix.height], pix.samples)


def main() -> None:
    start = render_board(chess.Board(), coordinates=False)
    squares = detect.split_squares(start, autocrop=True)
    lib = recognize.build_from_start_position(squares)
    lib.save(OUT)
    print(f"Built {len(lib.pieces)}/12 cburnett templates -> {OUT}")
    print(f"Empty-square threshold: {lib.empty_threshold:.2f}")


if __name__ == "__main__":
    main()
