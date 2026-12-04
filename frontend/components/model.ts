export type Settings = {
  threads: number;
  hash_mb: number;
  depth: number;
  multipv: number;
  seconds: number;
};
export type Line = {
  rank: number;
  cp: number | null;
  mate: number | null;
  san: string;
  move: string;
  depth: number;
  nodes: number;
  nps: number;
  seconds: number;
};
export type System = {
  cpu: number;
  available_mb: number;
  memory_mb: number;
  arch: string;
  stockfish: string;
  limits: Settings;
  active: number;
  benchmark: Line | null;
};
export type Entry = {
  id: string;
  created: string;
  fen: string;
  settings: Settings;
  result: Line[];
};
export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch("/api/" + path, { cache: "no-store", ...init });
  const data = await r.json();
  if (!r.ok)
    throw Error(
      typeof data.detail === "string"
        ? data.detail
        : "Paramètres invalides ou service indisponible",
    );
  return data;
}
export function cells(placement: string) {
  return [
    ...placement
      .replaceAll("/", "")
      .replace(/[1-8]/g, (n) => ".".repeat(Number(n))),
  ];
}
export function placement(values: string[]) {
  return Array.from({ length: 8 }, (_, r) =>
    values
      .slice(r * 8, r * 8 + 8)
      .join("")
      .replace(/\.+/g, (v) => String(v.length)),
  ).join("/");
}
export function square(i: number) {
  return "abcdefgh"[i % 8] + String(8 - Math.floor(i / 8));
}
export function score(line?: Line) {
  if (!line) return "—";
  if (line.mate !== null) return "M" + (line.mate > 0 ? "+" : "") + line.mate;
  return ((line.cp || 0) >= 0 ? "+" : "") + ((line.cp || 0) / 100).toFixed(2);
}
export const colors = ["#48bea0", "#e1aa64", "#829ddd", "#d18eab", "#98a966"];
