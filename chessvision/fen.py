"""Assemble a FEN from a recognized 8x8 grid of piece symbols."""
from __future__ import annotations

import chess


def grid_to_placement(symbols: list[str]) -> str:
    """symbols: 64 entries, row-major, top row first ('.' for empty)."""
    if len(symbols) != 64:
        raise ValueError("expected 64 squares")
    ranks = []
    for row in range(8):
        fen_row, empties = "", 0
        for col in range(8):
            s = symbols[row * 8 + col]
            if s == ".":
                empties += 1
            else:
                if empties:
                    fen_row += str(empties)
                    empties = 0
                fen_row += s
        if empties:
            fen_row += str(empties)
        ranks.append(fen_row)
    return "/".join(ranks)


def _infer_castling(board: chess.Board) -> str:
    """Grant castling only when king and matching rook sit on home squares."""
    rights = ""
    checks = [
        ("K", chess.E1, chess.H1, chess.WHITE, chess.ROOK),
        ("Q", chess.E1, chess.A1, chess.WHITE, chess.ROOK),
        ("k", chess.E8, chess.H8, chess.BLACK, chess.ROOK),
        ("q", chess.E8, chess.A8, chess.BLACK, chess.ROOK),
    ]
    for flag, ksq, rsq, color, _ in checks:
        king = board.piece_at(ksq)
        rook = board.piece_at(rsq)
        if (king and king.piece_type == chess.KING and king.color == color and
                rook and rook.piece_type == chess.ROOK and rook.color == color):
            rights += flag
    return rights or "-"


def build_fen(symbols: list[str], turn: str = "w",
              flip: bool = False) -> tuple[str, chess.Board]:
    """Return (fen, board). `flip=True` means the screenshot had black on bottom."""
    if flip:
        # Rotate 180 so the placement string is in standard (white-bottom) frame.
        symbols = symbols[::-1]
    placement = grid_to_placement(symbols)
    partial = chess.Board(None)  # empty board
    partial.set_board_fen(placement)
    castling = _infer_castling(partial)
    fen = f"{placement} {turn} {castling} - 0 1"
    board = chess.Board(fen)
    return fen, board
