"use client";
import { useEffect, useRef, useState } from "react";
import { Chess, DEFAULT_POSITION, type Move, type Square } from "chess.js";
import {
  Activity,
  ArrowDownUp,
  ChevronLeft,
  ChevronRight,
  Copy,
  Cpu,
  History,
  Layers,
  Monitor,
  Palette,
  Play,
  RotateCcw,
  SlidersHorizontal,
  SquarePen,
  Sun,
  Trash2,
  Waypoints,
} from "lucide-react";
import { Board } from "../components/Board";
import { Import } from "../components/Import";
import { MoveList } from "../components/MoveList";
import { Button } from "../components/ui/button";
import {
  api,
  cells,
  colors,
  placement,
  score,
  square,
  type Entry,
  type Line,
  type Settings,
  type System,
} from "../components/model";

const initial: Settings = {
  threads: 2,
  hash_mb: 256,
  depth: 20,
  multipv: 3,
  seconds: 5,
};
const labels: Record<keyof Settings, string> = {
  threads: "Threads",
  hash_mb: "Hash (Mo)",
  depth: "Profondeur",
  multipv: "Variantes",
  seconds: "Temps (s)",
};
const modes = [
  ["Rapide", 1, 20, 1],
  ["Standard", 5, 20, 3],
  ["Approfondi", 30, 30, 3],
] as const;
const mins = { threads: 1, hash_mb: 32, depth: 10, multipv: 1, seconds: 1 };
const tabs = ["Atelier", "Historique", "Système"] as const;
const icons = [Layers, History, Monitor];
const castling = [
  ["K", "Blancs · petit roque"],
  ["Q", "Blancs · grand roque"],
  ["k", "Noirs · petit roque"],
  ["q", "Noirs · grand roque"],
] as const;

