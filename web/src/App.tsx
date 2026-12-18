import { useEffect, useRef, useState, useCallback } from "react";
import { j, post, rotEdges, formatEdges } from "./api";
import MapNavigator from "./MapNavigator";

const CELL = 72;
const MARG = 12;

// ---------------------------------------------------------------------------
// Configuration des champs du formulaire (label + aide cliquable)
// CORRECTIF v2.0 : ajout de n_continents, labels clarifiés pour w/h/royaumes
// ---------------------------------------------------------------------------
const FIELDS = [
  { key: "name", label: "Nom du monde", type: "text", placeholder: "Aeloria",
    help: "Un nom pour retrouver votre carte dans la bibliothèque à gauche. Laissez vide pour un nom automatique « Monde <graine> »." },
  { key: "seed", label: "Graine (seed)", type: "number", placeholder: "aléatoire",
    help: "Nombre entier qui détermine TOUT le monde de façon reproductible. La même graine redonne exactement la même carte. Vide = graine aléatoire." },
  { key: "n_continents", label: "Nombre de continents", type: "number", placeholder: "1",
    help: "Combien de continents autonomes composeront ce monde. Chaque continent a sa propre grille, ses royaumes et sa chronique. 1 = monde classique ; 2+ = monde multi-continents avec carte géopolitique." },
  { key: "ans", label: "Années de chronique", type: "number", placeholder: "3",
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
        <div className="absolute z-50 top-5 left-0 w-64 bg-stone-950 border border-amber-600 rounded p-2 text-[11px] text-stone-200 shadow-xl">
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
// Formulaire de création — CORRECTIF v2.0 : toggle tailles séparées + résumé dynamique
// ---------------------------------------------------------------------------
function NewWorld({ onCreate }: any) {
  const [f, setF] = useState({
    name: "",
    seed: "",
    n_continents: 1,
    w: 21,
    h: 8,
    royaumes: 4,
    ans: 3,
    tailles_separees: false,
    continents_sizes: [] as Array<{ w: number; h: number; royaumes: number }>,
  });

  // Calcul du résumé dynamique
  const nc = Math.max(1, parseInt(String(f.n_continents)) || 1);
  const w = Math.max(5, parseInt(String(f.w)) || 21);
  const h = Math.max(5, parseInt(String(f.h)) || 8);
  const r = Math.max(1, parseInt(String(f.royaumes)) || 4);
  const a = Math.max(1, parseInt(String(f.ans)) || 3);

  // Calcul des totaux selon le mode
  let totalTuiles = 0, totalRoyaumes = 0;
  if (f.tailles_separees) {
    f.continents_sizes.forEach(cs => {
      totalTuiles += (cs.w || w) * (cs.h || h);
      totalRoyaumes += (cs.royaumes || r);
    });
  } else {
    totalTuiles = nc * w * h;
    totalRoyaumes = nc * r;
  }
  const tempsEstime = Math.round(totalTuiles / 50);

  // Initialiser/mettre à jour le tableau de tailles quand n_continents change
  useEffect(() => {
    if (f.tailles_separees) {
      const newSizes = [...f.continents_sizes];
      while (newSizes.length < nc) {
        newSizes.push({ w, h, royaumes: r });
      }
      if (newSizes.length !== f.continents_sizes.length) {
        setF({ ...f, continents_sizes: newSizes });
      }
    }
  }, [nc, f.tailles_separees]);

  const updateContinentSize = (idx: number, field: string, value: number) => {
    const newSizes = [...f.continents_sizes];
    newSizes[idx] = { ...newSizes[idx], [field]: Math.max(1, value) };
    setF({ ...f, continents_sizes: newSizes });
  };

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

        {/* Toggle tailles séparées */}
        <div className="bg-stone-900 rounded p-2 border border-stone-700">
          <label className="flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={f.tailles_separees}
              onChange={(e) => setF({ ...f, tailles_separees: e.target.checked })}
            />
            <span className="text-stone-200 font-semibold">🎛️ Tailles personnalisées par continent</span>
          </label>
          <p className="text-[10px] text-stone-400 mt-1">
            {f.tailles_separees
              ? "Chaque continent aura sa propre grille et son nombre de royaumes."
              : "Tous les continents auront la même taille."}
          </p>
        </div>

        {f.tailles_separees ? (
          // Mode tailles séparées
          <div className="space-y-2">
            {Array.from({ length: nc }).map((_, idx) => (
              <div key={idx} className="bg-stone-900 rounded p-2 border border-stone-700">
                <div className="text-amber-400 font-semibold mb-1">Continent {idx}</div>
                <div className="grid grid-cols-3 gap-1">
                  <div>
                    <label className="text-[10px] text-stone-400">Largeur</label>
                    <input type="number" value={f.continents_sizes[idx]?.w || w}
                      onChange={(e) => updateContinentSize(idx, "w", +e.target.value)}
                      className="bg-stone-800 border border-stone-700 rounded px-1 py-0.5 w-full" />
                  </div>
                  <div>
                    <label className="text-[10px] text-stone-400">Hauteur</label>
                    <input type="number" value={f.continents_sizes[idx]?.h || h}
                      onChange={(e) => updateContinentSize(idx, "h", +e.target.value)}
                      className="bg-stone-800 border border-stone-700 rounded px-1 py-0.5 w-full" />
                  </div>
                  <div>
                    <label className="text-[10px] text-stone-400">Royaumes</label>
                    <input type="number" value={f.continents_sizes[idx]?.royaumes || r}
                      onChange={(e) => updateContinentSize(idx, "royaumes", +e.target.value)}
                      className="bg-stone-800 border border-stone-700 rounded px-1 py-0.5 w-full" />
                  </div>
                </div>
              </div>
            ))}
          </div>
        ) : (
          // Mode taille commune (champs classiques)
          <>
            <div>
              <div className="flex items-center gap-1 mb-0.5">
                <label className="text-stone-300 font-semibold">Largeur d'un continent (colonnes)</label>
                <Help text="Nombre de colonnes de tuiles POUR CHAQUE continent. 11 ≈ région ; 21 ≈ continent." />
              </div>
              <input type="number" placeholder="21" value={f.w}
                onChange={(e) => setF({ ...f, w: e.target.value })}
                className="bg-stone-900 border border-stone-700 rounded px-2 py-1 w-full" />
            </div>
            <div>
              <div className="flex items-center gap-1 mb-0.5">
                <label className="text-stone-300 font-semibold">Hauteur d'un continent (lignes)</label>
                <Help text="Nombre de lignes de tuiles POUR CHAQUE continent." />
              </div>
              <input type="number" placeholder="8" value={f.h}
                onChange={(e) => setF({ ...f, h: e.target.value })}
                className="bg-stone-900 border border-stone-700 rounded px-2 py-1 w-full" />
            </div>
            <div>
              <div className="flex items-center gap-1 mb-0.5">
                <label className="text-stone-300 font-semibold">Royaumes par continent</label>
                <Help text="Nombre de puissances PAR CONTINENT. Total = royaumes × continents." />
              </div>
              <input type="number" placeholder="4" value={f.royaumes}
                onChange={(e) => setF({ ...f, royaumes: e.target.value })}
                className="bg-stone-900 border border-stone-700 rounded px-2 py-1 w-full" />
            </div>
          </>
        )}

        {/* Résumé dynamique de la génération */}
        <div className="bg-stone-900 rounded p-2 border border-stone-700 text-[11px] text-stone-300">
          <div className="font-semibold text-amber-400 mb-1">📊 Résumé de la génération</div>
          <div>🌍 <b>{nc}</b> continent{nc > 1 ? "s" : ""}</div>
          {f.tailles_separees ? (
            f.continents_sizes.map((cs, i) => (
              <div key={i} className="ml-2 text-stone-400">
                └ Continent {i} : {cs.w || w}×{cs.h || h} · {cs.royaumes || r} roy.
              </div>
            ))
          ) : (
            <div>🗺️ <b>{w}×{h}</b> tuiles par continent</div>
          )}
          <div>🏰 <b>{totalRoyaumes}</b> royaumes au total</div>
          <div>🟫 <b>{totalTuiles}</b> tuiles tactiques au total</div>
          <div className="text-stone-500 mt-1 italic">⏱️ Temps estimé : ~{tempsEstime}s</div>
        </div>

        <Btn className="w-full" onClick={() => {
          if (f.tailles_separees) {
            // Mode tailles séparées : on envoie le tableau
            onCreate({
              name: f.name.trim() || null,
              seed: f.seed !== "" ? +f.seed : null,
              n_continents: nc,
              continents_sizes: f.continents_sizes.map(cs => ({
                w: Math.max(5, cs.w || w),
                h: Math.max(5, cs.h || h),
                royaumes: Math.max(1, cs.royaumes || r),
              })),
              ans: a,
            });
          } else {
            // Mode classique (rétrocompatibilité)
            onCreate({
              name: f.name.trim() || null,
              seed: f.seed !== "" ? +f.seed : null,
              n_continents: nc,
              w, h,
              royaumes: r,
              ans: a,
            });
          }
        }}>
          Générer 🎲
        </Btn>
      </div>
    </Card>
  );
}

// ---------------------------------------------------------------------------
// Workspace : routeur d'onglets — CORRECTIF v1.12 : MapNavigator remplace Carte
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
    carte: <MapNavigator wid={wid} W={W} />,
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
// Dynamique — CORRECTIF v2.0 : fallback sur W.meta.ans || 1
// ---------------------------------------------------------------------------
function Dynamique({ wid, W }: { wid: string; W: any }) {
  // CORRECTIF v2.0 : dans le format multi-continents, meta.ans n'existe pas au niveau monde
  const maxAn = W.meta?.ans || 1;
  const [an, setAn] = useState(maxAn);
  const evs = W.ev?.filter((e: any) => e[0] === an) || [];

  return (
    <div className="space-y-3">
      <Card title={<H label="Timeline de la chronique" help="Faites défiler les années pour voir la carte évoluer : péages détruits, routes déviées, embargos, nouvelles routes. Chaque année correspond à un état de la carte." />}>
        <div className="flex items-center gap-2 mb-2">
          <span className="text-xs text-stone-400">An</span>
          <input type="range" min={1} max={maxAn} value={an}
            onChange={(e) => setAn(+e.target.value)} className="flex-1" />
          <span className="text-xs text-amber-400 font-semibold w-12 text-right">{an} / {maxAn}</span>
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
