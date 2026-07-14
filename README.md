# Chess Screenshot -> Best Move

Takes a screenshot of a chess board (Lichess, Chess.com, etc.) and returns the
best move, using [Stockfish](https://stockfishchess.org/).

```
screenshot -> crop into 64 squares -> recognize pieces -> FEN -> Stockfish -> best move
```

Piece recognition uses **template matching**, not machine learning - no training
data, no GPU. It ships with templates for the **cburnett** piece set, which is
**Lichess's default**, so Lichess screenshots work out of the box. (Lichess's
king SVG is byte-for-byte the same artwork python-chess bundles, so the templates
match the real site.)

Each square is matched after subtracting its own background, so board themes,
**last-move highlights**, and coordinate labels don't throw it off. Board
**orientation** (white or black at the bottom) is detected automatically from
the coordinate labels, with a legality check as backstop.

> **Other sites / piece sets** (Chess.com, custom themes): run a one-time
> calibration against that site's starting position - see below. The templates
> are piece-set specific.

## Setup

```bash
pip install -r requirements.txt
```

Stockfish is downloaded automatically the first time you ask for a move
(cached in `chessvision/engine_bin/`). For **Lichess** you don't need to
calibrate - just run the UI and paste a board.

## Web UI (recommended)

```bash
streamlit run app.py
```

Opens a browser app where you can **drag-and-drop or paste** (Ctrl+V) a board
screenshot. Two tabs:

- **Calibrate (setup)** - drop a starting-position screenshot once to learn your
  piece set.
- **Analyze position** - drop/paste any board, pick side-to-move, and get the
  best move plus a rendered view of the recognized position and a Lichess
  analysis link.

The command-line tools below do the same thing without a browser.

## Command line

### Get the best move (Lichess works immediately)

```bash
python main.py board.png --turn w        # white to move
python main.py board.png --turn b        # black to move
python main.py board.png --fen-only      # just print the FEN
```

Orientation is detected automatically, so there's no flip flag.

### Calibrate for a different piece set (optional)

Only needed for non-cburnett sets (Chess.com, custom themes). Take a screenshot
of that site's **standard starting position** and:

```bash
python calibrate.py start_position.png    # orientation detected automatically
```

This overwrites `chessvision/templates.npz`. To restore the Lichess defaults:

```bash
python tools/build_default_templates.py
```

Example output:

```
FEN: r1bqk2r/pppp1ppp/2n2n2/2b1p3/2B1P3/2N2N2/PPPP1PPP/R1BQK2R w KQkq - 0 1
Best move: d3  (d2d3)
Evaluation: +0.12 (pawns, side to move)
Likely reply: a7a6
```

## Try it without a real screenshot

`tools/make_sample_board.py` renders any FEN to a PNG using only Pillow, so you
can exercise the whole pipeline offline:

```bash
python tools/make_sample_board.py --fen rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR --out samples/start.png
python calibrate.py samples/start.png --no-autocrop
python tools/make_sample_board.py --fen "r1bqk2r/pppp1ppp/2n2n2/2b1p3/2B1P3/2N2N2/PPPP1PPP/R1BQK2R" --out samples/pos.png
python main.py samples/pos.png --no-autocrop --turn w
```

## Options

| Flag | Meaning |
|------|---------|
| `--turn w\|b` | Side to move (default `w`) |
| `--no-autocrop` | Image is already cropped exactly to the board |
| `--movetime SECONDS` | Engine thinking time (default 1.0) |
| `--templates PATH` | Alternate template library |
| `--fen-only` | Print FEN, skip the engine |

## Limitations

A single still image can't convey everything a FEN needs, so:

- **Side to move** can't be seen in the image -> pass `--turn` (default white).
- **Orientation** is read from the coordinate labels. If your screenshot has no
  visible coordinates, it falls back to white-on-bottom (and, when possible,
  picks whichever orientation yields a legal position).
- **Castling rights** are assumed available when king and rook are on their
  home squares; **en passant** is not inferred.
- **Auto-crop** trims uniform margins/borders. If your screenshot has heavy
  decoration (side panels), crop to the board and use `--no-autocrop`.
- Templates are piece-set specific. Lichess (cburnett) is bundled; a wildly
  wrong or illegal recognized position from another site means you need to
  calibrate on that site's pieces.

## Layout

```
chessvision/
  detect.py      # screenshot -> 64 squares + orientation detection
  recognize.py   # calibrate templates + classify squares (background-invariant)
  fen.py         # squares -> FEN (+ castling inference)
  pipeline.py    # image -> recognized position with auto orientation
  engine.py      # download Stockfish, query best move
  render.py      # draw a position to PNG (used by the UI + sample tool)
  templates.npz  # bundled cburnett (Lichess) templates
calibrate.py     # build templates from a start-position screenshot (other sites)
main.py          # screenshot -> best move (CLI)
app.py           # Streamlit drag-and-drop / paste UI
tools/build_default_templates.py  # regenerate the bundled cburnett templates
tools/make_sample_board.py        # render a FEN to PNG for testing
```
