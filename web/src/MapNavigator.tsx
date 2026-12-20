import { useEffect, useRef, useState } from "react";
import { j, rotEdges, formatEdges } from "./api";

const CELL = 72;
const MARG = 12;

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------
type Echelle = "monde" | "continent" | "royaume" | "duche" | "tactique" | "interieur";

interface HexData {
  echelle: string;
  hex: Record<string, {
    biome?: string;
    tuiles?: number[][];
    capitale?: boolean;
    cap_xy?: number[];
    nom_duche?: string;
    cx: number;
    cy: number;
    nom?: string;
    idx?: number;
    royaume_id?: number;
  }>;
  titre?: string;
  royaume_id?: number;
}

// CORRECTIF v2.1 : MondeData enrichi avec hexmaps agrégés
interface MondeContinent {
  cid: number;
  nom: string;
  caps?: Array<{ nom: string; x: number; y: number }>;
  bbox: [number, number, number, number];
  r?: number;
  hex?: Record<string, {
    nom?: string;
    cx: number;
    cy: number;
    idx?: number;
    capitale?: boolean;
  }>;
}

interface MondeData {
  echelle?: string;
  continents: MondeContinent[];
  n_cont: number;
}

interface Selection {
  echelle: Echelle;
  cid?: number;
  rid?: number;
  hexId?: string;
  tuileX?: number;
  tuileY?: number;
}

// ---------------------------------------------------------------------------
// Props
// ---------------------------------------------------------------------------
interface MapNavigatorProps {
  wid: string;
  W: any;
}

