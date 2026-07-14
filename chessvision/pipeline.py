"""End-to-end: board image -> recognized position (with auto orientation)."""
from __future__ import annotations

from dataclasses import dataclass

import chess
from PIL import Image

from . import detect, fen as fenmod, recognize


@dataclass
class Recognition:
    board_img: Image.Image        # normalized board that was analyzed
    symbols: list[str]            # 64 symbols, row-major in image order
    fen: str
    board: chess.Board
    flip: bool                    # True if black was on the bottom
    flip_detected: bool | None    # what coordinate detection returned


def _build_best(symbols: list[str], turn: str,
                flip_hint: bool | None) -> tuple[str, chess.Board, bool]:
    """Pick orientation. Legality is primary; the coordinate hint breaks ties.

    A wrong 180-degree flip scrambles the whole board, so we never flip on a
    weak signal: if exactly one orientation is legal we take it, and only when
    both (or neither) are legal do we defer to the coordinate hint, then to the
    default of white-on-bottom.
    """
    cand = {fl: fenmod.build_fen(symbols, turn=turn, flip=fl) for fl in (False, True)}
    legal = [fl for fl in (False, True) if cand[fl][1].is_valid()]
    if len(legal) == 1:
        fl = legal[0]
    elif flip_hint is not None:
        fl = flip_hint
    else:
        fl = False
    fen, board = cand[fl]
    return fen, board, fl


def recognize_position(image: Image.Image, lib: recognize.TemplateLibrary,
                       turn: str = "w", autocrop: bool = True) -> Recognition:
    board_img = detect.prepare_board(image, autocrop)
    squares = detect.split_board(board_img)
    symbols = recognize.recognize_symbols(squares, lib)
    flip_detected = detect.detect_flip(board_img)
    fen, board, flip = _build_best(symbols, turn, flip_detected)
    return Recognition(board_img, symbols, fen, board, flip, flip_detected)
