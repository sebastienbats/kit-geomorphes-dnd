import { useEffect, useRef, useState } from "react";
import { j, post, rotEdges } from "./api";

const CELL = 72;
const MARG = 12;

const Btn = ({ className = "", children, ...props }: any) => (
  <button {...props} className={`px-3 py-1.5 rounded bg-amber-700 hover:bg-amber-600 text-sm ${className}`}>
    {children}
  </button>
);

const Card = ({ title, children }: any) => (
  <div className="bg-stone-800 rounded-lg p-3 border border-stone-700">
    <div className="text-amber-400 font-semibold mb-2">{title}</div>
    {children}
  </div>
);

export default function App() {
  const [worlds, setWorlds] = useState<any[]>([]);
  const [wid, setWid] = useState<string | null>(null);
  const [tab, setTab] = useState("carte");
  const [job, setJob] = useState<any>(null);
  const jobWidRef = useRef<string | null>(null);

  const refresh = () => j("/api/worlds").then(setWorlds);

  useEffect(() => {
    refresh();
  }, []);

  useEffect(() => {
    if (!job) return;
    const t = setInterval(async () => {
      const s = await j("/api/jobs/" + job.job_id);
      setJob({ ...job, ...s });
      if (s.status === "done" || s.status === "error") {
        clearInterval(t);
        refresh();
        if (s.status === "done" && jobWidRef.current) setWid(jobWidRef.current);
      }
    }, 900);
    return () => clearInterval(t);
  }, [job]);

  const create = async (f: any) => {
    const r = await post("/api/worlds", f);
    jobWidRef.current = r.world_id;
    setJob({ ...r, status: "running", stage: "initialisation", pct: 0 });
  };

  return (
    <div className="h-screen flex flex-col">
      <header className="flex items-center gap-3 px-4 py-2 bg-stone-950 border-b border-stone-700">
        <span className="text-amber-400 font-bold text-lg">🗺️ Kit Géomorphes — Atelier</span>
        <nav className="flex gap-1 ml-6">
          {["carte", "dynamique", "rencontres", "quetes", "interieur", "atlas", "heraldique", "audit"].map((t) => (
            <button
              key={t}
              onClick={() => setTab(t)}
              className={`px-3 py-1 rounded text-sm ${tab === t ? "bg-amber-700" : "hover:bg-stone-800"}`}
            >
              {t}
            </button>
          ))}
        </nav>
        <span className="ml-auto text-xs text-stone-400">{wid ? "monde " + wid.slice(0, 6) : ""}</span>
      </header>
      <div className="flex flex-1 overflow-hidden">
        <aside className="w-64 border-r border-stone-700 p-3 overflow-y-auto space-y-3">
          <NewWorld onCreate={create} />
          {job && typeof job === "object" && job.status && (
            <div className="text-xs bg-stone-800 p-2 rounded">
              {job.status === "error" ? (
                "❌ " + job.stage
              ) : (
                <>
                  ⏳ {job.stage}
                  <div className="h-1 bg-stone-700 mt-1">
                    <div className="h-1 bg-amber-500" style={{ width: job.pct + "%" }} />
                  </div>
                </>
              )}
            </div>
          )}
          <div className="space-y-2">
            {worlds.map((w) => (
              <button
                key={w.id}
                onClick={() => {
                  setWid(w.id);
                  setTab("carte");
                }}
                className={`w-full text-left p-2 rounded border ${
                  wid === w.id ? "border-amber-500 bg-stone-800" : "border-stone-700 hover:bg-stone-800"
                }`}
              >
                <img src={`/api/worlds/${w.id}/map.png`} className="w-full rounded mb-1" loading="lazy" />
                <div className="text-xs">
                  {w.name} · seed {w.seed}
                </div>
              </button>
            ))}
          </div>
        </aside>
        <main className="flex-1 overflow-auto p-4">
          {wid ? <Workspace wid={wid} tab={tab} /> : <div className="text-stone-400">Créez ou sélectionnez un monde…</div>}
        </main>
      </div>
    </div>
  );
}

