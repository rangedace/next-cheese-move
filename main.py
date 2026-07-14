"""Chess board screenshot -> best move.

    python main.py board.png --turn w

Board orientation (white or black at the bottom) is detected automatically from
the coordinate labels. Requires a calibrated template library (see calibrate.py)
built from the SAME site's piece set.
"""
from __future__ import annotations

import argparse
import sys

from chessvision import detect, engine, pipeline, recognize

# Windows consoles default to cp1252; make sure our output can be emitted.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass


def main() -> None:
    ap = argparse.ArgumentParser(description="Chess screenshot -> best move")
    ap.add_argument("image", help="Board screenshot")
    ap.add_argument("--turn", choices=["w", "b"], default="w",
                    help="Side to move (default: white)")
    ap.add_argument("--templates", default="chessvision/templates.npz")
    ap.add_argument("--no-autocrop", action="store_true")
    ap.add_argument("--movetime", type=float, default=1.0,
                    help="Engine thinking time in seconds")
    ap.add_argument("--fen-only", action="store_true",
                    help="Print FEN and skip the engine")
    args = ap.parse_args()

    lib = recognize.TemplateLibrary.load(args.templates)
    img = detect.load_image(args.image)
    rec = pipeline.recognize_position(img, lib, turn=args.turn,
                                      autocrop=not args.no_autocrop)

    side = "black" if rec.flip else "white"
    how = "detected from labels" if rec.flip_detected is not None else "assumed"
    print(f"Orientation: {side} on bottom ({how})")
    print(f"FEN: {rec.fen}")
    print(rec.board)  # ASCII: uppercase = white, lowercase = black, '.' = empty

    board = rec.board
    if not board.is_valid():
        print(f"\nWARNING: position is not legal ({board.status()!r}). "
              "Recognition may have misread a square, or the templates were "
              "calibrated on a different piece set.", file=sys.stderr)

    if args.fen_only:
        return
    if board.is_game_over():
        print(f"\nGame over: {board.result()} ({board.outcome().termination.name})")
        return

    result = engine.best_move(board, movetime=args.movetime)
    print(f"\nBest move: {result['san']}  ({result['move']})")
    if result["mate"] is not None:
        print(f"Evaluation: mate in {result['mate']}")
    elif result["score"] is not None:
        print(f"Evaluation: {result['score'] / 100:+.2f} (pawns, side to move)")
    if result["ponder"]:
        print(f"Likely reply: {result['ponder']}")


if __name__ == "__main__":
    main()
