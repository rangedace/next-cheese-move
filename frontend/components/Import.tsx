import { useEffect, useRef, useState } from "react";
import { ScanLine, ClipboardPaste, Trash2 } from "lucide-react";
import { api } from "./model";
import { Button } from "./ui/button";
type Profile = { id: string; name: string };
type Recognition = {
  placement: string;
  confidence: number;
  orientation: string;
};
export function Import({
  accept,
  report,
  locked,
  onBusy,
}: {
  onBusy: (busy: boolean) => void;
  accept: (r: Recognition) => void;
  report: (s: string) => void;
  locked: boolean;
}) {
  const [file, updateFile] = useState<Blob | null>(null),
    [url, setUrl] = useState(""),
    [crop, setCrop] = useState(""),
    [orientation, orient] = useState("auto");
  const [profiles, list] = useState<Profile[]>([]),
    [profile, choose] = useState("default"),
    [name, setName] = useState(""),
    [busy, wait] = useState(false);
  const [dimensions, resize] = useState([1, 1]);
  const [x, y, side] = crop.split(",").map(Number);
  const picker = useRef<HTMLInputElement>(null),
    start = useRef<number[] | null>(null);
  useEffect(() => {
    api<Profile[]>("templates")
      .then((available) => {
        list(available);
        const neo = available.find(({ name }) =>
          /^chess[.]com\s*[–·-]\s*neo$/i.test(name),
        );
        if (neo) choose(neo.id);
      })
      .catch((e) => report(e.message));
  }, [report]);
  function setFile(f: Blob | null) {
    updateFile(f);
    setUrl(f ? URL.createObjectURL(f) : "");
    setCrop("");
  }
  useEffect(
    () => () => {
      if (url) URL.revokeObjectURL(url);
    },
    [url],
  );
  useEffect(() => {
    function paste(e: ClipboardEvent) {
      const f = e.clipboardData?.files[0];
      if (f) {
        e.preventDefault();
        setFile(f);
      }
    }
    window.addEventListener("paste", paste);
    return () => window.removeEventListener("paste", paste);
  }, []);
  async function pasted() {
    try {
      for (const item of await navigator.clipboard.read()) {
        const t = item.types.find((t) => t.startsWith("image/"));
        if (t) {
          setFile(await item.getType(t));
          return;
        }
      }
      report("Aucune image dans le presse-papiers");
    } catch {
      report("Utilisez Ctrl+V ou Cmd+V pour coller la capture.");
    }
  }
  async function run(calibrate: boolean) {
    if (!file) return;
    wait(true);
    onBusy(true);
    try {
      const q = new URLSearchParams({ profile, name, orientation, crop });
      if (calibrate) {
        const p = await api<Profile>("calibrate?" + q, {
          method: "POST",
          body: file,
        });
        list([...profiles, p]);
        choose(p.id);
        setName("");
        report("Profil enregistré");
      } else {
        accept(
          await api<Recognition>("recognize?" + q, {
            method: "POST",
            body: file,
          }),
        );
        setFile(null);
        setUrl("");
      }
    } catch (e) {
      report((e as Error).message);
    } finally {
      wait(false);
      onBusy(false);
    }
  }
  function coords(e: React.PointerEvent<HTMLImageElement>) {
    const el = e.currentTarget,
      b = el.getBoundingClientRect();
    return [
      Math.round(((e.clientX - b.left) * el.naturalWidth) / b.width),
      Math.round(((e.clientY - b.top) * el.naturalHeight) / b.height),
    ];
  }
  return (
    <div className="capture">
      <input
        hidden
        ref={picker}
        type="file"
        accept="image/png,image/jpeg,image/webp"
        onChange={(e) => {
          setFile(e.target.files?.[0] || null);
          e.target.value = "";
        }}
      />
      <div className="capture-actions">
        <Button
          disabled={locked}
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault();
            if (!locked) setFile(e.dataTransfer.files[0] || null);
          }}
          title="Parcourir ou déposer un PNG, JPEG ou WebP"
          onClick={() => picker.current?.click()}
        >
          <ScanLine size={16} /> Importer une capture
        </Button>
        <Button
          variant="ghost"
          disabled={locked}
          onClick={pasted}
          title="Ctrl+V ou ⌘V"
        >
          <ClipboardPaste size={16} /> Coller
        </Button>
      </div>
      {file && url && (
        <fieldset disabled={busy || locked}>
          <Button variant="default" onClick={() => run(false)}>
            {busy ? "Traitement…" : "Reconnaître les pièces"}
          </Button>
          <details>
            <summary>Profil et cadrage de la capture</summary>
            <p>Tracez un carré sur la capture pour ajuster le cadrage.</p>
            <div className="crop-preview">
              <img
                onLoad={(e) =>
                  resize([
                    e.currentTarget.naturalWidth,
                    e.currentTarget.naturalHeight,
                  ])
                }
                className="preview"
                alt="Capture à recadrer"
                src={url}
                draggable={false}
                onPointerDown={(e) => {
                  start.current = coords(e);
                  e.currentTarget.setPointerCapture(e.pointerId);
                }}
                onPointerCancel={() => {
                  start.current = null;
                }}
                onPointerUp={() => {
                  start.current = null;
                }}
                onPointerMove={(e) => {
                  if (!start.current) return;
                  const [a, b] = start.current,
                    [x, y] = coords(e),
                    s = Math.min(Math.abs(x - a), Math.abs(y - b));
                  if (s >= 64)
                    setCrop(
                      [x < a ? a - s : a, y < b ? b - s : b, s].join(","),
                    );
                }}
              />
              {side > 0 && (
                <i
                  aria-hidden="true"
                  style={{
                    left: (x / dimensions[0]) * 100 + "%",
                    top: (y / dimensions[1]) * 100 + "%",
                    width: (side / dimensions[0]) * 100 + "%",
                    height: (side / dimensions[1]) * 100 + "%",
                  }}
                />
              )}
            </div>
            <label>
              Cadrage en pixels
              <input
                value={crop}
                placeholder="Auto · x,y,côté"
                onChange={(e) => setCrop(e.target.value)}
              />
            </label>
            <label>
              Bas de la capture
              <select
                value={orientation}
                onChange={(e) => orient(e.target.value)}
              >
                <option value="auto">Automatique</option>
                <option value="white">Blancs</option>
                <option value="black">Noirs</option>
              </select>
            </label>
            <label>
              Jeu de pièces
              <select
                aria-label="Jeu de pièces"
                value={profile}
                onChange={(e) => choose(e.target.value)}
              >
                {profiles.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
            </label>
            {profile !== "default" && (
              <Button
                onClick={async () => {
                  try {
                    await api("templates/" + profile, { method: "DELETE" });
                    list(profiles.filter((p) => p.id !== profile));
                    choose("default");
                  } catch (e) {
                    report((e as Error).message);
                  }
                }}
              >
                <Trash2 size={14} /> Supprimer le profil
              </Button>
            )}
            <div className="calibration">
              <p>Utilisez la position initiale et vérifiez son orientation.</p>
              <input
                aria-label="Nom du profil"
                value={name}
                maxLength={64}
                placeholder="Nom du jeu de pièces"
                onChange={(e) => setName(e.target.value)}
              />
              <Button disabled={!name.trim()} onClick={() => run(true)}>
                Enregistrer le profil
              </Button>
            </div>
          </details>
        </fieldset>
      )}
    </div>
  );
}