export default function Studio() {
  const [tab, setTab] = useState<string>("Atelier"),
    [light, theme] = useState(false),
    [fen, setFen] = useState(DEFAULT_POSITION),
    [flipped, flip] = useState(false);
  const [editing, edit] = useState(false),
    [brush, paint] = useState("P"),
    [selected, select] = useState(""),
    [moves, setMoves] = useState<Move[]>([]);
  const [ply, setPly] = useState(0);
  const [greenBoard, setGreenBoard] = useState(true);
  const game = useRef(new Chess()),
    stream = useRef<EventSource | null>(null),
    turnPicker = useRef<HTMLSelectElement>(null);
  const [sys, system] = useState<System | null>(null),
    [settings, configure] = useState(initial),
    [entries, history] = useState<Entry[]>([]),
    [offset, page] = useState(0);
  const [lines, result] = useState<Line[]>([]),
    [job, setJob] = useState(""),
    [pending, wait] = useState(false),
    [notice, report] = useState(""),
    [analysisError, setAnalysisError] = useState(""),
    [confidence, conf] = useState<number | null>(null);
  const [promotion, promote] = useState<{ from: string; to: string } | null>(
    null,
  );
  const [recognizing, setRecognizing] = useState(false);
  const locked = !!job || pending || recognizing;
  useEffect(() => {
    Promise.all([api<System>("system"), api<Settings>("settings")])
      .then(([s, p]) => {
        system(s);
        configure(p);
        theme(localStorage.getItem("theme") === "light");
        setGreenBoard(localStorage.getItem("board-theme") !== "classic");
      })
      .catch((e) => report(e.message));
    return () => stream.current?.close();
  }, []);
  useEffect(() => {
    if (tab === "Historique")
      api<Entry[]>("history?offset=" + offset)
        .then(history)
        .catch((e) => report(e.message));
    if (tab === "Système") {
      const load = () =>
        api<System>("system")
          .then(system)
          .catch((e) => report(e.message));
      load();
      const t = setInterval(load, 3000);
      return () => clearInterval(t);
    }
  }, [tab, offset]);
  const fields = fen.split(" "),
    top = lines[0];
  function loadFen(value: string, board = new Chess(value)) {
    game.current = board;
    setFen(value);
    setMoves([]);
    setPly(0);
    result([]);
    select("");
    edit(false);
    conf(null);
    promote(null);
    setAnalysisError("");
  }
  function move(from: string, to: string, piece?: string) {
    if (locked || editing || !from || !to) return;
    try {
      const g = game.current;
      if (
        !piece &&
        g
          .moves({ square: from as Square, verbose: true })
          .some((m) => m.to === to && m.promotion)
      ) {
        promote({ from, to });
        return;
      }
      const played = g.move({ from, to, promotion: piece || "q" });
      setFen(g.fen());
      if (moves[ply]?.lan !== played.lan) {
        setMoves([...moves.slice(0, ply), played]);
      }
      setPly(ply + 1);
      result([]);
      select("");
      promote(null);
      report("");
    } catch {
      report("Ce coup est illégal.");
      select("");
    }
  }
  function review(target: number) {
    if (
      locked ||
      editing ||
      target === ply ||
      target < 0 ||
      target > moves.length
    )
      return;
    const board = game.current;
    for (let index = ply; index > target; index--) board.undo();
    for (let index = ply; index < target; index++) board.move(moves[index]);
    setPly(target);
    setFen(board.fen());
    result([]);
    select("");
    promote(null);
    report("");
    setAnalysisError("");
  }
  function click(s: string) {
    if (locked) return;
    const grid = cells(fields[0]),
      i = grid.findIndex((_, n) => square(n) === s);
    if (editing) {
      grid[i] = brush;
      setFen([placement(grid), ...fields.slice(1)].join(" "));
      return;
    }
    if (selected === s) {
      select("");
      return;
    }
    if (game.current.get(s as Square)?.color === game.current.turn()) select(s);
    else if (selected) move(selected, s);
  }
  function field(index: number, value: string) {
    const next = [...fields];
    next[index] = value;
    setFen(next.join(" "));
    setAnalysisError("");
  }
  async function run(
    benchmark = false,
    value = fen,
    opts = settings,
    draft = false,
  ) {
    const showError = benchmark ? report : setAnalysisError;
    wait(true);
    report("");
    setAnalysisError("");
    try {
      const position = draft ? new Chess(value) : undefined;
      const { id } = await api<{ id: string }>(
        benchmark ? "system/benchmark" : "analyze",
        {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: benchmark
            ? undefined
            : JSON.stringify({ fen: value, settings: opts }),
        },
      );
      if (position) loadFen(value, position);
      setJob(id);
      if (!benchmark) result([]);
      const es = new EventSource("/api/analyze/" + id + "/stream");
      stream.current = es;
      es.onmessage = (e) => {
        const data = JSON.parse(e.data);
        if (!benchmark) result(data.lines);
        if (data.status !== "running") {
          es.close();
          setJob("");
          if (data.error) showError(data.error);
          api<System>("system")
            .then(system)
            .catch((e) => report(e.message));
        }
      };
      es.onerror = () => {
        es.close();
        setJob("");
        showError(
          "Flux interrompu. Consultez l’historique à la fin du calcul.",
        );
      };
    } catch (e) {
      showError((e as Error).message);
    } finally {
      wait(false);
    }
  }
  function launchAnalysis() {
    if (editing && fields[1] === "?") {
      setAnalysisError("Choisissez le joueur au trait pour lancer l’analyse.");
      turnPicker.current?.focus();
      return;
    }
    void run(false, fen, settings, editing);
  }
  function startEdit() {
    if (editing) {
      try {
        loadFen(fen);
        report("Position validée");
      } catch {
        setAnalysisError(
          "Vérifiez les pièces et les paramètres de la position.",
        );
      }
      return;
    }
    edit(true);
    select("");
    result([]);
    promote(null);
  }
  function exportPgn() {
    const line = new Chess(moves[0].before);
    for (const move of moves) line.move(move);
    const u = URL.createObjectURL(
      new Blob([line.pgn()], { type: "application/x-chess-pgn" }),
    );
    const a = document.createElement("a");
    a.href = u;
    a.download = "chessvision.pgn";
    a.click();
    setTimeout(() => URL.revokeObjectURL(u), 500);
  }
  const activeMode = modes.find(
    ([, s, d, m]) =>
      settings.seconds === Math.min(s, sys?.limits.seconds ?? 30) &&
      settings.depth === Math.min(d, sys?.limits.depth ?? 30) &&
      settings.multipv === m,
  )?.[0];
  const whiteShare = top
    ? top.mate !== null
      ? top.mate > 0
        ? 98
        : 2
      : 50 + 47 * Math.tanh((top.cp || 0) / 400)
    : 50;
  return (
    <div className={"shell " + (light ? "light" : "")}>
      <header>
        <div className="top">
          <button className="brand" onClick={() => setTab("Atelier")}>
            <span className="mark">♞</span>Chess<span>Vision</span>
          </button>
          <nav>
            {tabs.map((t, i) => {
              const Icon = icons[i];
              return (
                <button
                  key={t}
                  className={t === tab ? "active" : ""}
                  onClick={() => setTab(t)}
                >
                  <Icon size={16} />
                  {t}
                </button>
              );
            })}
          </nav>
          <button
            title="Changer de thème"
            aria-label="Changer de thème"
            className="theme"
            onClick={() => {
              theme(!light);
              localStorage.setItem("theme", light ? "dark" : "light");
            }}
          >
            <Sun size={19} />
          </button>
        </div>
      </header>
      <main>
        <div className="page-title">
          <div>
            <p className="eyebrow">
              <span className="dot" /> {sys?.stockfish || "Moteur local"}
            </p>
            <h1>{tab === "Atelier" ? "Atelier d’analyse" : tab}</h1>
          </div>
          {tab === "Atelier" && (
            <span className="turn">
              <i className={fields[1] === "b" ? "black" : ""} />
              {fields[1] === "w"
                ? "Trait aux blancs"
                : fields[1] === "b"
                  ? "Trait aux noirs"
                  : "Trait à confirmer"}
            </span>
          )}
        </div>
        {notice && (
          <div role="status" className="notice">
            {notice}
            <button onClick={() => report("")} aria-label="Fermer">
              ×
            </button>
          </div>
        )}
        {tab === "Atelier" && (
          <div className="workspace">
            <article aria-label="Échiquier">
              <div className="boardwrap">
                <div
                  className={"meter " + (flipped ? "reverse" : "")}
                  title={"Évaluation côté blancs " + score(top)}
                >
                  <i style={{ height: whiteShare + "%" }} />
                </div>
                <Board
                  fen={fen}
                  flipped={flipped}
                  green={greenBoard}
                  selected={selected}
                  lastMove={editing ? undefined : moves[ply - 1]}
                  lines={lines}
                  click={click}
                  move={move}
                />
              </div>
              {!editing && moves.length > 0 && (
                <div
                  className="review-controls"
                  role="group"
                  aria-label="Navigation dans les coups"
                >
                  <Button
                    aria-label="Coup précédent"
                    title="Coup précédent"
                    disabled={locked || ply === 0}
                    onClick={() => review(ply - 1)}
                  >
                    <ChevronLeft size={18} />
                  </Button>
                  <span>
                    {ply === 0 ? "Position de départ" : moves[ply - 1].san} ·{" "}
                    {ply}/{moves.length}
                  </span>
                  <Button
                    aria-label="Coup suivant"
                    title="Coup suivant"
                    disabled={locked || ply === moves.length}
                    onClick={() => review(ply + 1)}
                  >
                    <ChevronRight size={18} />
                  </Button>
                </div>
              )}
              <div className="toolbar">
                <Button variant="ghost" onClick={() => flip(!flipped)}>
                  <ArrowDownUp size={16} /> Inverser
                </Button>
                <Button variant="ghost" disabled={locked} onClick={startEdit}>
                  <SquarePen size={16} />
                  {editing ? "Terminer l’édition" : "Éditer"}
                </Button>
                <Button
                  variant="ghost"
                  disabled={locked}
                  onClick={() => {
                    loadFen(DEFAULT_POSITION);
                    report("");
                  }}
                >
                  <RotateCcw size={16} /> Réinitialiser
                </Button>
                <Button
                  variant="ghost"
                  aria-pressed={greenBoard}
                  onClick={() => {
                    setGreenBoard(!greenBoard);
                    localStorage.setItem(
                      "board-theme",
                      greenBoard ? "classic" : "green",
                    );
                  }}
                >
                  <Palette size={16} /> Échiquier vert
                </Button>
              </div>
              {promotion && (
                <div className="panel">
                  <h2>Promotion</h2>
                  {["q", "r", "b", "n"].map((p, i) => (
                    <Button
                      key={p}
                      onClick={() => move(promotion.from, promotion.to, p)}
                    >
                      {["Dame", "Tour", "Fou", "Cavalier"][i]}
                    </Button>
                  ))}
                </div>
              )}
            </article>
            <aside className="analysis-controls">
              <section className="panel engine">
                <Import
                  onBusy={setRecognizing}
                  locked={locked}
                  report={report}
                  accept={(r) => {
                    setFen(r.placement + " ? - - 0 1");
                    flip(r.orientation === "black");
                    edit(true);
                    conf(r.confidence);
                    setMoves([]);
                    setPly(0);
                    select("");
                    result([]);
                    promote(null);
                    setAnalysisError("");
                    report("");
                  }}
                />

                <div className="section-title">
                  <Cpu size={19} />
                  <h2>Analyse Stockfish</h2>
                  {job && <span className="status">Calcul</span>}
                </div>
                {editing && (
                  <div className="position-options">
                    {confidence !== null && (
                      <p>
                        Reconnaissance · score heuristique{" "}
                        {Math.round(confidence * 100)} %. Vérifiez les pièces.
                      </p>
                    )}
                    <label className="turn-picker">
                      Trait
                      <select
                        aria-label="Trait"
                        ref={turnPicker}
                        value={fields[1]}
                        disabled={locked}
                        onChange={(event) => {
                          const next = [...fields];
                          next[1] = event.target.value;
                          next[3] = "-";
                          setFen(next.join(" "));
                          setAnalysisError("");
                        }}
                      >
                        <option value="?">Choisir Blancs ou Noirs</option>
                        <option value="w">Blancs</option>
                        <option value="b">Noirs</option>
                      </select>
                    </label>
                    <details>
                      <summary>Roque et prise en passant</summary>
                      {confidence !== null && (
                        <p>À l’import, ces droits sont réglés sur « aucun ».</p>
                      )}
                      <fieldset disabled={locked} className="castling">
                        <legend>Droits de roque</legend>
                        {castling.map(([flag, label]) => (
                          <label key={flag}>
                            <input
                              type="checkbox"
                              checked={fields[2].includes(flag)}
                              onChange={(event) => {
                                const rights = castling
                                  .map(([right]) => right)
                                  .filter((right) =>
                                    right === flag
                                      ? event.target.checked
                                      : fields[2].includes(right),
                                  );
                                field(2, rights.join("") || "-");
                              }}
                            />
                            {label}
                          </label>
                        ))}
                      </fieldset>
                      <label className="turn-picker">
                        En passant
                        <select
                          aria-label="En passant"
                          disabled={locked || fields[1] === "?"}
                          value={fields[3]}
                          onChange={(event) => field(3, event.target.value)}
                        >
                          <option value="-">Aucune case</option>
                          {[..."abcdefgh"].map((file) => {
                            const target =
                              file + (fields[1] === "b" ? "3" : "6");
                            return <option key={target}>{target}</option>;
                          })}
                        </select>
                      </label>
                    </details>
                  </div>
                )}
                {analysisError && (
                  <p className="analysis-error" role="alert">
                    {analysisError}
                  </p>
                )}
                {job ? (
                  <Button
                    variant="default"
                    onClick={() =>
                      api("analyze/" + job, { method: "DELETE" }).catch((e) =>
                        setAnalysisError(e.message),
                      )
                    }
                  >
                    Arrêter l’analyse
                  </Button>
                ) : (
                  <Button
                    variant="default"
                    disabled={pending || recognizing || !!promotion}
                    onClick={launchAnalysis}
                  >
                    <Play size={16} fill="currentColor" />{" "}
                    {pending ? "Démarrage…" : "Lancer l’analyse"}
                  </Button>
                )}
                {editing && (
                  <details className="piece-editor" open={confidence === null}>
                    <summary>Éditeur de position</summary>
                    <p>Choisissez une pièce puis touchez sa case.</p>
                    <div className="palette">
                      {[..."KQRBNPkqrbnp."].map((p) => (
                        <button
                          key={p}
                          className={brush === p ? "chosen" : ""}
                          aria-pressed={brush === p}
                          disabled={locked}
                          aria-label={"Pinceau " + p}
                          onClick={() => paint(p)}
                        >
                          {p === "." ? (
                            "×"
                          ) : (
                            <img
                              alt={p}
                              src={
                                "/pieces/" +
                                (p === p.toUpperCase() ? "w" : "b") +
                                p.toLowerCase() +
                                ".svg"
                              }
                            />
                          )}
                        </button>
                      ))}
                    </div>
                  </details>
                )}
                <div className="seg">
                  {modes.map(([n, s, d, m]) => (
                    <button
                      className={activeMode === n ? "on" : ""}
                      aria-pressed={activeMode === n}
                      key={n}
                      disabled={locked}
                      onClick={() =>
                        configure({
                          ...settings,
                          seconds: Math.min(s, sys?.limits.seconds ?? 30),
                          depth: Math.min(d, sys?.limits.depth ?? 30),
                          multipv: m,
                        })
                      }
                    >
                      {n}
                    </button>
                  ))}
                </div>
                <div className="budget">
                  <span>
                    Budget <b>{settings.seconds} s</b>
                  </span>
                  <span>
                    Profondeur cible <b>{settings.depth}</b>
                  </span>
                </div>
                <details>
                  <summary>
                    <SlidersHorizontal size={15} /> Paramètres du moteur
                  </summary>
                  <div className="settings">
                    {(Object.keys(labels) as (keyof Settings)[]).map((k) => (
                      <label key={k}>
                        {labels[k]}
                        <input
                          type="number"
                          disabled={locked}
                          min={mins[k]}
                          max={sys?.limits[k]}
                          value={settings[k]}
                          onChange={(e) =>
                            configure({
                              ...settings,
                              [k]: Number(e.target.value),
                            })
                          }
                        />
                      </label>
                    ))}
                  </div>
                  <Button
                    onClick={() =>
                      api("settings", {
                        method: "PUT",
                        headers: { "content-type": "application/json" },
                        body: JSON.stringify(settings),
                      })
                        .then(() => report("Préférences enregistrées"))
                        .catch((e) => report(e.message))
                    }
                  >
                    Enregistrer les préférences
                  </Button>
                </details>
              </section>
              <section className="panel">
                <div className="section-title">
                  <Waypoints size={18} />
                  <h2>Variantes principales</h2>
                  <span className="count">{lines.length}</span>
                </div>
                {lines.length ? (
                  <>
                    <p>
                      Classées pour les {fields[1] === "b" ? "Noirs" : "Blancs"}{" "}
                      au trait. Score côté blancs, en pions.
                    </p>
                    {lines.map((l) => (
                      <div
                        className="variation"
                        key={l.rank}
                        style={{ borderColor: colors[l.rank - 1] }}
                      >
                        <strong
                          className="variation-rank"
                          style={{ color: colors[l.rank - 1] }}
                        >
                          #{l.rank}
                        </strong>{" "}
                        <b>{score(l)}</b> {l.san}
                      </div>
                    ))}
                    <p>
                      Un score positif favorise les Blancs, un score négatif
                      favorise les Noirs. M indique un mat forcé.
                    </p>
                  </>
                ) : (
                  <div className="empty">
                    <Activity size={21} />
                    <span>Lancez le moteur pour explorer les suites.</span>
                  </div>
                )}
                {top && (
                  <p className="metrics">
                    Prof. {top.depth} · {top.nodes.toLocaleString("fr")} nœuds ·{" "}
                    {top.nps.toLocaleString("fr")} NPS · {top.seconds} s ·{" "}
                    {top.cp ?? "—"} cp côté blancs
                  </p>
                )}
              </section>
            </aside>
            <div className="position-extras">
              <div className="notation">
                <label htmlFor="fen">Position FEN</label>
                <div>
                  <input
                    id="fen"
                    key={fen}
                    defaultValue={fen}
                    disabled={locked}
                    onKeyDown={(e) => {
                      if (e.key === "Enter") {
                        try {
                          loadFen(e.currentTarget.value);
                        } catch {
                          report("FEN invalide");
                        }
                      }
                    }}
                    onBlur={(e) => {
                      if (e.target.value !== fen)
                        try {
                          loadFen(e.target.value);
                        } catch {
                          report("FEN invalide");
                          e.target.value = fen;
                        }
                    }}
                  />
                  <button
                    title="Copier le FEN"
                    onClick={() =>
                      navigator.clipboard
                        .writeText(fen)
                        .then(() => report("FEN copié"))
                        .catch(() =>
                          report("Sélectionnez le FEN pour le copier."),
                        )
                    }
                  >
                    <Copy size={17} />
                  </button>
                </div>
              </div>
              {!editing && moves.length > 0 && (
                <MoveList
                  moves={moves}
                  ply={ply}
                  locked={locked}
                  review={review}
                  download={exportPgn}
                />
              )}
            </div>
          </div>
        )}
        {tab === "Historique" && (
          <section className="panel">
            <h2>Analyses enregistrées</h2>
            {entries.length === 0 && <p>Aucune analyse sur cette page.</p>}
            {entries.map((e) => (
              <div key={e.id} className="record">
                <div>
                  <strong>{e.result[0]?.san}</strong>
                  <p>
                    {e.created} UTC · {score(e.result[0])}
                  </p>
                  <code>{e.fen}</code>
                </div>
                <Button
                  disabled={locked}
                  onClick={() => {
                    loadFen(e.fen);
                    result(e.result);
                    configure(e.settings);
                    setTab("Atelier");
                  }}
                >
                  Ouvrir <ChevronRight size={14} />
                </Button>
                <Button
                  disabled={locked}
                  onClick={() => {
                    loadFen(e.fen);
                    configure(e.settings);
                    setTab("Atelier");
                    run(false, e.fen, e.settings);
                  }}
                >
                  Relancer
                </Button>
                <Button
                  aria-label="Supprimer l’analyse"
                  onClick={() =>
                    api("history/" + e.id, { method: "DELETE" })
                      .then(() => history(entries.filter((x) => x.id !== e.id)))
                      .catch((e) => report(e.message))
                  }
                >
                  <Trash2 size={15} />
                </Button>
              </div>
            ))}
            <Button disabled={!offset} onClick={() => page(offset - 50)}>
              Précédent
            </Button>
            <Button
              disabled={entries.length < 50}
              onClick={() => page(offset + 50)}
            >
              Suivant
            </Button>
          </section>
        )}
        {tab === "Système" && sys && (
          <section className="panel system">
            <h2>Ressources du serveur</h2>
            {Object.entries({
              Backend: "En ligne",
              Moteur: sys.stockfish,
              Architecture: sys.arch,
              "Threads disponibles": sys.cpu,
              "Mémoire disponible":
                sys.available_mb + " / " + sys.memory_mb + " Mo",
              "Analyses actives": sys.active,
              Benchmark: sys.benchmark
                ? sys.benchmark.nps.toLocaleString("fr") +
                  " NPS · profondeur " +
                  sys.benchmark.depth
                : "Non exécuté",
            }).map(([k, v]) => (
              <div key={k}>
                <span>{k}</span>
                <strong>{v}</strong>
              </div>
            ))}
            <Button disabled={locked} onClick={() => run(true)}>
              <Cpu size={16} />
              {locked ? "Calcul en cours…" : "Lancer le benchmark"}
            </Button>
          </section>
        )}
      </main>
    </div>
  );
}
