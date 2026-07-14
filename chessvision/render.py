"""Render a chess position to a PNG using only Pillow (no external assets)."""
from __future__ import annotations

import chess
from PIL import Image, ImageDraw, ImageFont

# U+2654..U+2659 = white King, Queen, Rook, Bishop, Knight, Pawn.
GLYPHS = {
    "K": chr(0x2654), "Q": chr(0x2655), "R": chr(0x2656),
    "B": chr(0x2657), "N": chr(0x2658), "P": chr(0x2659),
}
LIGHT = (240, 217, 181)
DARK = (181, 136, 99)


def _load_font(size: int) -> ImageFont.FreeTypeFont:
    for name in ("seguisym.ttf", "DejaVuSans.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    raise RuntimeError("No font with chess glyphs found")


def render(board: chess.Board, size: int = 512, flip: bool = False,
           coords: bool = False) -> Image.Image:
    """Draw `board`. flip=True puts black on the bottom.

    coords=True adds rank labels (top-left of left-edge squares) so orientation
    detection can be exercised on synthetic boards.
    """
    sq = size // 8
    img = Image.new("RGB", (size, size), LIGHT)
    draw = ImageDraw.Draw(img)
    font = _load_font(int(sq * 0.8))
    coord_font = _load_font(max(10, int(sq * 0.22)))

    for rank in range(8):
        for file in range(8):
            board_rank = 7 - rank if not flip else rank
            board_file = file if not flip else 7 - file
            x0, y0 = file * sq, rank * sq
            is_light = (rank + file) % 2 == 0
            draw.rectangle([x0, y0, x0 + sq, y0 + sq],
                           fill=LIGHT if is_light else DARK)

            if coords and file == 0:
                label = str(board_rank + 1)  # rank digit for this row
                lc = DARK if is_light else LIGHT
                draw.text((x0 + sq * 0.06, y0 + sq * 0.04), label,
                          font=coord_font, fill=lc)

            piece = board.piece_at(chess.square(board_file, board_rank))
            if piece is None:
                continue
            glyph = GLYPHS[piece.symbol().upper()]
            fill = (255, 255, 255) if piece.color == chess.WHITE else (30, 30, 30)
            outline = (30, 30, 30) if piece.color == chess.WHITE else (0, 0, 0)
            bbox = draw.textbbox((0, 0), glyph, font=font)
            gw, gh = bbox[2] - bbox[0], bbox[3] - bbox[1]
            tx = x0 + (sq - gw) / 2 - bbox[0]
            ty = y0 + (sq - gh) / 2 - bbox[1]
            draw.text((tx, ty), glyph, font=font, fill=fill,
                      stroke_width=max(1, sq // 40), stroke_fill=outline)
    return img
