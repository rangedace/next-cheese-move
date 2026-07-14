"""Streamlit UI: drag-and-drop or paste a chess screenshot, get the best move.

Run with:
    streamlit run app.py
"""
from __future__ import annotations

import io
from pathlib import Path

import streamlit as st
from PIL import Image

from chessvision import detect, engine, fen as fenmod, pipeline, recognize
from chessvision.render import render

# Optional clipboard-paste component. Degrades to upload-only if unavailable.
try:
    from streamlit_paste_button import paste_image_button
    HAS_PASTE = True
except Exception:  # noqa: BLE001
    HAS_PASTE = False

TEMPLATES = "chessvision/templates.npz"

st.set_page_config(page_title="Chess Screenshot -> Best Move", page_icon="C",
                   layout="wide")


def image_input(key: str) -> Image.Image | None:
    """Drag-and-drop uploader plus (if available) a paste-from-clipboard button."""
    col_up, col_paste = st.columns([3, 2])
    with col_up:
        uploaded = st.file_uploader("Drag & drop or browse",
                                    type=["png", "jpg", "jpeg", "webp"],
                                    key=f"up_{key}", label_visibility="collapsed")
    pasted = None
    with col_paste:
        if HAS_PASTE:
            result = paste_image_button("Paste from clipboard", key=f"paste_{key}",
                                        errors="ignore")
            pasted = getattr(result, "image_data", None)
        else:
            st.caption("Install streamlit-paste-button for clipboard paste.")

    if pasted is not None:
        return pasted.convert("RGB")
    if uploaded is not None:
        return Image.open(io.BytesIO(uploaded.getvalue())).convert("RGB")
    return None


def templates_ready() -> bool:
    return Path(TEMPLATES).exists()


def lichess_url(fen: str) -> str:
    return "https://lichess.org/analysis/" + fen.replace(" ", "_")


# --------------------------------------------------------------------------- #
st.title("Chess Screenshot -> Best Move")
st.caption("Drop or paste a board screenshot. Reads the position with Stockfish "
           "and suggests the best move. Works out of the box on Lichess "
           "(cburnett pieces); orientation is detected automatically.")

analyze_tab, calibrate_tab = st.tabs(["Analyze position", "Calibrate (other sites)"])

# --------------------------------------------------------------------------- #
with calibrate_tab:
    st.subheader("Calibration (optional)")
    st.write("The app already ships with **Lichess (cburnett)** templates, so "
             "you only need this for a *different* piece set (Chess.com, a custom "
             "theme, etc.). Upload or paste a screenshot of that site's "
             "**standard starting position** to teach the recognizer its pieces. "
             "Do it once per site.")

    cal_img = image_input("cal")
    cal_autocrop = st.checkbox("Auto-crop to the board", value=True, key="cal_crop")

    if cal_img is not None:
        st.image(cal_img, caption="Calibration image", width=320)
        if st.button("Calibrate", type="primary"):
            board_img = detect.prepare_board(cal_img, autocrop=cal_autocrop)
            squares = detect.split_board(board_img)
            if detect.detect_flip(board_img):
                squares = squares[::-1]
            lib = recognize.build_from_start_position(squares)
            lib.save(TEMPLATES)
            n = len(lib.pieces)
            if n == 12:
                st.success("Calibrated all 12 piece templates. You're ready to "
                           "analyze positions.")
            else:
                missing = sorted(set("PNBRQKpnbrqk") - set(lib.pieces))
                st.warning(f"Only {n}/12 templates learned (missing {missing}). "
                           "Make sure this is the standard starting position.")
            symbols = recognize.recognize_symbols(squares, lib)
            _, board = fenmod.build_fen(symbols, turn="w", flip=False)
            st.image(render(board, 320), caption="What the recognizer sees",
                     width=320)

# --------------------------------------------------------------------------- #
with analyze_tab:
    if not templates_ready():
        st.info("No piece templates yet. Open the **Calibrate (setup)** tab first "
                "and calibrate against a starting-position screenshot from the "
                "same site.")

    img = image_input("ana")

    o1, o2, o3 = st.columns([2, 2, 3])
    turn = o1.radio("Side to move", ["White", "Black"], horizontal=True)
    autocrop = o2.checkbox("Auto-crop to board", value=True)
    movetime = o3.slider("Engine time (s)", 0.2, 5.0, 1.0, 0.1)

    if img is not None and templates_ready():
        left, right = st.columns(2)
        left.image(img, caption="Input screenshot", use_container_width=True)

        if st.button("Analyze", type="primary"):
            lib = recognize.TemplateLibrary.load(TEMPLATES)
            rec = pipeline.recognize_position(
                img, lib, turn="w" if turn == "White" else "b", autocrop=autocrop)
            board = rec.board

            right.image(render(board, 400), caption="Recognized position",
                        use_container_width=True)
            side = "black" if rec.flip else "white"
            how = "auto-detected" if rec.flip_detected is not None else "assumed"
            st.caption(f"Orientation: {side} on the bottom ({how}).")
            st.code(rec.fen, language="text")
            st.markdown(f"[Open in Lichess analysis]({lichess_url(rec.fen)})")

            if not board.is_valid():
                st.warning(
                    f"Recognized position is not legal ({board.status()!r}). "
                    "The templates were probably calibrated on a different piece "
                    "set - re-calibrate using a starting-position screenshot from "
                    "the same site.")
            elif board.is_game_over():
                st.info(f"Game over: {board.result()} "
                        f"({board.outcome().termination.name}).")
            else:
                with st.spinner("Stockfish is thinking..."):
                    res = engine.best_move(board, movetime=movetime)
                m1, m2 = st.columns(2)
                m1.metric("Best move", res["san"], help=res["move"])
                if res["mate"] is not None:
                    m2.metric("Evaluation", f"Mate in {abs(res['mate'])}")
                elif res["score"] is not None:
                    m2.metric("Evaluation", f"{res['score'] / 100:+.2f}",
                              help="Pawns, from the side-to-move's view")
                if res["ponder"]:
                    st.caption(f"Likely reply: {res['ponder']}")
