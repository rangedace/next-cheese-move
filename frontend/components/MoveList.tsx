import type { Move } from "chess.js";
import { Download } from "lucide-react";
import { Button } from "./ui/button";

function MoveNotation({ move }: { move?: Move }) {
  if (!move) return "—";
  return (
    <span className="move-notation">
      {move.piece !== "p" && (
        <img src={`/pieces/${move.color}${move.piece}.svg`} alt="" />
      )}
      {move.san}
    </span>
  );
}

export function MoveList({
  moves,
  ply,
  locked,
  review,
  download,
}: {
  moves: Move[];
  ply: number;
  locked: boolean;
  review: (target: number) => void;
  download: () => void;
}) {
  const rows = new Map<
    string,
    Partial<Record<Move["color"], { move: Move; ply: number }>>
  >();
  for (const [index, move] of moves.entries()) {
    const number = move.before.split(" ")[5];
    const row = rows.get(number) ?? {};
    row[move.color] = { move, ply: index + 1 };
    rows.set(number, row);
  }

  return (
    <section className="panel move-list" aria-labelledby="move-list-title">
      <div className="move-list-heading">
        <h2 id="move-list-title">Coups joués</h2>
        <Button onClick={download}>
          <Download size={15} /> Exporter le PGN
        </Button>
      </div>
      <table>
        <thead>
          <tr>
            <th scope="col">N°</th>
            <th scope="col">Blancs</th>
            <th scope="col">Noirs</th>
          </tr>
        </thead>
        <tbody>
          {Array.from(rows, ([number, row]) => (
            <tr key={number}>
              <th scope="row">{number}</th>
              {[row.w, row.b].map((entry, index) => (
                <td key={index}>
                  {entry ? (
                    <button
                      type="button"
                      className="move-jump"
                      aria-current={entry.ply === ply ? "step" : undefined}
                      disabled={locked}
                      onClick={() => review(entry.ply)}
                    >
                      <MoveNotation move={entry.move} />
                    </button>
                  ) : (
                    "—"
                  )}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
