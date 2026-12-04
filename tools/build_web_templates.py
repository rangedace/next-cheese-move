"""Rebuild web cburnett templates from the local SVG pieces with Chromium."""

import io
import os
from pathlib import Path
import sys
import chess
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from chessvision import detect, recognize

with sync_playwright() as pw:
    browser = pw.chromium.launch(channel=os.getenv("BROWSER_CHANNEL") or None)
    page = browser.new_page(viewport={"width": 512, "height": 512})
    tiles = []
    board = chess.Board()
    for i in range(64):
        piece = board.piece_at(chess.square(i % 8, 7 - i // 8))
        svg = ""
        if piece:
            key = ("w" if piece.color else "b") + piece.symbol().lower()
            svg = (ROOT / f"frontend/public/pieces/{key}.svg").read_text()
        color = "#f0d9b5" if (i // 8 + i % 8) % 2 == 0 else "#b58863"
        tiles.append(f'<div style="background:{color}">{svg}</div>')
    for scale in (88, 100):
        page.set_content(
            f"<style>*{{box-sizing:border-box}}body{{margin:0;display:grid;grid-template-columns:repeat(8,64px)}}div{{height:64px;display:grid;place-items:center}}svg{{width:{scale}%}}</style>"
            + "".join(tiles)
        )
        squares = detect.split_squares(Image.open(io.BytesIO(page.screenshot())), False)
        library = recognize.build_from_start_position(squares)
        library.save(str(ROOT / f"chessvision/cburnett-{scale}.npz"))
    browser.close()
