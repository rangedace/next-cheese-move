import io
import json
import os
from pathlib import Path

import chess
import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from backend import config, store
from backend.analysis import position
from backend.app import app
from chessvision import detect, fen, recognize
from chessvision.render import render


def test_thin_outline_preserves_piece_color_when_shifted():
    def pawn(background, foreground, offset=0):
        image = Image.new("L", (64, 64), background)
        draw = ImageDraw.Draw(image)
        draw.ellipse((17, 9 + offset, 46, 36 + offset), fill=foreground, outline=35)
        draw.polygon(
            [
                (x, y + offset)
                for x, y in (
                    (30, 29),
                    (19, 49),
                    (15, 52),
                    (15, 55),
                    (48, 55),
                    (48, 52),
                    (45, 49),
                    (34, 29),
                )
            ],
            fill=foreground,
            outline=35,
        )
        if foreground == 249:
            draw.line((22, 53 + offset, 41, 53 + offset), fill=215)
        return image

    white = pawn(233, 249)
    black = pawn(131, 89)
    library = recognize.TemplateLibrary(
        {
            "P": recognize._core(recognize._gray(white)),
            "p": recognize._core(recognize._gray(black)),
        },
        empty_threshold=4,
    )
    assert library.classify(pawn(233, 249, offset=3)) == "P"
    assert library.classify(pawn(131, 89, offset=3)) == "p"


@pytest.mark.parametrize("flipped", [False, True])
def test_orientation_with_board_edge_in_label_strip(flipped):
    board = render(chess.Board(), flip=flipped, coords=True)
    draw = ImageDraw.Draw(board)
    draw.rectangle((0, 0, 1, 511), fill="black")
    draw.rectangle((0, 450, 15, 450), fill="beige")
    assert detect.detect_flip(board) is flipped


def test_fen_and_matching():
    board = chess.Board()
    image = render(board)
    squares = detect.split_squares(image, False)
    library = recognize.build_from_start_position(squares)
    board.push_san("e4")
    symbols = recognize.recognize_symbols(
        detect.split_squares(render(board), False), library
    )
    assert fen.grid_to_placement(symbols) == board.board_fen()
    with pytest.raises(ValueError):
        position("8/8/8/8/8/8/8/8 w - - 0 1")
    assert position(board.fen()).board_fen() == board.board_fen()


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA", tmp_path)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert Path(os.environ["STOCKFISH_PATH"]).is_file()
    with TestClient(app) as c:
        yield c


def test_profiles(client):
    image = io.BytesIO()
    render(chess.Board()).save(image, format="PNG")
    payload = image.getvalue()

    def calibrate(name):
        res = client.post(
            "/api/calibrate",
            params={"name": name, "orientation": "white"},
            content=payload,
        )
        assert res.status_code == 201, res.text
        return res.json()["id"]

    key = calibrate("Personnel")
    other = calibrate("Deuxième")
    assert key != other
    res = client.post(
        "/api/recognize", params={"profile": key, "crop": "0,0,512"}, content=payload
    )
    assert res.json()["placement"] == chess.Board().board_fen()
    assert 0 <= res.json()["confidence"] <= 1
    assert client.post("/api/recognize", content=b"wrong format").status_code == 422
    assert client.delete("/api/templates/" + key).is_success
    assert len(client.get("/api/templates").json()) == 2


def test_engine_history_and_limits(client):
    settings = client.get("/api/settings").json()
    assert (
        client.put("/api/settings", json={**settings, "depth": 99}).status_code == 422
    )
    settings.update(seconds=1, threads=1, hash_mb=32)
    assert client.put("/api/settings", json=settings).is_success
    assert store.settings().threads == 1
    data = {"fen": chess.STARTING_FEN, "settings": settings}
    key = client.post("/api/analyze", json=data).json()["id"]
    assert client.post("/api/analyze", json=data).status_code == 429
    events = client.get("/api/analyze/" + key + "/stream").text.splitlines()
    snapshots = [json.loads(e[6:]) for e in events if e.startswith("data: ")]
    for snapshot in snapshots:
        lines = snapshot["lines"]
        if lines:
            assert [line["rank"] for line in lines] == [1, 2, 3]
            assert len({line["depth"] for line in lines}) == 1
            assert len({line["move"] for line in lines}) == 3
    final = snapshots[-1]
    assert final["status"] == "done"
    assert len(final["lines"]) == 3 and final["lines"][0]["nodes"] > 0
    assert client.get("/api/history").json()[0]["id"] == key
    assert client.delete("/api/history/" + key).is_success
    key = client.post("/api/analyze", json=data).json()["id"]
    assert client.delete("/api/analyze/" + key).json()["status"] == "cancelled"
    assert client.get("/api/system").json()["active"] == 0
    assert (
        client.post("/api/analyze", json={**data, "fen": "invalid"}).status_code == 422
    )


def test_find_board_with_webpage_margin():
    from chessvision.grid import locate

    image = Image.new("RGB", (1400, 850), "#202020")
    image.paste(render(chess.Board(), 512), (367, 135))
    draw = ImageDraw.Draw(image)
    draw.rectangle((915, 160, 1220, 550), fill="#a89682")
    result = locate(image)
    assert result is not None
    assert max(abs(a - b) for a, b in zip(result, (367, 135, 879, 647))) < 5
