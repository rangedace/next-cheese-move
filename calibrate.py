"""Build a piece-template library from a starting-position screenshot.

Usage:
    python calibrate.py path/to/start_position.png [--out templates.npz]

Give it a screenshot of the *standard starting position* from whatever site you
use (Lichess, Chess.com, ...). Orientation is detected automatically. You only
need to do this once per piece set.
"""
from __future__ import annotations

import argparse

from chessvision import detect, recognize

DEFAULT_OUT = "chessvision/templates.npz"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("image", help="Screenshot of the standard starting position")
    ap.add_argument("--no-autocrop", action="store_true",
                    help="Image is already cropped exactly to the board")
    ap.add_argument("--out", default=DEFAULT_OUT)
    args = ap.parse_args()

    img = detect.load_image(args.image)
    board_img = detect.prepare_board(img, autocrop=not args.no_autocrop)
    squares = detect.split_board(board_img)

    flip = detect.detect_flip(board_img)
    if flip:  # black on the bottom -> rotate to the standard white-bottom frame
        squares = squares[::-1]
    side = "black" if flip else "white"
    how = "detected" if flip is not None else "assumed"
    print(f"Orientation: {side} on bottom ({how})")

    lib = recognize.build_from_start_position(squares)
    lib.save(args.out)
    print(f"Calibrated {len(lib.pieces)}/12 piece templates -> {args.out}")
    print(f"Empty-square threshold: {lib.empty_threshold:.2f}")
    if len(lib.pieces) < 12:
        missing = sorted(set("PNBRQKpnbrqk") - set(lib.pieces))
        print(f"WARNING: missing templates for {missing} "
              "- is this really the starting position?")


if __name__ == "__main__":
    main()