function NewWorld({ onCreate }: any) {
  const [f, setF] = useState({ seed: "", w: 11, h: 8, royaumes: 4, ans: 8 });
  return (
    <Card title="Nouveau monde">
      <div className="grid grid-cols-2 gap-2 text-xs">
        {["seed", "w", "h", "royaumes", "ans"].map((k) => (
          <input
            key={k}
            placeholder={k}
            value={(f as any)[k]}
            onChange={(e) => setF({ ...f, [k]: e.target.value })}
            className="bg-stone-900 border border-stone-700 rounded px-2 py-1"
          />
        ))}
        <Btn
          className="col-span-2"
          onClick={() =>
            onCreate({
              seed: f.seed ? +f.seed : null,
              w: +f.w,
              h: +f.h,
              royaumes: +f.royaumes,
              ans: +f.ans,
            })
          }
        >
          Générer 🎲
        </Btn>
      </div>
    </Card>
  );
}

function Workspace({ wid, tab }: { wid: string; tab: string }) {
  const [W, setW] = useState<any>(null);
  useEffect(() => {
    (async () => {
      const [meta, grid, monde, etats, fiches, ev, tables, quetes, bords] = await Promise.all(
        ["meta", "grid", "monde", "etats", "fiches", "ev", "tables", "quetes", "bords"].map((k) =>
          j(`/api/worlds/${wid}/data/${k}`).catch(() => null)
        )
      );
      setW({ meta, grid, monde, etats, fiches, ev, tables, quetes, bords });
    })();
  }, [wid]);
  if (!W || !W.meta) return <div>chargement…</div>;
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

function usePanZoom() {
  const [v, setV] = useState({ s: 1, x: 0, y: 0 });
  const drag = useRef<any>(null);
  const onWheel = (e: any) => {
    e.preventDefault();
    const s = Math.min(4, Math.max(0.4, v.s * (e.deltaY < 0 ? 1.15 : 0.87)));
    setV({ ...v, s });
  };
  const down = (e: any) => (drag.current = { x: e.clientX - v.x, y: e.clientY - v.y });
  const move = (e: any) => {
    if (drag.current) setV({ ...v, x: e.clientX - drag.current.x, y: e.clientY - drag.current.y });
  };
  const up = () => (drag.current = null);
  return { v, setV, onWheel, down, move, up };
}

function Carte({ wid, W }: { wid: string; W: any }) {
  const [sel, setSel] = useState<any>(null);
  const [cal, setCal] = useState({ bords: true, peages: true, quetes: true });
  const [insp, setInsp] = useState<any>(null);
  const [int, setTabInt] = useState<any>(null);
  const pz = usePanZoom();
  const w = W.meta.w;
  const h = W.meta.h;
  const IW = w * CELL + 2 * MARG;
  const IH = h * CELL + 2 * MARG;
  const CATCACHE: any = {};
  fetch("/api/catalog")
    .then((r) => r.json())
    .then((d) => Object.assign(CATCACHE, d))
    .catch(() => {});

  const click = (x: number, y: number) => {
    const [id, k] = W.grid[y][x];
    const e = rotEdges(CATCACHE[id]?.edges || [], k);
    setSel({ x, y, id, k, e });
    fetch(`/api/worlds/${wid}/tables/local?x=${x}&y=${y}`)
      .then((r) => r.json())
      .then((t) =>
        fetch(`/api/worlds/${wid}/bataille?tid=${id}`)
          .then((r) => r.json())
          .then((b) => setInsp({ t, b }))
      );
  };

  return (
    <div className="flex gap-4 h-full">
      <div
        className="relative flex-1 overflow-hidden bg-stone-950 rounded border border-stone-700"
        onWheel={pz.onWheel}
        onMouseDown={pz.down}
        onMouseMove={pz.move}
        onMouseUp={pz.up}
        onMouseLeave={pz.up}
      >
        <div
          style={{
            transform: `translate(${pz.v.x}px,${pz.v.y}px) scale(${pz.v.s})`,
            transformOrigin: "0 0",
            width: IW,
            height: IH,
            position: "relative",
          }}
        >
          <img src={`/api/worlds/${wid}/map.png`} style={{ position: "absolute", inset: 0 }} draggable={false} />
          <svg width={IW} height={IH} style={{ position: "absolute", inset: 0 }}>
            {cal.bords &&
              W.bords?.map((b: any, i: number) => (
                <line
                  key={i}
                  x1={MARG + (b[0] + (b[2] ? 1 : 0.5)) * CELL}
                  y1={MARG + (b[1] + (b[3] ? 1 : 0.5)) * CELL}
                  x2={MARG + (b[0] + (b[2] ? 1 : 0.5)) * CELL + (b[2] ? 0 : CELL)}
                  y2={MARG + (b[1] + (b[3] ? 1 : 0.5)) * CELL + (b[3] ? 0 : CELL)}
                  stroke="#f43f5e"
                  strokeWidth={2}
                  strokeDasharray="6 4"
                />
              ))}
            {cal.peages &&
              W.monde?.peages?.map((p: any, i: number) => (
                <circle
                  key={i}
                  cx={MARG + p.x * CELL + CELL / 2}
                  cy={MARG + p.y * CELL + CELL / 2}
                  r={6}
                  fill={p.etat === "detruit" ? "#111" : p.etat === "ferme" ? "#dc2626" : p.etat === "franc" ? "#fff" : "#b45309"}
                  stroke="#000"
                />
              ))}
            {cal.quetes &&
              W.quetes?.map((q: any, i: number) => (
                <text key={i} x={MARG + q.coord[0] * CELL + 8} y={MARG + q.coord[1] * CELL + 20} fontSize={18}>
                  📍
                </text>
              ))}
            {sel && <rect x={MARG + sel.x * CELL} y={MARG + sel.y * CELL} width={CELL} height={CELL} fill="none" stroke="#fbbf24" strokeWidth={3} />}
            {W.grid.map((row: any, y: number) =>
              row.map((_: any, x: number) => (
                <rect
                  key={x + "-" + y}
                  x={MARG + x * CELL}
                  y={MARG + y * CELL}
                  width={CELL}
                  height={CELL}
                  fill="transparent"
                  onClick={() => click(x, y)}
                  style={{ cursor: "pointer" }}
                />
              ))
            )}
          </svg>
        </div>
      </div>
      <div className="w-80 space-y-3 overflow-y-auto">
        <Card title="Calques">
          <div className="flex gap-2 text-xs">
            {Object.keys(cal).map((k) => (
              <label key={k}>
                <input
                  type="checkbox"
                  checked={(cal as any)[k]}
                  onChange={() => setCal({ ...cal, [k]: !(cal as any)[k] })}
                />{" "}
                {k}
              </label>
            ))}
          </div>
        </Card>
        {sel && (
          <Card title={`Tuile ${sel.id} · r${sel.k}`}>
            <div className="text-xs space-y-1">
              <div>Codes H/B/G/D : {sel.e.map((e: any) => e[0] + (e[1] ? ":" + e[1] : "")).join(" | ")}</div>
              {insp && (
                <>
                  <div>
                    <b>Rencontres locales :</b> {insp.t?.length || 0} entrées d20
                  </div>
                  {insp.b?.panneau && <div className="text-rose-400">⚔ {insp.b.panneau} — {insp.b.modifs}</div>}
                </>
              )}
              <Btn onClick={() => setTabInt({ x: sel.x, y: sel.y })}>Ouvrir l'Intérieur (P22)</Btn>
            </div>
          </Card>
        )}
        {int && <InterieurView wid={wid} x={int.x} y={int.y} />}
      </div>
    </div>
  );
}

function InterieurView({ wid, x, y }: { wid: string; x: number; y: number }) {
  const [sat, setSat] = useState(1);
  return (
    <Card title={`Intérieur (${x},${y})`}>
      <img src={`/api/worlds/${wid}/interieur/${x}/${y}?sat=${sat}`} className="rounded border border-stone-700" />
      <label className="text-xs">
        saturation{" "}
        <input type="range" min={0} max={1} step={0.1} value={sat} onChange={(e) => setSat(+e.target.value)} />
      </label>
    </Card>
  );
}

function Dynamique({ wid, W }: { wid: string; W: any }) {
  const [an, setAn] = useState(W.meta.ans);
  const evs = W.ev?.filter((e: any) => e[0] === an) || [];
  return (
    <div className="space-y-3">
      <Card title={`An ${an} / ${W.meta.ans}`}>
        <input
          type="range"
          min={1}
          max={W.meta.ans}
          value={an}
          onChange={(e) => setAn(+e.target.value)}
          className="w-full"
        />
        <img src={`/api/worlds/${wid}/map.png?an=${an}`} className="rounded border border-stone-700 mt-2" />
      </Card>
      <Card title="Événements de l'année">
        <ul className="text-xs space-y-1">
          {evs.map((e: any, i: number) => (
            <li key={i}>• {e[1]}</li>
          ))}
        </ul>
      </Card>
      <Card title="GIF complet">
        <img src={`/api/worlds/${wid}/dyn.gif`} className="rounded" />
      </Card>
    </div>
  );
}

function Rencontres({ wid, W }: { wid: string; W: any }) {
  const [dep, setDep] = useState("0,0");
  const [arr, setArr] = useState("5,5");
  const [jr, setJr] = useState<any>(null);
  return (
    <div className="grid grid-cols-2 gap-4">
      <div className="space-y-3">
        {Object.entries(W.tables?.tables || {}).map(([f, tab]: any) => (
          <details key={f} className="bg-stone-800 rounded p-2 text-xs">
            <summary className="text-amber-400">
              {f} {W.tables.fam_sit[f]?.length ? "[" + W.tables.fam_sit[f].join(",") + "]" : ""}
            </summary>
            <table className="w-full mt-1">
              <tbody>
                {tab.map((r: any, i: number) => (
                  <tr key={i}>
                    <td className="pr-2">
                      {r[0]}–{r[1]}
                    </td>
                    <td>
                      {r[2]} {r[3]}
                    </td>
                    <td className="text-stone-400">{(r[4] || []).join(",")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </details>
        ))}
      </div>
      <Card title="Simulateur de voyage">
        <div className="space-y-2 text-xs">
          <input
            value={dep}
            onChange={(e) => setDep(e.target.value)}
            className="bg-stone-900 border border-stone-700 rounded px-2 py-1 w-24"
          />{" "}
          →{" "}
          <input
            value={arr}
            onChange={(e) => setArr(e.target.value)}
            className="bg-stone-900 border border-stone-700 rounded px-2 py-1 w-24"
          />
          <Btn
            onClick={async () =>
              setJr(
                await post(`/api/worlds/${wid}/voyage`, {
                  dep: dep.split(",").map(Number),
                  arr: arr.split(",").map(Number),
                })
              )
            }
          >
            Voyager 🎲
          </Btn>
          {jr && (
            <ol className="list-decimal ml-4 space-y-1">
              {jr.journal.map((r: any, i: number) => (
                <li key={i}>
                  Jour {r[0]} ({r[1]},{r[2]}) [{r[3]}] : <b>{r[4]}</b>{" "}
                  {r[6]?.length ? "(" + r[6].join(",") + ")" : ""}
                </li>
              ))}
            </ol>
          )}
        </div>
      </Card>
    </div>
  );
}

function Quetes({ W }: { W: any }) {
  return (
    <div className="grid grid-cols-2 gap-4">
      {W.quetes?.map((q: any) => (
        <Card key={q.id} title={`${q.id} — ${q.titre} (${q.reward} po)`}>
          <div className="text-xs space-y-1">
            <i>{q.accroche}</i>
            <div>
              👤 {q.commanditaire} · 📍 {q.lieu} {JSON.stringify(q.coord)}
            </div>
            <div>
              🎯 {q.objectif} · ⚔ {q.antagoniste}
            </div>
            <div>🎬 {q.scenes.join(" → ")}</div>
            <div className="text-stone-400">⚠ {q.complications.join(" · ")}</div>
          </div>
        </Card>
      ))}
    </div>
  );
}

function Interieur({ wid, W }: { wid: string; W: any }) {
  const [c, setC] = useState("4,4");
  const [x, y] = c.split(",").map(Number);
  return (
    <Card title="Ouvrir un plan Intérieur (P22)">
      <div className="text-xs space-y-2">
        <input
          value={c}
          onChange={(e) => setC(e.target.value)}
          className="bg-stone-900 border border-stone-700 rounded px-2 py-1 w-24"
        />{" "}
        (x,y)
        <InterieurView wid={wid} x={x} y={y} />
      </div>
    </Card>
  );
}

function Exports({ wid }: { wid: string }) {
  const [msg, setMsg] = useState("");
  const run = async (p: string) => {
    setMsg("⏳ " + p);
    const r = await post(`/api/worlds/${wid}/${p}`);
    setMsg("job " + r.job_id);
  };
  return (
    <Card title="Exports du monde">
      <div className="flex flex-wrap gap-2 text-xs">
        <Btn onClick={() => run("atlas")}>Atlas PDF</Btn>
        <Btn onClick={() => run("foundry")}>Module Foundry (.zip)</Btn>
        <a className="px-3 py-1.5 rounded bg-stone-700" href={`/api/worlds/${wid}/atlas.pdf`}>
          atlas.pdf
        </a>
        <a className="px-3 py-1.5 rounded bg-stone-700" href={`/api/worlds/${wid}/foundry.zip`}>
          foundry.zip
        </a>
        <a className="px-3 py-1.5 rounded bg-stone-700" href={`/api/worlds/${wid}/md.zip`}>
          world.md.zip
        </a>
        <a className="px-3 py-1.5 rounded bg-stone-700" href={`/api/worlds/${wid}/vtt/foundry`}>
          vtt foundry.json
        </a>
        <a className="px-3 py-1.5 rounded bg-stone-700" href={`/api/worlds/${wid}/vtt/roll20`}>
          vtt roll20.json
        </a>
        <a className="px-3 py-1.5 rounded bg-stone-700" href={`/api/worlds/${wid}/dyn.gif`} download>
          dyn.gif
        </a>
        <span className="self-center text-amber-400">{msg}</span>
      </div>
    </Card>
  );
}

function Heraldique() {
  const [n, setN] = useState(8);
  const [s, setS] = useState(1);
  const [u, setU] = useState("");
  return (
    <Card title="Feuille d'armorial (P17+)">
      <div className="text-xs space-y-2">
        n=
        <input
          type="number"
          value={n}
          onChange={(e) => setN(+e.target.value)}
          className="w-16 bg-stone-900 border border-stone-700 rounded px-1"
        />
        seed=
        <input
          type="number"
          value={s}
          onChange={(e) => setS(+e.target.value)}
          className="w-24 bg-stone-900 border border-stone-700 rounded px-1"
        />
        <Btn onClick={() => setU(`/api/heraldique/sheet?n=${n}&seed=${s}&t=${Date.now()}`)}>Générer</Btn>
        {u && <img src={u} className="rounded border border-stone-700" />}
      </div>
    </Card>
  );
}

function Audit() {
  const [r, setR] = useState<any>(null);
  return (
    <Card title="Audit d'exhaustivité (Intérieur)">
      <Btn onClick={() => j("/api/audit").then(setR)}>Lancer l'audit</Btn>
      {r && <pre className="text-xs mt-2 whitespace-pre-wrap bg-stone-900 p-2 rounded">{r.report.join("\n")}</pre>}
    </Card>
  );
}
