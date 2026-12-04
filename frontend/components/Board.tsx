import { cells, colors, square, type Line } from "./model";
export function Board({
  fen,
  flipped,
  green,
  selected,
  lastMove,
  lines,
  click,
  move,
}: {
  fen: string;
  flipped: boolean;
  green: boolean;
  selected: string;
  lastMove?: { from: string; to: string };
  lines: Line[];
  click: (s: string) => void;
  move: (a: string, b: string) => void;
}) {
  const pieces = cells(fen.split(" ")[0]);
  const ids = pieces.map((_, i) => (flipped ? 63 - i : i));
  function point(name: string) {
    const i = ids.findIndex((n) => square(n) === name);
    return [(i % 8) + 0.5, Math.floor(i / 8) + 0.5];
  }
  return (
    <div className={green ? "board board-green" : "board"}>
      {ids.map((n, i) => {
        const p = pieces[n],
          name = square(n);
        return (
          <button
            key={name}
            aria-label={name + " " + (p === "." ? "vide" : p)}
            className={
              "cell " +
              ((Math.floor(i / 8) + (i % 8)) % 2 ? "brown" : "cream") +
              (lastMove?.from === name || lastMove?.to === name
                ? " last-move"
                : "") +
              (selected === name ? " selected" : "")
            }
            draggable={p !== "."}
            onDragStart={(e) => e.dataTransfer.setData("text/plain", name)}
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              move(e.dataTransfer.getData("text/plain"), name);
            }}
            onClick={() => click(name)}
          >
            {i % 8 === 0 && <small>{name[1]}</small>}
            {i >= 56 && <small className="file">{name[0]}</small>}
            {p !== "." && (
              <img
                draggable={false}
                alt=""
                src={
                  "/pieces/" +
                  (p === p.toUpperCase() ? "w" : "b") +
                  p.toLowerCase() +
                  ".svg"
                }
              />
            )}
          </button>
        );
      })}
      <svg className="arrows" viewBox="0 0 8 8" aria-hidden="true">
        {lines.map((l) => {
          const [x, y] = point(l.move.slice(0, 2)),
            [tx, ty] = point(l.move.slice(2, 4));
          const angle = (Math.atan2(ty - y, tx - x) * 180) / Math.PI,
            dist = Math.hypot(tx - x, ty - y);
          return (
            <path
              key={l.rank}
              transform={`translate(${x} ${y}) rotate(${angle})`}
              d={`M .12 -.065 H ${dist - 0.35} V -.17 L ${dist - 0.06} 0 L ${dist - 0.35} .17 V .065 H .12 Z`}
              fill={colors[l.rank - 1]}
              opacity=".87"
            />
          );
        })}
      </svg>
    </div>
  );
}
