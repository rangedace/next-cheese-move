"""Render a chess position to a PNG for testing the pipeline offline.

Uses only Pillow (no external assets). Real screenshots from Lichess / Chess.com
are handled the same way once you calibrate against them.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import chess

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from chessvision.render import render  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fen", default=chess.STARTING_FEN, help="Position to render")
    ap.add_argument("--out", default="samples/board.png", help="Output PNG path")
    ap.add_argument("--size", type=int, default=512)
    ap.add_argument("--flip", action="store_true", help="Black at the bottom")
    ap.add_argument("--coords", action="store_true", help="Draw rank labels")
    args = ap.parse_args()

    board = chess.Board(args.fen)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    render(board, args.size, args.flip, args.coords).save(out)
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
