import { useEffect, useRef, useState, useCallback } from "react";
import { j, post, rotEdges, formatEdges } from "./api";

const CELL = 72;
const MARG = 12;

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------
type Echelle = "continent" | "royaume" | "duche" | "tactique" | "interieur";

interface HexData {
  echelle: string;
  hex: Record<string, {
    biome?: string;
    tuiles?: number[][];
    capitale?: boolean;
    cap_xy?: number[];  // CORRECTIF v1.16 : coordonnées exactes de la capitale [x, y]
    cx: number;
    cy: number;
    nom?: string;
    idx?: number;
    royaume_id?: number;
  }>;
  titre?: string;
  royaume_id?: number;
}

interface Selection {
  echelle: Echelle;
  hexId?: string;
  tuileX?: number;
  tuileY?: number;
  royaumeId?: number;
}

// ---------------------------------------------------------------------------
// Props
// ---------------------------------------------------------------------------
interface MapNavigatorProps {
  wid: string;
  W: any;
}

// ---------------------------------------------------------------------------
// CORRECTIF 2 : Helper pour normaliser le titre à l'échelle Royaume
// ---------------------------------------------------------------------------
function normaliserTitreRoyaume(titre: string | undefined): string {
  if (!titre) return "Royaume";
  // Remplace les titres féodaux par "Royaume de" pour cohérence d'échelle
  return titre
    .replace(/^Duché de /, "Royaume de ")
    .replace(/^Duché d'/, "Royaume d'")
    .replace(/^Comté de /, "Royaume de ")
    .replace(/^Comté d'/, "Royaume d'")
    .replace(/^Principauté de /, "Royaume de ")
    .replace(/^Principauté d'/, "Royaume d'")
    .replace(/^Baronnie de /, "Royaume de ")
    .replace(/^Baronnie d'/, "Royaume d'")
    .replace(/^Marquisat de /, "Royaume de ")
    .replace(/^Marquisat d'/, "Royaume d'")
    .replace(/^Région de /, "Royaume de ")
    .replace(/^Région d'/, "Royaume d'");
}

// ---------------------------------------------------------------------------
// Composant principal
// ---------------------------------------------------------------------------
export default function MapNavigator({ wid, W }: MapNavigatorProps) {
  const [echelle, setEchelle] = useState<Echelle>("continent");
  const [selection, setSelection] = useState<Selection>({ echelle: "continent" });
  const [continentData, setContinentData] = useState<HexData | null>(null);
  const [ducheData, setDucheData] = useState<HexData | null>(null);
  const [royaumesIndex, setRoyaumesIndex] = useState<any[]>([]);
  const [royaumeData, setRoyaumeData] = useState<HexData | null>(null);
  const [loading, setLoading] = useState(true);

  // Chargement des données hex au montage
  useEffect(() => {
    setLoading(true);
    Promise.all([
      j(`/api/worlds/${wid}/hex/continent`).catch(() => null),
      j(`/api/worlds/${wid}/hex/duche`).catch(() => null),
      j(`/api/worlds/${wid}/royaumes`).catch(() => []),
    ]).then(([cont, duch, royIdx]) => {
      setContinentData(cont);
      setDucheData(duch);
      setRoyaumesIndex(royIdx);
      setLoading(false);
    });
  }, [wid]);

  // Navigation vers une échelle inférieure
  const descendre = (nextEchelle: Echelle, hexId?: string, tuileX?: number, tuileY?: number, royaumeId?: number) => {
    setSelection({ echelle: nextEchelle, hexId, tuileX, tuileY, royaumeId });
    setEchelle(nextEchelle);
  };

  // CORRECTIF 2 : Charger les données d'un royaume avec titre normalisé
  const chargerRoyaume = async (rid: number) => {
    try {
      const data = await j(`/api/worlds/${wid}/royaume/${rid}`);
      // Normalisation du titre pour l'échelle Royaume
      const titreNormalise = normaliserTitreRoyaume(data.titre);
      setRoyaumeData({ ...data, titre: titreNormalise });
      descendre("royaume", `royaume_${rid}`, undefined, undefined, rid);
    } catch (e) {
      console.error("Erreur chargement royaume:", e);
    }
  };

  // Remonter d'une échelle
  const remonter = () => {
    if (echelle === "interieur") descendre("tactique", selection.hexId);
    else if (echelle === "tactique") descendre("duche");
    else if (echelle === "duche") descendre("continent");
    else if (echelle === "royaume") descendre("continent");
  };

  // Fil d'Ariane
  const filAriane = [];
  if (continentData) filAriane.push({ label: "Continent", echelle: "continent" as Echelle });
  if (echelle === "royaume" && royaumeData) {
    filAriane.push({ label: royaumeData.titre || "Royaume", echelle: "royaume" as Echelle });
  } else if ((echelle === "duche" || echelle === "tactique" || echelle === "interieur") && royaumesIndex.length > 0) {
    filAriane.push({ label: "Royaumes", echelle: "royaume" as Echelle });
  }
  if (echelle === "duche") filAriane.push({ label: "Duché", echelle: "duche" as Echelle });
  if (echelle === "tactique") filAriane.push({ label: "Tactique", echelle: "tactique" as Echelle });
  if (echelle === "interieur") filAriane.push({ label: "Intérieur", echelle: "interieur" as Echelle });

  return (
    <div className="flex flex-col h-full gap-3">
      {/* Barre de navigation hiérarchique */}
      <div className="flex items-center gap-2 bg-stone-800 rounded-lg p-2 border border-stone-700">
        {filAriane.map((etape, i) => (
          <div key={etape.echelle} className="flex items-center gap-2">
            {i > 0 && <span className="text-stone-500">›</span>}
            <button
              onClick={() => {
                if (etape.echelle === "continent") descendre("continent");
                else if (etape.echelle === "royaume") {
                  if (royaumeData) descendre("royaume", selection.hexId);
                }
                else if (etape.echelle === "duche") descendre("duche");
                else if (etape.echelle === "tactique") descendre("tactique", undefined, selection.tuileX, selection.tuileY);
              }}
              className={`px-2 py-1 rounded text-xs ${
                echelle === etape.echelle
                  ? "bg-amber-700 text-white"
                  : "text-stone-300 hover:bg-stone-700"
              }`}
            >
              {etape.label}
            </button>
          </div>
        ))}
        {echelle !== "continent" && (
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
        <div className="text-stone-400 text-center py-8">Chargement des cartes hex…</div>
      ) : echelle === "continent" ? (
        <CarteHex
          data={continentData}
          onClickHex={(hexId) => {
            const hex = continentData?.hex[hexId];
            if (hex?.idx !== undefined) {
              chargerRoyaume(hex.idx);
            }
          }}
          titre="Continent (1 hex = 1 royaume, 100 km)"
          couleurParNom={true}
        />
      ) : echelle === "royaume" ? (
        <CarteHex
          data={royaumeData}
          onClickHex={(hexId) => {
            const hex = royaumeData?.hex[hexId];
            if (hex?.tuiles?.[0]) {
              descendre("duche", hexId, hex.tuiles[0][0], hex.tuiles[0][1]);
            }
          }}
          titre={`${royaumeData?.titre || "Royaume"} — 1 hex ≈ 25 km`}
          couleurParNom={false}
        />
      ) : echelle === "duche" ? (
        <CarteHex
          data={ducheData}
          onClickHex={(hexId) => {
            const hex = ducheData?.hex[hexId];
            if (!hex) return;
            // CORRECTIF v1.16 : Si l'hex contient la capitale, on centre sur cap_xy,
            // sinon on utilise la première tuile du bloc 2x2.
            const target = hex.capitale && hex.cap_xy ? hex.cap_xy : hex.tuiles?.[0];
            if (target) {
              descendre("tactique", hexId, target[0], target[1]);
            }
          }}
          titre={`Duché (1 hex = 2×2 tuiles tactiques, 5 km) — ${W.meta.w}×${W.meta.h} tuiles`}
          couleurParNom={false}
        />
      ) : echelle === "tactique" ? (
        <CarteTactique
          wid={wid}
          W={W}
          focusX={selection.tuileX}
          focusY={selection.tuileY}
          onOpenInterieur={(x, y) => descendre("interieur", selection.hexId, x, y)}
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
// Carte Hex (Continent, Royaume ou Duché)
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

  // Calculer les bornes pour centrer la carte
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

  // Couleurs par biome
  const BIOME_COLORS: Record<string, string> = {
    PL: "#b4dca0", FO: "#508c50", DE: "#dcc88c", MO: "#a0a0a0",
    MA: "#648c64", EA: "#64a0dc", TU: "#dce0e0", JU: "#28783c",
    UD: "#643c8c", VI: "#c8a878", CD: "#a07850",
  };

  const getHexColor = (hex: any, idx: number) => {
    if (hex.capitale) return "#ffd700"; // Or pour les capitales
    if (couleurParNom && hex.nom) {
      const hash = hex.nom.split("").reduce((a: number, c: string) => a + c.charCodeAt(0), 0);
      const hues = ["#c85050", "#5080c8", "#50c878", "#c8a050", "#9050c8", "#c85090"];
      return hues[hash % hues.length];
    }
    return BIOME_COLORS[hex.biome] || "#888888";
  };

  return (
    <div className="bg-stone-900 rounded-lg border border-stone-700 p-3 flex-1">
      <div className="text-amber-400 font-semibold mb-2">{titre}</div>
      <div className="relative overflow-auto bg-stone-950 rounded border border-stone-700" style={{ maxHeight: "70vh" }}>
        <svg width={width} height={height} style={{ display: "block" }}>
          {hexes.map(([hexId, hex]) => {
            const r = data.echelle === "continent" ? 60 : data.echelle === "royaume" ? 50 : 40;
            const cx = hex.cx - minX + padding;
            const cy = hex.cy - minY + padding;
            const isHovered = hovered === hexId;

            const pts = Array.from({ length: 6 }, (_, i) => {
              const angle = (Math.PI / 3) * i - Math.PI / 6;
              return `${cx + r * Math.cos(angle)},${cy + r * Math.sin(angle)}`;
            }).join(" ");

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
                  fill={getHexColor(hex, hex.idx ?? 0)}
                  stroke={isHovered ? "#fbbf24" : "#2a2a2a"}
                  strokeWidth={isHovered ? 3 : 1}
                  opacity={isHovered ? 1 : 0.85}
                />
                {hex.capitale && (
                  <text x={cx} y={cy - r * 0.3} textAnchor="middle" fontSize={r * 0.4} fill="#000">👑</text>
                )}
                <text
                  x={cx}
                  y={cy + r * 0.1}
                  textAnchor="middle"
                  fontSize={r * 0.25}
                  fill="#000"
                  fontWeight="bold"
                  style={{ pointerEvents: "none" }}
                >
                  {couleurParNom ? (hex.nom?.slice(0, 8) ?? hexId) : hexId}
                </text>
                {hex.biome && !couleurParNom && (
                  <text
                    x={cx}
                    y={cy + r * 0.4}
                    textAnchor="middle"
                    fontSize={r * 0.2}
                    fill="#333"
                    style={{ pointerEvents: "none" }}
                  >
                    {hex.biome}
                  </text>
                )}
              </g>
            );
          })}
        </svg>
      </div>
      {hovered && data.hex[hovered] && (
        <div className="mt-2 text-xs bg-stone-800 rounded p-2 border border-stone-700">
          <b>{data.hex[hovered].nom || hovered}</b>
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

  // Centrer sur la tuile focus au chargement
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
