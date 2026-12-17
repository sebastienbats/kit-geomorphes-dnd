import { useEffect, useRef, useState, useCallback } from "react";
import { j, post, rotEdges, formatEdges } from "./api";

const CELL = 72;
const MARG = 12;

// ---------------------------------------------------------------------------
// Configuration des champs du formulaire (label + aide cliquable)
// ---------------------------------------------------------------------------
const FIELDS = [
  { key: "name", label: "Nom du monde", type: "text", placeholder: "Aeloria",
    help: "Un nom pour retrouver votre carte dans la bibliothèque à gauche. Laissez vide pour un nom automatique « Monde <graine> »." },
  { key: "seed", label: "Graine (seed)", type: "number", placeholder: "aléatoire",
    help: "Nombre entier qui détermine TOUT le monde de façon reproductible. La même graine redonne exactement la même carte. Vide = graine aléatoire." },
  { key: "w", label: "Largeur (colonnes)", type: "number", placeholder: "11",
    help: "Nombre de colonnes de tuiles. 11 ≈ une région ; 20+ ≈ un continent. Plus grand = génération plus longue." },
  { key: "h", label: "Hauteur (lignes)", type: "number", placeholder: "8",
    help: "Nombre de lignes de tuiles. Une grille 11×8 = 88 cases à raccord compatible." },
  { key: "royaumes", label: "Royaumes", type: "number", placeholder: "4",
    help: "Nombre de puissances générées : capitales, blasons, frontières, péages. 3 à 6 conseillé." },
  { key: "ans", label: "Années de chronique", type: "number", placeholder: "8",
    help: "Durée simulée : combien d'années la carte évolue (guerres, péages détruits, routes déviées). Sert à l'onglet Dynamique." },
];

// ---------------------------------------------------------------------------
// Configuration des calques de la carte
// ---------------------------------------------------------------------------
const LAYERS = [
  { key: "bords", label: "Frontières",
    desc: "Lignes pointillées rouges entre les royaumes.",
    help: "Affiche/masque les tracés de frontières politiques (dérivés des tuiles voisines de royaumes différents)." },
  { key: "peages", label: "Péages",
    desc: "Brun = actif · noir = détruit · rouge = fermé · blanc = franc.",
    help: "Postes de contrôle aux passages de frontière. La couleur reflète l'état dynamique (destruction, embargo, révolte) issu de la chronique." },
  { key: "quetes", label: "Quêtes",
    desc: "Épingles 📍 sur le lieu de départ de chaque quête.",
    help: "Positionne les quêtes générées (branchées sur péages, guerres, donjons) directement sur la carte." },
];

// ---------------------------------------------------------------------------
// Composants UI de base
// ---------------------------------------------------------------------------
const Btn = ({ className = "", children, ...props }: any) => (
  <button
    {...props}
    className={`px-3 py-1.5 rounded bg-amber-700 hover:bg-amber-600 text-sm ${className}`}
  >
    {children}
  </button>
);

const Card = ({ title, children }: any) => (
  <div className="bg-stone-800 rounded-lg p-3 border border-stone-700">
    <div className="text-amber-400 font-semibold mb-2">{title}</div>
    {children}
  </div>
);

// Bulle d'aide cliquable (toggle au clic, se ferme au clic ailleurs)
function Help({ text }: { text: string }) {
  const [open, setOpen] = useState(false);
  return (
    <span className="relative inline-block align-middle">
      <button
        type="button"
        onClick={(e) => { e.stopPropagation(); setOpen((o) => !o); }}
        onBlur={() => setTimeout(() => setOpen(false), 150)}
        className="w-4 h-4 rounded-full bg-stone-600 hover:bg-amber-600 text-stone-100 text-[10px] leading-none font-bold"
        title="Aide"
      >
        ?
      </button>
      {open && (
        <div className="absolute z-50 top-5 left-0 w-56 bg-stone-950 border border-amber-600 rounded p-2 text-[11px] text-stone-200 shadow-xl">
          {text}
        </div>
      )}
    </span>
  );
}

// Titre de bloc avec bulle d'aide intégrée
const H = ({ label, help }: { label: string; help: string }) => (
  <span className="flex items-center gap-1">
    {label}
    <Help text={help} />
  </span>
);