// ---------------------------------------------------------------------------
// Helper : normaliser le titre à l'échelle Royaume
// ---------------------------------------------------------------------------
function normaliserTitreRoyaume(titre: string | undefined): string {
  if (!titre) return "Royaume";
  return titre
    .replace(/^Duché de /, "Royaume de ").replace(/^Duché d'/, "Royaume d'")
    .replace(/^Comté de /, "Royaume de ").replace(/^Comté d'/, "Royaume d'")
    .replace(/^Principauté de /, "Royaume de ").replace(/^Principauté d'/, "Royaume d'")
    .replace(/^Baronnie de /, "Royaume de ").replace(/^Baronnie d'/, "Royaume d'")
    .replace(/^Marquisat de /, "Royaume de ").replace(/^Marquisat d'/, "Royaume d'")
    .replace(/^Sultanat de /, "Royaume de ").replace(/^Sultanat d'/, "Royaume d'")
    .replace(/^Jarldoms de /, "Royaume de ").replace(/^Jarldoms d'/, "Royaume d'")
    .replace(/^Région de /, "Royaume de ").replace(/^Région d'/, "Royaume d'");
}

// ---------------------------------------------------------------------------
// Composant principal
// ---------------------------------------------------------------------------
export default function MapNavigator({ wid, W }: MapNavigatorProps) {
  const [echelle, setEchelle] = useState<Echelle>("monde");
  const [selection, setSelection] = useState<Selection>({ echelle: "monde" });
  const [mondeData, setMondeData] = useState<MondeData | null>(null);
  const [continentData, setContinentData] = useState<HexData | null>(null);
  const [royaumeData, setRoyaumeData] = useState<HexData | null>(null);
  const [ducheData, setDucheData] = useState<HexData | null>(null);
  const [loading, setLoading] = useState(true);

  // Chargement initial : carte monde
  useEffect(() => {
    setLoading(true);
    setContinentData(null);
    setRoyaumeData(null);
    setDucheData(null);
    
    Promise.all([
      j(`/api/worlds/${wid}/monde`).catch(() => null),
    ]).then(([monde]) => {
      if (monde && monde.continents) {
        setMondeData(monde);
      } else {
        // Fallback : monde monolithique (v1.x)
        setMondeData({
          continents: [{ cid: 0, nom: "Continent", caps: [], bbox: [0, 0, 0, 0] }],
          n_cont: 1,
        });
      }
      setLoading(false);
    });
  }, [wid]);

  const descendre = (nextEchelle: Echelle, cid?: number, rid?: number, hexId?: string, tuileX?: number, tuileY?: number) => {
    setSelection({ echelle: nextEchelle, cid, rid, hexId, tuileX, tuileY });
    setEchelle(nextEchelle);
  };

  // Charger un continent (1 hex = 1 royaume)
  const chargerContinent = async (cid: number) => {
    try {
      const data = await j(`/api/worlds/${wid}/continent/${cid}/hex/continent`);
      setContinentData(data);
      descendre("continent", cid);
    } catch (e) {
      console.error("Erreur chargement continent:", e);
    }
  };

  // Charger un royaume (1 hex = 4x4 tuiles, 25 km)
  const chargerRoyaume = async (cid: number, rid: number) => {
    try {
      const data = await j(`/api/worlds/${wid}/continent/${cid}/royaume/${rid}`);
      setRoyaumeData({ ...data, titre: normaliserTitreRoyaume(data.titre) });
      descendre("royaume", cid, rid);
    } catch (e) {
      console.error("Erreur chargement royaume:", e);
    }
  };

  // Charger un duché (1 hex = 2x2 tuiles, 5 km, duchés nommés)
  const chargerDuche = async (cid: number, rid: number) => {
    try {
      const data = await j(`/api/worlds/${wid}/continent/${cid}/duche/${rid}`);
      setDucheData(data);
      descendre("duche", cid, rid);
    } catch (e) {
      console.error("Erreur chargement duché:", e);
    }
  };

  // Remonter d'une échelle
  const remonter = () => {
    if (echelle === "interieur") descendre("tactique", selection.cid, selection.rid, selection.hexId, selection.tuileX, selection.tuileY);
    else if (echelle === "tactique") descendre("duche", selection.cid, selection.rid);
    else if (echelle === "duche") descendre("royaume", selection.cid, selection.rid);
    else if (echelle === "royaume") descendre("continent", selection.cid);
    else if (echelle === "continent") descendre("monde");
  };

  // Fil d'Ariane
  const filAriane: { label: string; echelle: Echelle }[] = [];
  filAriane.push({ label: "Monde", echelle: "monde" });
  if (echelle !== "monde" && selection.cid !== undefined && mondeData) {
    const cont = mondeData.continents.find(c => c.cid === selection.cid);
    filAriane.push({ label: cont?.nom || `Continent ${selection.cid}`, echelle: "continent" });
  }
  if ((echelle === "royaume" || echelle === "duche" || echelle === "tactique" || echelle === "interieur") && royaumeData) {
    filAriane.push({ label: royaumeData.titre || "Royaume", echelle: "royaume" });
  }
  if (echelle === "duche" || echelle === "tactique" || echelle === "interieur") {
    filAriane.push({ label: "Duché", echelle: "duche" });
  }
  if (echelle === "tactique" || echelle === "interieur") {
    filAriane.push({ label: "Tactique", echelle: "tactique" });
  }
  if (echelle === "interieur") {
    filAriane.push({ label: "Intérieur", echelle: "interieur" });
  }

  const clicEtape = (e: Echelle) => {
    if (e === "monde") descendre("monde");
    else if (e === "continent") descendre("continent", selection.cid);
    else if (e === "royaume") descendre("royaume", selection.cid, selection.rid);
    else if (e === "duche") descendre("duche", selection.cid, selection.rid);
    else if (e === "tactique") descendre("tactique", selection.cid, selection.rid, selection.hexId, selection.tuileX, selection.tuileY);
  };

  const nomRoyaume = royaumeData?.titre || "Royaume";

  return (
    <div className="flex flex-col h-full gap-3">
      {/* Barre de navigation hiérarchique */}
      <div className="flex items-center gap-2 bg-stone-800 rounded-lg p-2 border border-stone-700">
        {filAriane.map((et, i) => (
          <div key={et.echelle + i} className="flex items-center gap-2">
            {i > 0 && <span className="text-stone-500">›</span>}
            <button
              onClick={() => clicEtape(et.echelle)}
              className={`px-2 py-1 rounded text-xs ${
                echelle === et.echelle ? "bg-amber-700 text-white" : "text-stone-300 hover:bg-stone-700"
              }`}
            >
              {et.label}
            </button>
          </div>
        ))}
        {echelle !== "monde" && (
          <button
            onClick={remonter}
            className="ml-auto px-2 py-1 rounded text-xs bg-stone-700 hover:bg-stone-600 text-stone-200"
            title="Remonter d'une échelle"
          >
            ↑ Remonter
          </button>
        )}
      </div>

      {/* Contenu selon l'échelle */}
      {loading ? (
        <div className="text-stone-400 text-center py-8">Chargement…</div>
      ) : echelle === "monde" ? (
        <CarteMonde wid={wid} data={mondeData} onClickContinent={(cid) => chargerContinent(cid)} />
      ) : echelle === "continent" ? (
        <CarteHex
          data={continentData}
          couleurParNom
          titre={`${mondeData?.continents.find(c => c.cid === selection.cid)?.nom || "Continent"} (1 hex = 1 royaume, 100 km)`}
          onClickHex={(hexId) => {
            const hex = continentData?.hex[hexId];
            if (hex?.idx !== undefined && selection.cid !== undefined) {
              chargerRoyaume(selection.cid, hex.idx);
            }
          }}
        />
      ) : echelle === "royaume" ? (
        <CarteHex
          data={royaumeData}
          couleurParNom={false}
          titre={`${nomRoyaume} — 1 hex ≈ 25 km`}
          onClickHex={(hexId) => {
            const hex = royaumeData?.hex[hexId];
            if (hex && selection.cid !== undefined && selection.rid !== undefined) {
              chargerDuche(selection.cid, selection.rid);
            }
          }}
        />
      ) : echelle === "duche" ? (
        !ducheData ? (
          <div className="text-stone-400 text-center py-8">Chargement du duché…</div>
        ) : (
          <CarteHex
            data={ducheData}
            couleurParNom={false}
            titre={`${nomRoyaume} — Duché (1 hex ≈ 5 km, duchés nommés)`}
            onClickHex={(hexId) => {
              const hex = ducheData.hex[hexId];
              if (!hex) return;
              const target = hex.capitale && hex.cap_xy ? hex.cap_xy : hex.tuiles?.[0];
              if (target && selection.cid !== undefined && selection.rid !== undefined) {
                descendre("tactique", selection.cid, selection.rid, hexId, target[0], target[1]);
              }
            }}
          />
        )
      ) : echelle === "tactique" ? (
        <CarteTactique
          wid={wid}
          W={W}
          focusX={selection.tuileX}
          focusY={selection.tuileY}
          onOpenInterieur={(x, y) => descendre("interieur", selection.cid, selection.rid, selection.hexId, x, y)}
        />
      ) : (
        <CarteInterieur
          wid={wid}
          x={selection.tuileX ?? 0}
          y={selection.tuileY ?? 0}
        />
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Carte Monde (vue géopolitique avec hexmaps agrégés cliquables)
// CORRECTIF v2.1 : SVG cliquable construit depuis continents[].hex
// ---------------------------------------------------------------------------
function CarteMonde({ wid, data, onClickContinent }: {
  wid: string; data: MondeData | null; onClickContinent: (cid: number) => void;
}) {
  if (!data) return <div className="text-stone-400 text-center py-8">Carte monde non disponible.</div>;

  // Vérifie que le backend a bien renvoyé des hexmaps agrégés
  const hasHex = data.continents.some(c => c.hex && Object.keys(c.hex).length > 0);

  if (!hasHex) {
    // Fallback ancien format : image PNG + boutons
    return (
      <div className="bg-stone-900 rounded-lg border border-stone-700 p-3 flex-1">
        <div className="text-amber-400 font-semibold mb-2">
          Carte Géopolitique du Monde ({data.n_cont} continent{data.n_cont > 1 ? "s" : ""})
        </div>
        <div className="relative overflow-auto bg-stone-950 rounded border border-stone-700" style={{ maxHeight: "70vh" }}>
          <img
            src={`/api/worlds/${wid}/monde.png`}
            className="rounded border border-stone-700 max-w-full"
            onError={(e) => { (e.target as HTMLImageElement).style.display = "none"; }}
          />
        </div>
        <div className="mt-3 flex flex-wrap gap-2">
          {data.continents.map((c) => (
            <button
              key={c.cid}
              onClick={() => onClickContinent(c.cid)}
              className="px-3 py-2 rounded bg-stone-700 hover:bg-amber-700 text-xs text-stone-200 border border-stone-600"
            >
              🌍 {c.nom}
              {c.caps && c.caps.length > 0 && <span className="ml-1 text-amber-400">({c.caps.length} cap.)</span>}
            </button>
          ))}
        </div>
      </div>
    );
  }

  // Bornes globales pour le viewBox SVG
  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
  data.continents.forEach(c => {
    const [x0, y0, x1, y1] = c.bbox;
    minX = Math.min(minX, x0); minY = Math.min(minY, y0);
    maxX = Math.max(maxX, x1); maxY = Math.max(maxY, y1);
  });
  const pad = 20;
  const vw = maxX - minX + pad * 2;
  const vh = maxY - minY + pad * 2;

  // Couleur pseudo-aléatoire cohérente basée sur le nom
  const colorForNom = (nom?: string) => {
    if (!nom) return "#7d9b7d";
    const hash = nom.split("").reduce((a, ch) => a + ch.charCodeAt(0), 0);
    const hues = ["#c85050", "#5080c8", "#50c878", "#c8a050", "#9050c8", "#c85090"];
    return hues[hash % hues.length];
  };

  return (
    <div className="bg-stone-900 rounded-lg border border-stone-700 p-3 flex-1">
      <div className="text-amber-400 font-semibold mb-2">
        Carte Géopolitique du Monde ({data.n_cont} continent{data.n_cont > 1 ? "s" : ""}) — cliquez un hexagone
      </div>
      <div className="relative overflow-auto bg-stone-950 rounded border border-stone-700" style={{ maxHeight: "72vh" }}>
        <svg viewBox={`${minX - pad} ${minY - pad} ${vw} ${vh}`} width="100%" style={{ display: "block" }}>
          {data.continents.map((c) => (
            <g key={c.cid}>
              {/* Cadre du continent */}
              <rect
                x={c.bbox[0]} y={c.bbox[1]}
                width={c.bbox[2] - c.bbox[0]} height={c.bbox[3] - c.bbox[1]}
                fill="none" stroke="#5a6b5a" strokeWidth={2}
              />
              <text x={c.bbox[0] + 10} y={c.bbox[1] + 22} fontSize={16} fill="#e6e6e6" fontWeight="bold">
                {c.nom}
              </text>
              {/* Hexmaps agrégés, cliquables */}
              {Object.entries(c.hex || {}).map(([hid, h]) => {
                const r = c.r || 22;
                const pts = Array.from({ length: 6 }, (_, i) => {
                  const a = (Math.PI / 3) * i - Math.PI / 6;
                  return `${h.cx + r * Math.cos(a)},${h.cy + r * Math.sin(a)}`;
                }).join(" ");
                return (
                  <g
                    key={hid}
                    onClick={() => onClickContinent(c.cid)}
                    style={{ cursor: "pointer" }}
                  >
                    <polygon
                      points={pts}
                      fill={colorForNom(h.nom)}
                      stroke="#1a1a1a"
                      strokeWidth={1}
                      opacity={0.92}
                    />
                    <text
                      x={h.cx} y={h.cy + r * 0.15}
                      textAnchor="middle"
                      fontSize={Math.max(8, r * 0.35)}
                      fill="#101010"
                      fontWeight="bold"
                      style={{ pointerEvents: "none" }}
                    >
                      {(h.nom || "").slice(0, 8)}
                    </text>
                  </g>
                );
              })}
            </g>
          ))}
        </svg>
      </div>
      {/* Boutons de secours */}
      <div className="mt-2 flex flex-wrap gap-2">
        {data.continents.map((c) => (
          <button
            key={c.cid}
            onClick={() => onClickContinent(c.cid)}
            className="px-3 py-1.5 rounded bg-stone-700 hover:bg-amber-700 text-xs text-stone-200 border border-stone-600"
          >
            🌍 {c.nom}
          </button>
        ))}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Carte Hex générique (Continent, Royaume, Duché)
// ---------------------------------------------------------------------------
function CarteHex({
  data,
  onClickHex,
  titre,
  couleurParNom,
}: {
  data: HexData | null;
  onClickHex: (hexId: string) => void;
  titre: string;
  couleurParNom: boolean;
}) {
  const [hovered, setHovered] = useState<string | null>(null);

  if (!data) return <div className="text-stone-400 text-center py-8">Carte hex non disponible.</div>;

  const hexes = Object.entries(data.hex);
  if (hexes.length === 0) return <div className="text-stone-400 text-center py-8">Aucun hexagone.</div>;

  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
  hexes.forEach(([, h]) => {
    if (h.cx < minX) minX = h.cx;
    if (h.cy < minY) minY = h.cy;
    if (h.cx > maxX) maxX = h.cx;
    if (h.cy > maxY) maxY = h.cy;
  });

  const padding = 80;
  const width = maxX - minX + padding * 2;
  const height = maxY - minY + padding * 2;

  const BIOME_COLORS: Record<string, string> = {
    PL: "#b4dca0", FO: "#508c50", DE: "#dcc88c", MO: "#a0a0a0",
    MA: "#648c64", EA: "#64a0dc", TU: "#dce0e0", JU: "#28783c",
    UD: "#643c8c", VI: "#c8a878", CD: "#a07850",
  };

  const getHexColor = (hex: any) => {
    if (hex.capitale) return "#ffd700";
    if (couleurParNom && hex.nom) {
      const hash = hex.nom.split("").reduce((a, c) => a + c.charCodeAt(0), 0);
      const hues = ["#c85050", "#5080c8", "#50c878", "#c8a050", "#9050c8", "#c85090"];
      return hues[hash % hues.length];
    }
    return BIOME_COLORS[hex.biome || ""] || "#888888";
  };

  return (
    <div className="bg-stone-900 rounded-lg border border-stone-700 p-3 flex-1">
      <div className="text-amber-400 font-semibold mb-2">{titre}</div>
      <div className="relative overflow-auto bg-stone-950 rounded border border-stone-700" style={{ maxHeight: "70vh" }}>
        <svg width={width} height={height} style={{ display: "block" }}>
          {hexes.map(([hexId, hex]) => {
            const r = data.echelle === "continent" ? 60 : data.echelle === "royaume" ? 50 : 30;
            const cx = hex.cx - minX + padding;
            const cy = hex.cy - minY + padding;
            const isHovered = hovered === hexId;

            const pts = Array.from({ length: 6 }, (_, i) => {
              const angle = (Math.PI / 3) * i - Math.PI / 6;
              return `${cx + r * Math.cos(angle)},${cy + r * Math.sin(angle)}`;
            }).join(" ");

            let label = hexId;
            if (couleurParNom && hex.nom) {
              label = hex.nom.slice(0, 10);
            } else if (hex.nom_duche) {
              label = hex.nom_duche.slice(0, 10);
            } else if (hex.biome) {
              label = hex.biome;
            }

            return (
              <g
                key={hexId}
                onClick={() => onClickHex(hexId)}
                onMouseEnter={() => setHovered(hexId)}
                onMouseLeave={() => setHovered(null)}
                style={{ cursor: "pointer" }}
              >
                <polygon
                  points={pts}
                  fill={getHexColor(hex)}
                  stroke={isHovered ? "#fbbf24" : "#2a2a2a"}
                  strokeWidth={isHovered ? 3 : 1}
                  opacity={isHovered ? 1 : 0.9}
                />
                {hex.capitale && (
                  <text x={cx} y={cy - r * 0.3} textAnchor="middle" fontSize={r * 0.5} fill="#000">👑</text>
                )}
                <text
                  x={cx}
                  y={cy + r * 0.15}
                  textAnchor="middle"
                  fontSize={r * 0.3}
                  fill="#1a1a1a"
                  fontWeight="bold"
                  style={{ pointerEvents: "none" }}
                >
                  {label}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
      {hovered && data.hex[hovered] && (
        <div className="mt-2 text-xs bg-stone-800 rounded p-2 border border-stone-700">
          <b>{data.hex[hovered].nom_duche || data.hex[hovered].nom || hovered}</b>
          {data.hex[hovered].biome && <span className="ml-2 text-stone-400">Biome: {data.hex[hovered].biome}</span>}
          {data.hex[hovered].capitale && <span className="ml-2 text-amber-400">👑 Capitale</span>}
          {data.hex[hovered].tuiles && (
            <span className="ml-2 text-stone-400">
              Tuiles: {data.hex[hovered].tuiles!.map(t => `(${t[0]},${t[1]})`).join(", ")}
            </span>
          )}
        </div>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Carte Tactique
// ---------------------------------------------------------------------------
function CarteTactique({
  wid,
  W,
  focusX,
  focusY,
  onOpenInterieur,
}: {
  wid: string;
  W: any;
  focusX?: number;
  focusY?: number;
  onOpenInterieur: (x: number, y: number) => void;
}) {
  const [sel, setSel] = useState<any>(null);
  const [insp, setInsp] = useState<any>(null);
  const [catalog, setCatalog] = useState<any>({});
  const [openable, setOpenable] = useState<Set<string>>(new Set());
  const containerRef = useRef<HTMLDivElement>(null);
  const [pan, setPan] = useState({ x: 0, y: 0, s: 1 });

  const w = W.meta.w;
  const h = W.meta.h;
  const IW = w * CELL + 2 * MARG;
  const IH = h * CELL + 2 * MARG;

  useEffect(() => {
    j("/api/catalog").then(setCatalog).catch(() => {});
    j("/api/openable").then((r) => setOpenable(new Set(r.ids || []))).catch(() => {});
  }, []);

  useEffect(() => {
    if (focusX !== undefined && focusY !== undefined && containerRef.current) {
      const el = containerRef.current;
      const cw = el.clientWidth, ch = el.clientHeight;
      const targetX = MARG + focusX * CELL + CELL / 2;
      const targetY = MARG + focusY * CELL + CELL / 2;
      const s = 2;
      setPan({
        s,
        x: cw / 2 - targetX * s,
        y: ch / 2 - targetY * s,
      });
    }
  }, [focusX, focusY]);

  const click = (x: number, y: number) => {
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

  return (
    <div className="flex gap-4 flex-1">
      <div
        ref={containerRef}
        className="relative flex-1 overflow-hidden bg-stone-950 rounded border border-stone-700"
        style={{ height: "70vh" }}
        onMouseDown={(e) => {
          const start = { x: e.clientX - pan.x, y: e.clientY - pan.y };
          const onMove = (ev: MouseEvent) => setPan((p) => ({ ...p, x: ev.clientX - start.x, y: ev.clientY - start.y }));
          const onUp = () => {
            window.removeEventListener("mousemove", onMove);
            window.removeEventListener("mouseup", onUp);
          };
          window.addEventListener("mousemove", onMove);
          window.addEventListener("mouseup", onUp);
        }}
        onWheel={(e) => {
          e.preventDefault();
          setPan((p) => {
            const s = Math.min(4, Math.max(0.5, p.s * (e.deltaY < 0 ? 1.1 : 0.9)));
            return { ...p, s };
          });
        }}
      >
        <div
          style={{
            transform: `translate(${pan.x}px, ${pan.y}px) scale(${pan.s})`,
            transformOrigin: "0 0",
            width: IW,
            height: IH,
            position: "relative",
          }}
        >
          <img src={`/api/worlds/${wid}/map.png`} style={{ position: "absolute", inset: 0 }} draggable={false} />
          <svg width={IW} height={IH} style={{ position: "absolute", inset: 0 }}>
            {W.grid.map((row: any, y: number) =>
              row.map((_: any, x: number) => (
                <rect
                  key={`${x}-${y}`}
                  x={MARG + x * CELL}
                  y={MARG + y * CELL}
                  width={CELL}
                  height={CELL}
                  fill="transparent"
                  stroke={sel?.x === x && sel?.y === y ? "#fbbf24" : "transparent"}
                  strokeWidth={sel?.x === x && sel?.y === y ? 3 : 0}
                  onClick={() => click(x, y)}
                  style={{ cursor: "pointer" }}
                />
              ))
            )}
            {focusX !== undefined && focusY !== undefined && (
              <rect
                x={MARG + focusX * CELL}
                y={MARG + focusY * CELL}
                width={CELL}
                height={CELL}
                fill="none"
                stroke="#22c55e"
                strokeWidth={4}
                strokeDasharray="8 4"
                style={{ pointerEvents: "none" }}
              />
            )}
          </svg>
        </div>
        <div className="absolute top-2 right-2 flex gap-1">
          <button
            onClick={() => setPan((p) => ({ ...p, s: Math.min(4, p.s * 1.2) }))}
            className="px-2 py-1 rounded bg-stone-800/80 hover:bg-stone-700 text-xs border border-stone-600"
          >
            +
          </button>
          <button
            onClick={() => setPan((p) => ({ ...p, s: Math.max(0.5, p.s * 0.8) }))}
            className="px-2 py-1 rounded bg-stone-800/80 hover:bg-stone-700 text-xs border border-stone-600"
          >
            −
          </button>
          <button
            onClick={() => {
              if (containerRef.current && focusX !== undefined && focusY !== undefined) {
                const el = containerRef.current;
                const cw = el.clientWidth, ch = el.clientHeight;
                const targetX = MARG + focusX * CELL + CELL / 2;
                const targetY = MARG + focusY * CELL + CELL / 2;
                setPan({ s: 2, x: cw / 2 - targetX * 2, y: ch / 2 - targetY * 2 });
              }
            }}
            className="px-2 py-1 rounded bg-stone-800/80 hover:bg-stone-700 text-xs border border-stone-600"
            title="Recentrer"
          >
            ⊡
          </button>
        </div>
      </div>

      <div className="w-80 space-y-3 overflow-y-auto" style={{ maxHeight: "70vh" }}>
        {sel && (
          <div className="bg-stone-800 rounded-lg p-3 border border-stone-700">
            <div className="text-amber-400 font-semibold mb-2">Tuile {sel.id} · r{sel.k}</div>
            <div className="text-xs space-y-1">
              <div><b>Codes H/B/G/D :</b> {formatEdges(sel.e)}</div>
              <div className="text-stone-400"><b>Position :</b> ({sel.x}, {sel.y}) — grille {w}×{h}</div>
              {insp?.t?.tab && (
                <div><b>Rencontres :</b> {insp.t.tab.length} entrées d20</div>
              )}
              {isOpenable ? (
                <button
                  onClick={() => onOpenInterieur(sel.x, sel.y)}
                  className="mt-2 px-3 py-1.5 rounded bg-amber-700 hover:bg-amber-600 text-sm w-full"
                >
                  Ouvrir l'Intérieur (P22)
                </button>
              ) : (
                <div className="text-stone-500 italic mt-2">— pas de plan intérieur —</div>
              )}
            </div>
          </div>
        )}
        {!sel && (
          <div className="text-stone-400 text-xs text-center py-4">
            Cliquez sur une tuile pour l'inspecter
          </div>
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Carte Intérieur
// ---------------------------------------------------------------------------
function CarteInterieur({ wid, x, y }: { wid: string; x: number; y: number }) {
  const [sat, setSat] = useState(1);
  const [err, setErr] = useState(false);
  const src = `/api/worlds/${wid}/interieur/${x}/${y}?sat=${sat}`;

  return (
    <div className="bg-stone-900 rounded-lg border border-stone-700 p-3 flex-1">
      <div className="text-amber-400 font-semibold mb-2">Intérieur ({x}, {y})</div>
      {err ? (
        <div className="text-red-400 text-xs">Image indisponible — tuile non ouvrable ou hors limites.</div>
      ) : (
        <img src={src} className="rounded border border-stone-700 max-w-full" onError={() => setErr(true)} />
      )}
      <label className="text-xs block mt-2 text-stone-300">
        Saturation : {sat.toFixed(1)}
        <input
          type="range"
          min={0}
          max={1}
          step={0.1}
          value={sat}
          onChange={(e) => { setSat(+e.target.value); setErr(false); }}
          className="w-full mt-1"
        />
      </label>
    </div>
  );
}