// ---------------------------------------------------------------------------
// App principal
// ---------------------------------------------------------------------------
export default function App() {
  const [worlds, setWorlds] = useState<any[]>([]);
  const [wid, setWid] = useState<string | null>(null);
  const [tab, setTab] = useState("carte");
  const [job, setJob] = useState<any>(null);
  const [exportJobs, setExportJobs] = useState<Record<string, any>>({});
  const jobWidRef = useRef<string | null>(null);

  const refresh = useCallback(() => j("/api/worlds").then(setWorlds), []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  // ANTI-POLLING INFINI : dépend de job_id et job.status
  useEffect(() => {
    if (!job || !job.job_id) return;
    if (job.status === "done" || job.status === "error") return;

    const t = setInterval(async () => {
      try {
        const s = await j("/api/jobs/" + job.job_id);
        setJob((prev: any) => (prev ? { ...prev, ...s } : s));
        if (s.status === "done" || s.status === "error") {
          clearInterval(t);
          refresh();
          if (s.status === "done" && jobWidRef.current) setWid(jobWidRef.current);
        }
      } catch (e) {
        clearInterval(t);
      }
    }, 900);
    return () => clearInterval(t);
  }, [job?.job_id, job?.status, refresh]);

  // Polling pour les jobs d'export (atlas/foundry)
  useEffect(() => {
    const active = Object.entries(exportJobs).filter(
      ([, ej]) => ej && ej.status !== "done" && ej.status !== "error"
    );
    if (active.length === 0) return;

    const t = setInterval(async () => {
      const updates: Record<string, any> = {};
      for (const [key, ej] of active) {
        try {
          const s = await j("/api/jobs/" + ej.job_id);
          updates[key] = { ...ej, ...s };
        } catch (e) {
          updates[key] = { ...ej, status: "error", stage: "erreur réseau" };
        }
      }
      setExportJobs((prev) => ({ ...prev, ...updates }));
    }, 900);
    return () => clearInterval(t);
  }, [exportJobs]);

  const create = async (f: any) => {
    try {
      const r = await post("/api/worlds", f);
      jobWidRef.current = r.world_id;
      setJob({ ...r, status: "running", stage: "initialisation", pct: 0 });
    } catch (e) {
      console.error("Erreur création monde :", e);
    }
  };

  const current = worlds.find((w) => w.id === wid);

  return (
    <div className="h-screen flex flex-col">
      <header className="flex items-center gap-3 px-4 py-2 bg-stone-950 border-b border-stone-700">
        <span className="text-amber-400 font-bold text-lg">🗺️ Kit Géomorphes — Atelier</span>
        <nav className="flex gap-1 ml-6">
          {["carte", "dynamique", "rencontres", "quetes", "interieur", "atlas", "heraldique", "audit"].map((t) => (
            <button
              key={t}
              onClick={() => setTab(t)}
              className={`px-3 py-1 rounded text-sm ${
                tab === t ? "bg-amber-700" : "hover:bg-stone-800"
              }`}
            >
              {t}
            </button>
          ))}
        </nav>
        <span className="ml-auto text-xs text-stone-400">
          {wid ? (current?.name || "monde " + wid.slice(0, 6)) : ""}
        </span>
      </header>
      <div className="flex flex-1 overflow-hidden">
        <aside className="w-72 border-r border-stone-700 p-3 overflow-y-auto space-y-3">
          <NewWorld onCreate={create} />
          {job && typeof job === "object" && job.status && (
            <div className="text-xs bg-stone-800 p-2 rounded">
              {job.status === "error" ? (
                <span className="text-red-400">❌ {job.stage}</span>
              ) : (
                <>
                  <span>⏳ {job.stage}</span>
                  <div className="h-1 bg-stone-700 mt-1 rounded overflow-hidden">
                    <div
                      className="h-1 bg-amber-500 transition-all"
                      style={{ width: (job.pct || 0) + "%" }}
                    />
                  </div>
                </>
              )}
            </div>
          )}
          {Object.entries(exportJobs).map(([key, ej]: any) => (
            <div key={key} className="text-xs bg-stone-800 p-2 rounded">
              {ej.status === "error" ? (
                <span className="text-red-400">❌ {key} : {ej.stage}</span>
              ) : ej.status === "done" ? (
                <span className="text-green-400">✅ {key} prêt</span>
              ) : (
                <>
                  <span>⏳ {key} : {ej.stage}</span>
                  <div className="h-1 bg-stone-700 mt-1 rounded overflow-hidden">
                    <div
                      className="h-1 bg-amber-500 transition-all"
                      style={{ width: (ej.pct || 0) + "%" }}
                    />
                  </div>
                </>
              )}
            </div>
          ))}
          <div className="space-y-2">
            {worlds.map((w) => (
              <button
                key={w.id}
                onClick={() => {
                  setWid(w.id);
                  setTab("carte");
                }}
                className={`w-full text-left p-2 rounded border ${
                  wid === w.id
                    ? "border-amber-500 bg-stone-800"
                    : "border-stone-700 hover:bg-stone-800"
                }`}
              >
                <img
                  src={`/api/worlds/${w.id}/map.png`}
                  className="w-full rounded mb-1"
                  loading="lazy"
                  onError={(e) => {
                    (e.target as HTMLImageElement).style.display = "none";
                  }}
                />
                <div className="text-xs">
                  <b className="text-stone-200">{w.name}</b> · seed {w.seed}
                </div>
              </button>
            ))}
          </div>
        </aside>
        <main className="flex-1 overflow-auto p-4">
          {wid ? <Workspace wid={wid} tab={tab} /> : (
            <div className="text-stone-400 text-lg">Créez ou sélectionnez un monde…</div>
          )}
        </main>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Formulaire de création — titres + bulles d'aide
// ---------------------------------------------------------------------------
function NewWorld({ onCreate }: any) {
  const [f, setF] = useState({ name: "", seed: "", w: 11, h: 8, royaumes: 4, ans: 8 });
  return (
    <Card title="Nouveau monde">
      <div className="space-y-2 text-xs">
        {FIELDS.map((fd) => (
          <div key={fd.key}>
            <div className="flex items-center gap-1 mb-0.5">
              <label className="text-stone-300 font-semibold">{fd.label}</label>
              <Help text={fd.help} />
            </div>
            <input
              type={fd.type}
              placeholder={fd.placeholder}
              value={(f as any)[fd.key]}
              onChange={(e) => setF({ ...f, [fd.key]: e.target.value })}
              className="bg-stone-900 border border-stone-700 rounded px-2 py-1 w-full"
            />
          </div>
        ))}
        <Btn className="w-full" onClick={() => onCreate({
          name: f.name.trim() || null,
          seed: f.seed !== "" ? +f.seed : null,
          w: +f.w, h: +f.h, royaumes: +f.royaumes, ans: +f.ans,
        })}>
          Générer 🎲
        </Btn>
      </div>
    </Card>
  );
}

// ---------------------------------------------------------------------------
// Workspace : routeur d'onglets
// ---------------------------------------------------------------------------
function Workspace({ wid, tab }: { wid: string; tab: string }) {
  const [W, setW] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    setW(null);
    setError(null);
    (async () => {
      try {
        const [meta, grid, monde, etats, fiches, ev, tables, quetes, bords] = await Promise.all(
          ["meta", "grid", "monde", "etats", "fiches", "ev", "tables", "quetes", "bords"].map((k) =>
            j(`/api/worlds/${wid}/data/${k}`).catch(() => null)
          )
        );
        if (!meta) {
          setError("Métadonnées indisponibles pour ce monde");
        } else {
          setW({ meta, grid, monde, etats, fiches, ev, tables, quetes, bords });
        }
      } catch (e) {
        setError("Erreur de chargement : " + String(e));
      } finally {
        setLoading(false);
      }
    })();
  }, [wid]);

  if (loading) return <div className="text-stone-400">chargement…</div>;
  if (error) return <div className="text-red-400">❌ {error}</div>;
  if (!W || !W.meta) return <div className="text-red-400">Erreur : données du monde indisponibles</div>;

  const components: Record<string, any> = {
    carte: <Carte wid={wid} W={W} />,
    dynamique: <Dynamique wid={wid} W={W} />,
    rencontres: <Rencontres wid={wid} W={W} />,
    quetes: <Quetes W={W} />,
    interieur: <Interieur wid={wid} W={W} />,
    atlas: <Exports wid={wid} />,
    heraldique: <Heraldique />,
    audit: <Audit />,
  };
  return components[tab] || null;
}

// ---------------------------------------------------------------------------
// Pan/Zoom avec FIT automatique
// ---------------------------------------------------------------------------
function usePanZoom(containerRef: any, iw: number, ih: number) {
  const [v, setV] = useState({ s: 1, x: 0, y: 0 });
  const drag = useRef<any>(null);

  const fit = useCallback(() => {
    const el = containerRef.current;
    if (!el || !iw || !ih) return;
    const cw = el.clientWidth, ch = el.clientHeight;
    if (cw === 0 || ch === 0) return;
    const s = Math.min(cw / iw, ch / ih) * 0.96;
    setV({ s, x: (cw - iw * s) / 2, y: (ch - ih * s) / 2 });
  }, [containerRef, iw, ih]);

  useEffect(() => {
    fit();
    const onResize = () => fit();
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, [fit]);

  const onWheel = (e: any) => {
    e.preventDefault();
    setV((prev) => {
      const s = Math.min(6, Math.max(0.2, prev.s * (e.deltaY < 0 ? 1.15 : 0.87)));
      const rect = containerRef.current?.getBoundingClientRect();
      if (!rect) return { ...prev, s };
      const mx = e.clientX - rect.left, my = e.clientY - rect.top;
      const k = s / prev.s;
      return { s, x: mx - (mx - prev.x) * k, y: my - (my - prev.y) * k };
    });
  };
  const down = (e: any) => (drag.current = { x: e.clientX - v.x, y: e.clientY - v.y });
  const move = (e: any) => { if (drag.current) setV((p) => ({ ...p, x: e.clientX - drag.current.x, y: e.clientY - drag.current.y })); };
  const up = () => (drag.current = null);
  return { v, setV, onWheel, down, move, up, fit };
}

// ---------------------------------------------------------------------------
// Carte interactive — calques avec descriptions
// CORRECTIF v1.9.1 :
//   1. click() réinitialise int (plan intérieur) quand on change de tuile
//   2. Panneau inspecteur : ligne "Position (x,y)" ajoutée après les codes H/B/G/D
// CORRECTIF v1.9.2 :
//   3. Zoom slider + centrage sur tuile sélectionnée (ou centre de carte)
// ---------------------------------------------------------------------------
function Carte({ wid, W }: { wid: string; W: any }) {
  const [sel, setSel] = useState<any>(null);
  const [cal, setCal] = useState({ bords: true, peages: true, quetes: true });
  const [insp, setInsp] = useState<any>(null);
  const [int, setTabInt] = useState<any>(null);
  const [catalog, setCatalog] = useState<any>({});
  const [openable, setOpenable] = useState<Set<string>>(new Set());
  const containerRef = useRef<HTMLDivElement>(null);

  const w = W.meta.w;
  const h = W.meta.h;
  const IW = w * CELL + 2 * MARG;
  const IH = h * CELL + 2 * MARG;
  const pz = usePanZoom(containerRef, IW, IH);

  useEffect(() => {
    j("/api/catalog").then(setCatalog).catch(() => {});
    j("/api/openable").then((r) => setOpenable(new Set(r.ids || []))).catch(() => {});
  }, []);

  // CORRECTIF v1.9.1 : setTabInt(null) pour fermer le plan intérieur quand on change de tuile
  const click = (x: number, y: number) => {
    setTabInt(null);
    const cell = W.grid[y]?.[x];
    if (!cell || !Array.isArray(cell) || cell.length < 2) return;
    const [id, k] = cell;
    if (typeof id !== "string" || typeof k !== "number") return;
    const rawEntry = catalog[id];
    let safeEdges: any[] = [];
    if (Array.isArray(rawEntry)) safeEdges = rawEntry;
    else if (rawEntry && typeof rawEntry === "object" && Array.isArray(rawEntry.edges)) safeEdges = rawEntry.edges;
    const e = rotEdges(safeEdges, k);
    setSel({ x, y, id, k, e });
    Promise.all([
      fetch(`/api/worlds/${wid}/tables/local?x=${x}&y=${y}`).then((r) => r.json()).catch(() => null),
      fetch(`/api/worlds/${wid}/bataille?tid=${id}`).then((r) => r.json()).catch(() => null),
    ]).then(([t, b]) => setInsp({ t, b }));
  };

  const isOpenable = sel ? openable.has(sel.id) : false;

  // CORRECTIF v1.9.2 : handler du slider de zoom avec centrage intelligent
  const onZoomSlider = (e: any) => {
    const newS = +e.target.value;
    // Cible : tuile sélectionnée si elle existe, sinon centre de la carte
    const targetX = sel ? MARG + sel.x * CELL + CELL / 2 : IW / 2;
    const targetY = sel ? MARG + sel.y * CELL + CELL / 2 : IH / 2;
    const el = containerRef.current;
    if (!el) { pz.setV({ s: newS, x: 0, y: 0 }); return; }
    const cw = el.clientWidth, ch = el.clientHeight;
    // Formule : position du target au centre du conteneur après zoom
    pz.setV({
      s: newS,
      x: cw / 2 - targetX * newS,
      y: ch / 2 - targetY * newS,
    });
  };

  return (
    <div className="flex gap-4 h-full">
      <div ref={containerRef}
        className="relative flex-1 overflow-hidden bg-stone-950 rounded border border-stone-700"
        onWheel={pz.onWheel} onMouseDown={pz.down} onMouseMove={pz.move}
        onMouseUp={pz.up} onMouseLeave={pz.up}>
        <div style={{
          transform: `translate(${pz.v.x}px,${pz.v.y}px) scale(${pz.v.s})`,
          transformOrigin: "0 0", width: IW, height: IH, position: "relative",
        }}>
          <img src={`/api/worlds/${wid}/map.png`} style={{ position: "absolute", inset: 0 }} draggable={false} />
          <svg width={IW} height={IH} style={{ position: "absolute", inset: 0 }}>
            {cal.bords && W.bords?.map((b: any, i: number) => (
              <line key={"b" + i}
                x1={MARG + (b[0] + (b[2] ? 1 : 0.5)) * CELL}
                y1={MARG + (b[1] + (b[3] ? 1 : 0.5)) * CELL}
                x2={MARG + (b[0] + (b[2] ? 1 : 0.5)) * CELL + (b[2] ? 0 : CELL)}
                y2={MARG + (b[1] + (b[3] ? 1 : 0.5)) * CELL + (b[3] ? 0 : CELL)}
                stroke="#f43f5e" strokeWidth={2} strokeDasharray="6 4" />
            ))}
            {cal.peages && W.monde?.peages?.map((p: any, i: number) => (
              <circle key={"p" + i} cx={MARG + p.x * CELL + CELL / 2} cy={MARG + p.y * CELL + CELL / 2} r={6}
                fill={p.etat === "detruit" ? "#111" : p.etat === "ferme" ? "#dc2626" : p.etat === "franc" ? "#fff" : "#b45309"}
                stroke="#000" />
            ))}
            {cal.quetes && W.quetes?.map((q: any, i: number) => (
              <text key={"q" + i} x={MARG + q.coord[0] * CELL + 8} y={MARG + q.coord[1] * CELL + 20} fontSize={18}>📍</text>
            ))}
            {sel && (
              <rect x={MARG + sel.x * CELL} y={MARG + sel.y * CELL} width={CELL} height={CELL}
                fill="none" stroke="#fbbf24" strokeWidth={3} />
            )}
            {W.grid.map((row: any, y: number) =>
              row.map((_: any, x: number) => (
                <rect key={x + "-" + y} x={MARG + x * CELL} y={MARG + y * CELL}
                  width={CELL} height={CELL} fill="transparent"
                  onClick={() => click(x, y)} style={{ cursor: "pointer" }} />
              ))
            )}
          </svg>
        </div>
        {/* CORRECTIF v1.9.2 : barre de zoom avec slider + bouton Ajuster + pourcentage */}
        <div className="absolute top-2 right-2 flex items-center gap-2 bg-stone-900/80 rounded border border-stone-600 px-2 py-1">
          <button onClick={pz.fit}
            className="text-xs text-stone-200 hover:text-amber-400"
            title="Ajuster la carte à l'écran">⊡ Ajuster</button>
          <span className="text-[10px] text-stone-400">🔍</span>
          <input
            type="range"
            min={0.2}
            max={6}
            step={0.05}
            value={pz.v.s}
            onChange={onZoomSlider}
            className="w-24 accent-amber-500"
            title="Zoom (centré sur la tuile sélectionnée)"
          />
          <span className="text-[10px] text-amber-400 font-mono w-8 text-right">
            {(pz.v.s * 100).toFixed(0)}%
          </span>
        </div>
      </div>

      <div className="w-80 space-y-3 overflow-y-auto">
        <Card title={<H label="Calques" help="Afficher/masquer les informations superposées à la carte." />}>
          <div className="space-y-2 text-xs">
            {LAYERS.map((ly) => (
              <label key={ly.key} className="flex items-start gap-2 cursor-pointer">
                <input type="checkbox" checked={(cal as any)[ly.key]}
                  onChange={() => setCal({ ...cal, [ly.key]: !(cal as any)[ly.key] })} className="mt-0.5" />
                <span>
                  <span className="flex items-center gap-1">
                    <b className="text-stone-200">{ly.label}</b>
                    <Help text={ly.help} />
                  </span>
                  <span className="block text-stone-400">{ly.desc}</span>
                </span>
              </label>
            ))}
          </div>
        </Card>

        {sel && (
          <Card title={<H label={`Tuile ${sel.id} · r${sel.k}`} help="Codes des arêtes H/B/G/D, position, table de rencontres locale, panneau de bataille et accès au plan Intérieur (P22)." />}>
            <div className="text-xs space-y-1">
              <div><b>Codes H/B/G/D :</b> {formatEdges(sel.e)}</div>
              {/* CORRECTIF v1.9.1 : position de la tuile sur la grille */}
              <div className="text-stone-400">
                <b>Position :</b> ({sel.x}, {sel.y}) — grille {w}×{h}
              </div>
              {insp && (
                <>
                  <div>
                    <b>Rencontres locales :</b>{" "}
                    {Array.isArray(insp.t?.tab) ? insp.t.tab.length : 0} entrées d20
                  </div>
                  {Array.isArray(insp.t?.tab) && insp.t.tab.length > 0 && (
                    <details className="bg-stone-900 rounded p-1">
                      <summary className="cursor-pointer text-amber-400">Voir la table</summary>
                      <ul className="mt-1 space-y-0.5">
                        {insp.t.tab.map((r: any, i: number) => (
                          <li key={i} className="text-stone-300">
                            <span className="text-amber-500">{r[0]}–{r[1]}</span> {r[2]}{r[3] ? ` — ${r[3]}` : ""}
                          </li>
                        ))}
                      </ul>
                    </details>
                  )}
                  {Array.isArray(insp.t?.sits) && insp.t.sits.length > 0 && (
                    <div className="text-rose-400">⚠ Situations : {insp.t.sits.join(", ")}</div>
                  )}
                  {insp.b?.panneau && (
                    <div className="text-rose-400">⚔ {insp.b.panneau} — {insp.b.modifs}</div>
                  )}
                </>
              )}
              {isOpenable ? (
                <Btn onClick={() => setTabInt({ x: sel.x, y: sel.y })}>Ouvrir l'Intérieur (P22)</Btn>
              ) : (
                <div className="text-stone-500 italic">— pas de plan intérieur pour cette tuile —</div>
              )}
            </div>
          </Card>
        )}
        {int && <InterieurView wid={wid} x={int.x} y={int.y} />}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Vue Intérieur (P22)
// ---------------------------------------------------------------------------
function InterieurView({ wid, x, y }: { wid: string; x: number; y: number }) {
  const [sat, setSat] = useState(1);
  const [err, setErr] = useState(false);
  const src = `/api/worlds/${wid}/interieur/${x}/${y}?sat=${sat}`;
  useEffect(() => { setErr(false); }, [x, y]);
  return (
    <Card title={<H label={`Intérieur (${x},${y})`} help="Plan plongé strict (P22) : murs double trait, connexions centrées, objets à plat. Slider = saturation (0 = noir & blanc)." />}>
      {err ? (
        <div className="text-red-400 text-xs">Image indisponible — tuile non ouvrable ou hors limites.</div>
      ) : (
        <img src={src} className="rounded border border-stone-700" onError={() => setErr(true)} />
      )}
      <label className="text-xs block mt-2">
        saturation{" "}
        <input type="range" min={0} max={1} step={0.1} value={sat}
          onChange={(e) => { setSat(+e.target.value); setErr(false); }} className="w-full" />
      </label>
    </Card>
  );
}

// ---------------------------------------------------------------------------
// Dynamique — titres + bulles d'aide sur chaque bloc
// ---------------------------------------------------------------------------
function Dynamique({ wid, W }: { wid: string; W: any }) {
  const [an, setAn] = useState(W.meta.ans);
  const evs = W.ev?.filter((e: any) => e[0] === an) || [];
  return (
    <div className="space-y-3">
      <Card title={<H label="Timeline de la chronique" help="Faites défiler les années pour voir la carte évoluer : péages détruits, routes déviées, embargos, nouvelles routes. Chaque année correspond à un état de la carte." />}>
        <div className="flex items-center gap-2 mb-2">
          <span className="text-xs text-stone-400">An</span>
          <input type="range" min={1} max={W.meta.ans} value={an}
            onChange={(e) => setAn(+e.target.value)} className="flex-1" />
          <span className="text-xs text-amber-400 font-semibold w-12 text-right">{an} / {W.meta.ans}</span>
        </div>
        <img src={`/api/worlds/${wid}/map.png?an=${an}`} className="rounded border border-stone-700"
          onError={(e) => { (e.target as HTMLImageElement).src = `/api/worlds/${wid}/map.png`; }} />
      </Card>

      <Card title={<H label="Événements de l'année" help="Liste des événements politiques et militaires survenus cette année-là (guerres, pactes, révoltes, raids…). Ils expliquent les changements visibles sur la carte." />}>
        <ul className="text-xs space-y-1">
          {evs.length === 0 ? (
            <li className="text-stone-500">Aucun événement cette année — statu quo.</li>
          ) : evs.map((e: any, i: number) => <li key={i}>• {e[1]}</li>)}
        </ul>
      </Card>

      <Card title={<H label="GIF complet" help="Animation de toutes les années d'affilée : utile pour présenter l'évolution du monde à vos joueurs ou l'exporter." />}>
        <img src={`/api/worlds/${wid}/dyn.gif`} className="rounded" />
      </Card>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Rencontres — biomes nommés + situations + simulateur
// ---------------------------------------------------------------------------
function Rencontres({ wid, W }: { wid: string; W: any }) {
  const [dep, setDep] = useState("0,0");
  const [arr, setArr] = useState("5,5");
  const [jr, setJr] = useState<any>(null);
  const tables = W.tables?.tables || {};
  const famSit = W.tables?.fam_sit || {};

  return (
    <div className="grid grid-cols-2 gap-4">
      <div className="space-y-3">
        <div className="flex items-center gap-1">
          <h3 className="text-amber-400 font-semibold">Tables de rencontres par biome</h3>
          <Help text="Chaque biome (plaines, forêts, désert…) possède sa table d20. Les situations dynamiques issues de la chronique (guerre, péage, axe dangereux) ajoutent des entrées." />
        </div>

        {Object.entries(tables).map(([f, tab]: any) => {
          const sits = famSit[f] || [];
          return (
            <details key={f} className="bg-stone-800 rounded p-2 text-xs">
              <summary className="text-amber-400 cursor-pointer flex items-center gap-1">
                <b>{f}</b>
                {sits.length > 0 && (
                  <span className="text-rose-400">[{sits.join(", ")}]</span>
                )}
              </summary>
              <table className="w-full mt-1">
                <tbody>
                  {tab.map((r: any, i: number) => (
                    <tr key={i}>
                      <td className="pr-2">{r[0]}–{r[1]}</td>
                      <td>{r[2]} {r[3]}</td>
                      <td className="text-stone-400">{(r[4] || []).join(",")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </details>
          );
        })}
      </div>

      <Card title={<H label="Simulateur de voyage" help="Calcule un itinéraire jour par jour entre deux cases en suivant les routes et pistes du réseau, avec rencontres tirées sur les tables locales." />}>
        <div className="space-y-3 text-xs">
          <div>
            <div className="flex items-center gap-1 mb-0.5">
              <label className="text-stone-300 font-semibold">Départ (x,y)</label>
              <Help text="Colonne,ligne de la case de départ. Ex : 0,0 = coin haut-gauche de la carte." />
            </div>
            <input value={dep} onChange={(e) => setDep(e.target.value)} placeholder="x,y"
              className="bg-stone-900 border border-stone-700 rounded px-2 py-1 w-24" />
          </div>
          <div>
            <div className="flex items-center gap-1 mb-0.5">
              <label className="text-stone-300 font-semibold">Arrivée (x,y)</label>
              <Help text="Colonne,ligne de la case d'arrivée. Le trajet suit les routes (brun) et pistes (tirets) du réseau." />
            </div>
            <input value={arr} onChange={(e) => setArr(e.target.value)} placeholder="x,y"
              className="bg-stone-900 border border-stone-700 rounded px-2 py-1 w-24" />
          </div>
          <Btn onClick={async () => {
            try {
              const res = await post(`/api/worlds/${wid}/voyage`, {
                dep: dep.split(",").map(Number), arr: arr.split(",").map(Number),
              });
              setJr(res);
            } catch (e) { console.error("Erreur voyage :", e); }
          }}>Voyager 🎲</Btn>
          {jr && (
            <ol className="list-decimal ml-4 space-y-1">
              {jr.journal.map((r: any, i: number) => (
                <li key={i}>Jour {r[0]} ({r[1]},{r[2]}) [{r[3]}] : <b>{r[4]}</b>{" "}
                  {r[6]?.length ? "(" + r[6].join(",") + ")" : ""}</li>
              ))}
            </ol>
          )}
        </div>
      </Card>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Quêtes
// ---------------------------------------------------------------------------
function Quetes({ W }: { W: any }) {
  if (!W.quetes || W.quetes.length === 0) {
    return <div className="text-stone-400">Aucune quête générée pour ce monde.</div>;
  }
  return (
    <div className="grid grid-cols-2 gap-4">
      {W.quetes.map((q: any) => (
        <Card key={q.id} title={<H label={`${q.id} — ${q.titre} (${q.reward} po)`} help="Quête branchée sur l'état réel du monde (péage, guerre, donjon). Scènes chaînées vers les planches du kit." />}>
          <div className="text-xs space-y-1">
            <i>{q.accroche}</i>
            <div>👤 {q.commanditaire} · 📍 {q.lieu} {JSON.stringify(q.coord)}</div>
            <div>🎯 {q.objectif} · ⚔ {q.antagoniste}</div>
            <div>🎬 {q.scenes.join(" → ")}</div>
            <div className="text-stone-400">⚠ {q.complications.join(" · ")}</div>
          </div>
        </Card>
      ))}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Intérieur (sélecteur de coordonnées)
// ---------------------------------------------------------------------------
function Interieur({ wid, W }: { wid: string; W: any }) {
  const [c, setC] = useState("4,4");
  const parts = c.split(",").map(Number);
  const xRaw = isNaN(parts[0]) ? 0 : parts[0];
  const yRaw = isNaN(parts[1]) ? 0 : parts[1];
  const w = W.meta?.w || 11;
  const h = W.meta?.h || 8;
  const x = Math.max(0, Math.min(xRaw, w - 1));
  const y = Math.max(0, Math.min(yRaw, h - 1));
  return (
    <Card title={<H label="Ouvrir un plan Intérieur (P22)" help="Indiquez les coordonnées d'une tuile ouvrable (donjon, village, cité) pour générer son plan plongé." />}>
      <div className="text-xs space-y-2">
        <div className="flex items-center gap-2">
          <input value={c} onChange={(e) => setC(e.target.value)} placeholder="x,y"
            className="bg-stone-900 border border-stone-700 rounded px-2 py-1 w-24" />
          <span className="text-stone-400">(x,y) — grille {w}×{h}</span>
        </div>
        <div className="text-stone-500">
          Seules les tuiles <b>DN / VI / CD</b> (donjon, village, cité) ont un plan intérieur.
        </div>
        <InterieurView wid={wid} x={x} y={y} />
      </div>
    </Card>
  );
}

// ---------------------------------------------------------------------------
// Exports
// ---------------------------------------------------------------------------
function Exports({ wid }: { wid: string }) {
  const [msg, setMsg] = useState("");
  const run = async (endpoint: string, key: string) => {
    setMsg("⏳ " + key);
    try {
      const r = await post(`/api/worlds/${wid}/${endpoint}`);
      setMsg("job " + r.job_id);
    } catch (e) { setMsg("❌ " + key); }
  };
  return (
    <Card title={<H label="Exports du monde" help="Générez et téléchargez les livrables : atlas PDF, module Foundry, Markdown, JSON VTT, GIF animé." />}>
      <div className="flex flex-wrap gap-2 text-xs">
        <Btn onClick={() => run("atlas", "atlas")}>Atlas PDF</Btn>
        <Btn onClick={() => run("foundry", "foundry")}>Module Foundry (.zip)</Btn>
        <a className="px-3 py-1.5 rounded bg-stone-700 hover:bg-stone-600" href={`/api/worlds/${wid}/atlas.pdf`} target="_blank">atlas.pdf</a>
        <a className="px-3 py-1.5 rounded bg-stone-700 hover:bg-stone-600" href={`/api/worlds/${wid}/foundry.zip`} target="_blank">foundry.zip</a>
        <a className="px-3 py-1.5 rounded bg-stone-700 hover:bg-stone-600" href={`/api/worlds/${wid}/md.zip`} target="_blank">world.md.zip</a>
        <a className="px-3 py-1.5 rounded bg-stone-700 hover:bg-stone-600" href={`/api/worlds/${wid}/vtt/foundry`} target="_blank">vtt foundry.json</a>
        <a className="px-3 py-1.5 rounded bg-stone-700 hover:bg-stone-600" href={`/api/worlds/${wid}/vtt/roll20`} target="_blank">vtt roll20.json</a>
        <a className="px-3 py-1.5 rounded bg-stone-700 hover:bg-stone-600" href={`/api/worlds/${wid}/dyn.gif`} download>dyn.gif</a>
        <span className="self-center text-amber-400">{msg}</span>
      </div>
    </Card>
  );
}

// ---------------------------------------------------------------------------
// Héraldique
// ---------------------------------------------------------------------------
function Heraldique() {
  const [n, setN] = useState(8);
  const [s, setS] = useState(1);
  const [u, setU] = useState("");
  return (
    <Card title={<H label="Feuille d'armorial (P17+)" help="Génère une grille de blasons héraldiques (règle des teintes, charges canoniques). Paramétrable en nombre et graine." />}>
      <div className="text-xs space-y-2">
        <div className="flex gap-2">
          <label className="flex items-center gap-1">
            n=<input type="number" value={n} onChange={(e) => setN(+e.target.value)}
              className="w-16 bg-stone-900 border border-stone-700 rounded px-1 ml-1" />
            <Help text="Nombre de blasons générés (en plus des 6 canoniques)." />
          </label>
          <label className="flex items-center gap-1">
            seed=<input type="number" value={s} onChange={(e) => setS(+e.target.value)}
              className="w-24 bg-stone-900 border border-stone-700 rounded px-1 ml-1" />
            <Help text="Graine : la même valeur redonne exactement les mêmes blasons." />
          </label>
          <Btn onClick={() => setU(`/api/heraldique/sheet?n=${n}&seed=${s}&t=${Date.now()}`)}>Générer</Btn>
        </div>
        {u && <img src={u} className="rounded border border-stone-700" />}
      </div>
    </Card>
  );
}

// ---------------------------------------------------------------------------
// Audit
// ---------------------------------------------------------------------------
function Audit() {
  const [r, setR] = useState<any>(null);
  return (
    <Card title={<H label="Audit d'exhaustivité (Intérieur)" help="Vérifie que les 22 profils d'architectures (donjon, château, caravansérail…) génèrent bien une grille valide. Doit retourner COUVERTURE OK." />}>
      <Btn onClick={() => j("/api/audit").then(setR)}>Lancer l'audit</Btn>
      {r && (
        <pre className="text-xs mt-2 whitespace-pre-wrap bg-stone-900 p-2 rounded">{r.report.join("\n")}</pre>
      )}
    </Card>
  );
}
