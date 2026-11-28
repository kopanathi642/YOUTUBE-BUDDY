/* Growth → Automations: an n8n-style builder. Drag boxes onto the canvas, wire them, set them up, run, and see what each
   box found. The server (app/automation.py) is the source of truth for box types, checks and limits. */
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ArrowLeft, Bell, CircleCheck, CircleX, Clapperboard, Clock, FileText, Filter, GitBranch, Globe, Lightbulb, ListOrdered, ListPlus,
  Loader2, Mail, MessageSquare, MousePointerClick, Play, PlaySquare, Plus, Power, Rss, Save, Search, Trash2, TrendingUp, Upload, Workflow, CopyCheck } from "lucide-react";
import { api } from "../api";
import { useToast } from "../App";

/* eslint-disable @typescript-eslint/no-explicit-any */
type Param = { key: string; label: string; type: string; default?: any; options?: [string, string][]; placeholder?: string; required?: boolean; min?: number; max?: number; show_if?: Record<string, string> };
type BoxType = { type: string; cat: "start" | "source" | "logic" | "ai" | "action"; label: string; summary: string; params: Param[]; outs: string[] };
type GNode = { id: string; type: string; params: Record<string, any>; ui?: { x: number; y: number } };
type GEdge = { from: string; to: string; out?: string };
type Graph = { nodes: GNode[]; edges: GEdge[] };
type NodeRun = { status: string; in: number; out: number; ms?: number; error?: string; note?: string; outs?: Record<string, number> | null; sample?: any[] };
type RunT = { id: string; trigger: string; status: string; nodes: Record<string, NodeRun>; summary: any; error: string | null; created_at: string; finished_at: string | null };
type Auto = { id: string; name: string; enabled: boolean; graph: Graph; trigger: string; next_run_at: string | null; last_run_at: string | null; last_status: string | null; last_run: RunT | null };
type Catalogue = { nodes: BoxType[]; ai_writing: boolean; email: boolean; max_videos: number; templates: { id: string; name: string; about: string; graph: Graph }[] };
type Notice = { id: string; title: string; items: { title: string; url: string; result?: string }[]; automation: string | null; emailed: boolean; read: boolean; created_at: string };

const W = 212, H = 74;
const CATS: { id: BoxType["cat"]; label: string }[] = [{ id: "start", label: "Start" }, { id: "source", label: "Read from the web" }, { id: "logic", label: "Decide" }, { id: "ai", label: "AI" }, { id: "action", label: "Do" }];
const ICON: Record<string, any> = {
  "start.manual": MousePointerClick, "start.schedule": Clock, "start.upload": Upload, "src.youtube_channel": PlaySquare, "src.youtube_search": Search,
  "src.google_trends": TrendingUp, "src.reddit": MessageSquare, "src.rss": Rss, "src.web": Globe, "logic.filter": Filter, "logic.if": GitBranch,
  "logic.dedupe": CopyCheck, "logic.limit": ListOrdered, "ai.idea": Lightbulb, "ai.summary": FileText, "act.add_idea": ListPlus,
  "act.make_video": Clapperboard, "act.notify": Bell, "act.workflow": Workflow,
};
const uid = () => Math.random().toString(36).slice(2, 7);
const ago = (s: string | null) => {
  if (!s) return "never";
  const d = (Date.now() - new Date(s).getTime()) / 1000;
  return d < 60 ? "just now" : d < 3600 ? `${Math.round(d / 60)} min ago` : d < 86400 ? `${Math.round(d / 3600)} h ago` : new Date(s).toLocaleDateString();
};
const when = (s: string | null) => (s ? new Date(s).toLocaleString([], { weekday: "short", hour: "2-digit", minute: "2-digit" }) : "");

function outY(t: BoxType | undefined, out: string) {
  const outs = t?.outs ?? ["out"];
  const i = Math.max(0, outs.indexOf(out));
  return outs.length === 1 ? H / 2 : H * (0.32 + 0.36 * i);
}

function StatusDot({ s }: { s: string | null | undefined }) {
  if (s === "succeeded" || s === "done") return <CircleCheck size={14} className="ga-ok" aria-label="succeeded" />;
  if (s === "failed") return <CircleX size={14} className="ga-bad" aria-label="failed" />;
  if (s === "queued" || s === "running") return <Loader2 size={14} className="spin" aria-label="running" />;
  return null;
}

/* --------------------------------------------------------------------------- list */
export default function GrowthAutomations({ ws, canEdit }: { ws: string; canEdit: boolean }) {
  const toast = useToast();
  const [cat, setCat] = useState<Catalogue | null>(null);
  const [list, setList] = useState<Auto[] | null>(null);
  const [unread, setUnread] = useState(0);
  const [notices, setNotices] = useState<Notice[]>([]);
  const [open, setOpen] = useState<string | null>(null);
  const [picking, setPicking] = useState(false);
  const load = useCallback(async () => {
    if (!ws) return;
    try {
      const [l, n] = await Promise.all([api<{ automations: Auto[]; unread: number }>(`/automations?workspace_id=${ws}`), api<Notice[]>(`/automations/notices?workspace_id=${ws}`)]);
      setList(l.automations); setUnread(l.unread); setNotices(n);
    } catch (e) { toast((e as Error).message); }
  }, [ws, toast]);
  useEffect(() => { api<Catalogue>("/automations/catalogue").then(setCat).catch((e) => toast(e.message)); }, [toast]);
  useEffect(() => { load(); }, [load]);

  async function create(name: string, graph?: Graph) {
    try {
      const a = await api<Auto>("/automations", { method: "POST", body: { workspace_id: ws, name, graph } });
      setPicking(false); await load(); setOpen(a.id);
    } catch (e) { toast((e as Error).message); }
  }
  async function toggle(a: Auto) {
    try { await api(`/automations/${a.id}`, { method: "PUT", body: { enabled: !a.enabled } }); load(); } catch (e) { toast((e as Error).message); }
  }
  async function readAll() { try { await api("/automations/notices/read", { method: "POST", body: { workspace_id: ws } }); load(); } catch { /* ignore */ } }

  if (open && cat) return <Editor id={open} cat={cat} ws={ws} canEdit={canEdit} onBack={() => { setOpen(null); load(); }} />;
  return (
    <div className="ga">
      <section className="card gr-card ga-hero">
        <div className="grow">
          <h3>Automations</h3>
          <div className="dim">Build your own robots like in n8n: read YouTube, Google Trends, Reddit, news feeds or any web page, decide what matters,
            and add ideas to your plan, make videos that wait for your review, message you, or cut Shorts from new uploads.</div>
          <div className="ga-caps">
            <span className={`badge ${cat?.ai_writing ? "ok" : ""}`}>AI writing: {cat?.ai_writing ? "on" : "templates until an AI key is added"}</span>
            <span className={`badge ${cat?.email ? "ok" : ""}`}>Email: {cat?.email ? "ready" : "messages show here (email not set up)"}</span>
            <span className="badge">Never publishes on its own</span>
          </div>
        </div>
        {canEdit && <button className="btn primary" onClick={() => setPicking(true)}><Plus size={15} />New automation</button>}
      </section>

      {picking && cat && <section className="card gr-card">
        <div className="row"><h3 className="grow" style={{ margin: 0 }}>Start from</h3><button className="btn sm ghost" onClick={() => setPicking(false)}>Cancel</button></div>
        <div className="ga-tpls">
          <button className="ga-tpl blank" onClick={() => create("My automation")}><Plus size={18} /><b>Blank canvas</b><span>Start with “Run now” and add boxes yourself.</span></button>
          {cat.templates.map((t) => <button key={t.id} className="ga-tpl" onClick={() => create(t.name, t.graph)}>
            <div className="ga-tpl-icons">{t.graph.nodes.slice(0, 6).map((n) => { const I = ICON[n.type] ?? Workflow; return <I key={n.id} size={14} />; })}</div>
            <b>{t.name}</b><span>{t.about}</span></button>)}
        </div>
      </section>}

      <section className="card gr-card">
        <h3>Your automations</h3>
        {!list ? <div className="spinner" /> : list.length === 0 ? <div className="dim">None yet. Pick a template above to start — most take a minute to set up.</div> :
          <div className="ga-list">{list.map((a) => (
            <div key={a.id} className="ga-item">
              <button className="ga-item-main" onClick={() => setOpen(a.id)}>
                <div className="ga-item-icons">{a.graph.nodes.slice(0, 5).map((n) => { const I = ICON[n.type] ?? Workflow; return <I key={n.id} size={14} />; })}</div>
                <div className="grow"><b>{a.name}</b>
                  <div className="dim small">{a.trigger === "schedule" ? (a.enabled && a.next_run_at ? `Next run ${when(a.next_run_at)}` : "Scheduled · off") : a.trigger === "upload" ? (a.enabled ? "Watching new uploads" : "On new upload · off") : "Runs when you press Run"}
                    {" · "}last run {ago(a.last_run_at)} <StatusDot s={a.last_status} /></div></div>
              </button>
              {canEdit && a.trigger !== "manual" && <button className={`ga-switch ${a.enabled ? "on" : ""}`} role="switch" aria-checked={a.enabled} aria-label={`Turn ${a.name} ${a.enabled ? "off" : "on"}`} onClick={() => toggle(a)}><span /></button>}
            </div>))}</div>}
      </section>

      <section className="card gr-card">
        <div className="row"><h3 className="grow" style={{ margin: 0 }}><Bell size={14} /> Messages {unread > 0 && <span className="badge ok">{unread} new</span>}</h3>
          {unread > 0 && <button className="btn sm ghost" onClick={readAll}>Mark all read</button>}</div>
        {notices.length === 0 ? <div className="dim" style={{ marginTop: 8 }}>Add a “Notify me” box to an automation and what it finds shows up here.</div> :
          <div className="ga-notes">{notices.slice(0, 15).map((n) => (
            <details key={n.id} className={`ga-note ${n.read ? "" : "new"}`}>
              <summary><b>{n.title}</b><span className="dim small"> · {n.automation ?? "deleted automation"} · {ago(n.created_at)}{n.emailed && <> · <Mail size={11} /> emailed</>}</span></summary>
              <ul>{n.items.map((it, i) => <li key={i}>{it.url ? <a href={it.url} target="_blank" rel="noopener noreferrer nofollow">{it.title || it.url}</a> : it.title}{it.result && <span className="dim"> — {it.result}</span>}</li>)}</ul>
            </details>))}</div>}
      </section>
    </div>
  );
}

/* --------------------------------------------------------------------------- editor */
function Editor({ id, cat, ws, canEdit, onBack }: { id: string; cat: Catalogue; ws: string; canEdit: boolean; onBack: () => void }) {
  const toast = useToast();
  const types = useMemo(() => new Map(cat.nodes.map((t) => [t.type, t])), [cat]);
  const [a, setA] = useState<Auto | null>(null);
  const [g, setG] = useState<Graph>({ nodes: [], edges: [] });
  const [name, setName] = useState("");
  const [dirty, setDirty] = useState(false);
  const [sel, setSel] = useState<string | null>(null);
  const [selEdge, setSelEdge] = useState<number | null>(null);
  const [runs, setRuns] = useState<RunT[]>([]);
  const [shown, setShown] = useState<RunT | null>(null);
  const [wire, setWire] = useState<{ from: string; out: string; x: number; y: number } | null>(null);
  const [q, setQ] = useState("");
  const [projects, setProjects] = useState<{ id: string; name: string }[]>([]);
  const area = useRef<HTMLDivElement>(null);
  const drag = useRef<{ id: string; dx: number; dy: number } | null>(null);
  const [zoom, setZoom] = useState(1);
  const fit = useCallback((nodes: GNode[]) => {
    const el = area.current;
    if (!el || !nodes.length) return;
    const maxX = Math.max(...nodes.map((n) => (n.ui?.x ?? 0) + W)) + 60, maxY = Math.max(...nodes.map((n) => (n.ui?.y ?? 0) + H)) + 60;
    setZoom(Math.max(0.45, Math.min(1, el.clientWidth / maxX, el.clientHeight / maxY)));
  }, []);

  const loadRuns = useCallback(async () => {
    const r = await api<RunT[]>(`/automations/${id}/runs`);
    setRuns(r);
    setShown((s) => (s ? r.find((x) => x.id === s.id) ?? s : r[0] ?? null));
    return r;
  }, [id]);
  useEffect(() => {
    api<Auto>(`/automations/${id}`).then((x) => { const gr = x.graph?.nodes ? x.graph : { nodes: [], edges: [] }; setA(x); setG(gr); setName(x.name); requestAnimationFrame(() => fit(gr.nodes)); }).catch((e) => toast(e.message));
    loadRuns().catch(() => {});
    api<any[]>(`/workspaces/${ws}/projects`).then((p) => setProjects(p.map((x) => ({ id: x.id, name: x.name })))).catch(() => {});
  }, [id, ws, toast, loadRuns, fit]);
  const busy = runs[0] && ["queued", "running"].includes(runs[0].status);
  useEffect(() => {   // follow a run while it works
    if (!busy) return;
    const t = setInterval(() => { loadRuns().catch(() => {}); }, 1500);
    return () => clearInterval(t);
  }, [busy, loadRuns]);

  const change = (ng: Graph) => { setG(ng); setDirty(true); };
  const pt = (e: { clientX: number; clientY: number }) => { const b = area.current!.getBoundingClientRect(); return { x: (e.clientX - b.left + area.current!.scrollLeft) / zoom, y: (e.clientY - b.top + area.current!.scrollTop) / zoom }; };
  const add = (type: string, at?: { x: number; y: number }) => {
    const t = types.get(type)!;
    if (t.cat === "start" && g.nodes.some((n) => types.get(n.type)?.cat === "start")) { toast("An automation has one start box — delete the current one first"); return; }
    const params: Record<string, any> = {};
    t.params.forEach((p) => { if (p.default !== undefined) params[p.key] = p.default; });
    const last = g.nodes[g.nodes.length - 1]?.ui;
    const n: GNode = { id: `${type.split(".")[1].slice(0, 3)}${uid()}`, type, params, ui: at ?? { x: last ? last.x + W + 40 : 40, y: last ? last.y : 60 } };
    const edges = [...g.edges];
    const from = sel && g.nodes.find((x) => x.id === sel);   // click-to-add wires from the selected box
    if (!at && from && t.cat !== "start") edges.push({ from: from.id, to: n.id });
    change({ nodes: [...g.nodes, n], edges });
    setSel(n.id);
  };
  const del = (nid: string) => { change({ nodes: g.nodes.filter((n) => n.id !== nid), edges: g.edges.filter((e) => e.from !== nid && e.to !== nid) }); setSel(null); };
  const connect = (from: string, out: string, to: string) => {
    if (from === to || g.edges.some((e) => e.from === from && e.to === to && (e.out ?? "out") === out)) return;
    if (types.get(g.nodes.find((n) => n.id === to)?.type ?? "")?.cat === "start") { toast("Nothing can connect into a start box"); return; }
    change({ ...g, edges: [...g.edges, { from, to, ...(out !== "out" ? { out } : {}) }] });
  };
  const setParam = (nid: string, k: string, v: any) => change({ ...g, nodes: g.nodes.map((n) => (n.id === nid ? { ...n, params: { ...n.params, [k]: v } } : n)) });

  async function save(silent = false) {
    try {
      const r = await api<Auto>(`/automations/${id}`, { method: "PUT", body: { name, graph: g } });
      setA(r); setDirty(false); if (!silent) toast("Saved"); return true;
    } catch (e) { toast((e as Error).message); return false; }
  }
  async function run() {
    if (dirty && !(await save(true))) return;
    try { const r = await api<RunT>(`/automations/${id}/run`, { method: "POST" }); setShown(r); setRuns((x) => [r, ...x.filter((y) => y.id !== r.id)]); }
    catch (e) { toast((e as Error).message); }
  }
  async function toggle() {
    if (dirty && !(await save(true))) return;
    try { setA(await api<Auto>(`/automations/${id}`, { method: "PUT", body: { enabled: !a?.enabled } })); } catch (e) { toast((e as Error).message); }
  }
  async function remove() {
    if (!window.confirm(`Delete “${name}”? Its run history goes too; ideas it added stay in your plan.`)) return;
    try { await api(`/automations/${id}`, { method: "DELETE" }); onBack(); } catch (e) { toast((e as Error).message); }
  }
  useEffect(() => {
    const k = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement)?.closest("input,textarea,select")) return;
      if ((e.key === "Delete" || e.key === "Backspace") && canEdit) {
        if (selEdge != null) { change({ ...g, edges: g.edges.filter((_, i) => i !== selEdge) }); setSelEdge(null); }
        else if (sel) del(sel);
      }
      if ((e.ctrlKey || e.metaKey) && e.key === "s") { e.preventDefault(); save(); }
    };
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  });

  if (!a) return <div className="spinner" />;
  const hasStart = g.nodes.find((n) => types.get(n.type)?.cat === "start");
  const trigger = hasStart?.type;
  const selNode = g.nodes.find((n) => n.id === sel);
  const selType = selNode ? types.get(selNode.type) : undefined;
  const nr = (nid: string) => shown?.nodes?.[nid];
  const palette = cat.nodes.filter((t) => !q || `${t.label} ${t.summary}`.toLowerCase().includes(q.toLowerCase()));

  return (
    <div className="ga ga-ed">
      <div className="ga-bar">
        <button className="btn sm ghost" onClick={async () => { if (dirty && window.confirm("Save your changes first?")) await save(true); onBack(); }}><ArrowLeft size={14} />All automations</button>
        <input className="input sm ga-name" value={name} onChange={(e) => { setName(e.target.value); setDirty(true); }} aria-label="Automation name" disabled={!canEdit} />
        <span className="dim small">{dirty ? "Unsaved changes" : "Saved"}</span>
        <div className="grow" />
        {trigger && trigger !== "start.manual" && <span className="dim small">{a.enabled ? (trigger === "start.schedule" ? `On · next ${when(a.next_run_at)}` : "On · watching uploads") : "Off"}</span>}
        {canEdit && trigger && trigger !== "start.manual" && <button className={`btn sm ${a.enabled ? "" : "primary"}`} onClick={toggle}><Power size={14} />{a.enabled ? "Turn off" : "Turn on"}</button>}
        {canEdit && <button className="btn sm" onClick={() => save()} disabled={!dirty}><Save size={14} />Save</button>}
        {canEdit && <button className="btn sm primary" onClick={run} disabled={!!busy}>{busy ? <Loader2 size={14} className="spin" /> : <Play size={14} />}{busy ? "Running…" : "Run now"}</button>}
      </div>

      <div className="ga-wrap">
        <aside className="ga-pal" aria-label="Boxes">
          <div className="row" style={{ gap: 6 }}><Search size={14} className="dim" /><input className="input sm" placeholder="Find a box" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Find a box" /></div>
          {CATS.map((c) => { const ts = palette.filter((t) => t.cat === c.id); return ts.length ? (
            <div key={c.id}><div className="ga-pal-h">{c.label}</div>
              {ts.map((t) => { const I = ICON[t.type] ?? Workflow; return (
                <button key={t.type} className={`ga-pal-i c-${t.cat}`} draggable={canEdit} disabled={!canEdit} title={t.summary}
                  onDragStart={(e) => e.dataTransfer.setData("text/ga-box", t.type)} onClick={() => add(t.type)}>
                  <I size={14} /><span>{t.label}</span></button>); })}
            </div>) : null; })}
          <div className="gr-note" style={{ marginTop: 8 }}>Drag a box onto the canvas, or click it to add it after the selected box.</div>
        </aside>

        <div className="ga-canvas" ref={area}
          onDragOver={(e) => { if (e.dataTransfer.types.includes("text/ga-box")) e.preventDefault(); }}
          onDrop={(e) => { const t = e.dataTransfer.getData("text/ga-box"); if (t) { e.preventDefault(); const p = pt(e); add(t, { x: Math.max(0, p.x - W / 2), y: Math.max(0, p.y - H / 2) }); } }}
          onPointerMove={(e) => {
            if (drag.current) { const p = pt(e); const d = drag.current; setG((x) => ({ ...x, nodes: x.nodes.map((n) => (n.id === d.id ? { ...n, ui: { x: Math.max(0, p.x - d.dx), y: Math.max(0, p.y - d.dy) } } : n)) })); setDirty(true); }
            if (wire) setWire({ ...wire, ...pt(e) });
          }}
          onPointerUp={() => { drag.current = null; setWire(null); }}
          onPointerDown={(e) => { const t = e.target as Element; if (t === area.current || t.classList.contains("ga-wires") || t.classList.contains("ga-layer") || t.classList.contains("ga-sizer")) { setSel(null); setSelEdge(null); } }}>
          <div className="ga-zoom">
            <button className="btn sm ghost" aria-label="Zoom out" onClick={() => setZoom((z) => Math.max(0.4, +(z - 0.1).toFixed(2)))}>−</button>
            <span className="small">{Math.round(zoom * 100)}%</span>
            <button className="btn sm ghost" aria-label="Zoom in" onClick={() => setZoom((z) => Math.min(1.4, +(z + 0.1).toFixed(2)))}>+</button>
            <button className="btn sm ghost" onClick={() => fit(g.nodes)}>Fit</button>
          </div>
          <div className="ga-sizer" style={{ width: 2600 * zoom, height: 1500 * zoom }}>
          <div className="ga-layer" style={{ transform: `scale(${zoom})` }}>
          <svg className="ga-wires" width="2600" height="1500">
            {g.edges.map((e, i) => {
              const a1 = g.nodes.find((n) => n.id === e.from), b1 = g.nodes.find((n) => n.id === e.to);
              if (!a1?.ui || !b1?.ui) return null;
              const x1 = a1.ui.x + W, y1 = a1.ui.y + outY(types.get(a1.type), e.out ?? "out"), x2 = b1.ui.x, y2 = b1.ui.y + H / 2;
              const d = `M${x1} ${y1} C${x1 + 70} ${y1} ${x2 - 70} ${y2} ${x2} ${y2}`;
              const cnt = nr(e.from)?.outs?.[e.out ?? "out"] ?? (nr(e.from)?.status === "done" && !nr(e.from)?.outs ? nr(e.from)?.out : undefined);
              return <g key={i} onPointerDown={(ev) => { ev.stopPropagation(); setSelEdge(i); setSel(null); }}>
                <path d={d} className="ga-hit" />
                <path d={d} className={`ga-wire ${selEdge === i ? "sel" : ""} ${cnt ? "live" : ""}`} />
                {cnt != null && Math.hypot(x2 - x1, y2 - y1) > 110 && <text x={(x1 + x2) / 2} y={(y1 + y2) / 2 - 7} textAnchor="middle" className="ga-wire-l">{cnt} item{cnt === 1 ? "" : "s"}</text>}
              </g>;
            })}
            {wire && (() => { const n = g.nodes.find((x) => x.id === wire.from); return n?.ui ? <path d={`M${n.ui.x + W} ${n.ui.y + outY(types.get(n.type), wire.out)} L${wire.x} ${wire.y}`} className="ga-wire draft" /> : null; })()}
          </svg>
          {g.nodes.map((n) => {
            const t = types.get(n.type); const I = ICON[n.type] ?? Workflow; const r = nr(n.id);
            return (
              <div key={n.id} className={`ga-node c-${t?.cat} ${sel === n.id ? "sel" : ""} ${r?.status ?? ""}`} style={{ left: n.ui?.x ?? 0, top: n.ui?.y ?? 0, width: W, height: H }}
                onPointerDown={(e) => { if ((e.target as HTMLElement).closest(".ga-port")) return; setSel(n.id); setSelEdge(null); if (!canEdit) return; const p = pt(e); drag.current = { id: n.id, dx: p.x - (n.ui?.x ?? 0), dy: p.y - (n.ui?.y ?? 0) }; }}
                onPointerUp={() => { if (wire && wire.from !== n.id) connect(wire.from, wire.out, n.id); }}>
                {t?.cat !== "start" && <span className="ga-port in" aria-hidden="true" />}
                <div className="ga-node-h"><span className="ga-node-ic"><I size={15} /></span><b className="ellipsis">{t?.label ?? n.type}</b><StatusDot s={r?.status} /></div>
                <div className="ga-node-n dim ellipsis">{r ? (r.status === "failed" ? r.error : r.status === "skipped" ? "skipped — nothing came in" : `${r.in ? `${r.in} in → ` : ""}${r.out} out`) : nodeHint(n, t)}</div>
                {(t?.outs ?? ["out"]).map((o) => (
                  <span key={o} className={`ga-port out ${o}`} style={{ top: outY(t, o) - 7 }} title={canEdit ? "Drag to connect" : undefined}
                    onPointerDown={(e) => { e.stopPropagation(); if (!canEdit) return; (e.target as Element).releasePointerCapture?.(e.pointerId); setWire({ from: n.id, out: o, ...pt(e) }); }}>
                    {o !== "out" && <i>{o}</i>}</span>))}
              </div>);
          })}
          </div></div>
          {!g.nodes.length && <div className="ga-empty"><Plus size={22} /><b>Drag boxes here</b><span className="dim">Start with a start box, then a source, then what to do.</span></div>}
        </div>

        <aside className="ga-insp" aria-label="Box settings">
          {selNode && selType ? <>
            <div className="row"><b className="grow">{selType.label}</b>{canEdit && <button className="btn sm ghost" aria-label="Delete box" onClick={() => del(selNode.id)}><Trash2 size={13} /></button>}</div>
            <div className="dim small">{selType.summary}</div>
            <div className="ga-params">{selType.params.filter((p) => !p.show_if || Object.entries(p.show_if).every(([k, v]) => (selNode.params[k] ?? selType.params.find((x) => x.key === k)?.default) === v))
              .map((p) => <Field key={p.key} p={p} v={selNode.params[p.key]} set={(v) => setParam(selNode.id, p.key, v)} disabled={!canEdit} projects={projects} email={cat.email} />)}</div>
            {selNode.type === "ai.idea" && !cat.ai_writing && <div className="gr-note">No AI key yet: ideas are made from title templates. With a key (e.g. Gemini or Groq), real ideas are written for your channel.</div>}
            {selNode.type === "act.make_video" && <div className="gr-note">Videos wait in Review — nothing is published. Without an AI key the script has blanks you fill in first.</div>}
            {nr(selNode.id) && <NodeResult r={nr(selNode.id)!} />}
          </> : <>
            <b>Runs</b>
            {runs.length === 0 ? <div className="dim small">No runs yet. Press <b>Run now</b> to test it — every box shows what it found.</div> :
              <div className="ga-runs">{runs.map((r) => (
                <button key={r.id} className={`ga-run ${shown?.id === r.id ? "on" : ""}`} onClick={() => setShown(r)}>
                  <StatusDot s={r.status} /><span className="grow">{r.trigger === "schedule" ? "Scheduled" : r.trigger === "upload" ? "New upload" : "Manual"} · {ago(r.created_at)}</span>
                  <span className="dim small">{r.status === "failed" ? "failed" : summaryText(r.summary)}</span></button>))}</div>}
            {shown?.error && <div className="ga-err" role="alert">{shown.error}</div>}
            {shown?.summary?.notes?.map((x: string, i: number) => <div key={i} className="gr-note">{x}</div>)}
            <div className="gr-note" style={{ marginTop: 10 }}>Click a box to set it up. Drag from a box's right dot to another box to connect them. Select a wire or box and press Delete to remove it.</div>
          </>}
        </aside>
      </div>
      {canEdit && <div className="row" style={{ justifyContent: "flex-end" }}><button className="btn sm ghost danger" onClick={remove}><Trash2 size={13} />Delete automation</button></div>}
    </div>
  );
}

function summaryText(s: any) {
  if (!s) return "";
  const p = [s.ideas && `${s.ideas} idea${s.ideas > 1 ? "s" : ""}`, s.videos && `${s.videos} video${s.videos > 1 ? "s" : ""}`, s.workflows && `${s.workflows} workflow${s.workflows > 1 ? "s" : ""}`, s.notices && "message"].filter(Boolean);
  return p.length ? p.join(", ") : "nothing new";
}

function nodeHint(n: GNode, t?: BoxType) {
  const p = n.params || {};
  switch (n.type) {
    case "start.schedule": return p.mode === "hours" ? `Every ${p.every_hours ?? 6} h` : `Daily at ${p.at ?? "09:00"}`;
    case "src.youtube_channel": return p.channel || "Set the channel";
    case "src.youtube_search": return p.query ? `“${p.query}”` : "Set a topic";
    case "src.google_trends": return `Trending in ${p.geo ?? "IN"}`;
    case "src.reddit": return p.subreddit ? `r/${String(p.subreddit).replace(/^r\//, "")}` : "Set a subreddit";
    case "src.rss": case "src.web": return p.url ? String(p.url).replace(/^https?:\/\//, "") : "Set the link";
    case "logic.filter": return [p.include && `has ${p.include}`, p.newer_hours > 0 && `< ${p.newer_hours} h old`, p.min_views > 0 && `≥ ${p.min_views} views`].filter(Boolean).join(", ") || "Set the rule";
    case "logic.if": return p.contains ? `has ${p.contains}` : "Set the rule";
    case "logic.limit": return `First ${p.n ?? 5}`;
    default: return t?.summary ?? "";
  }
}

function NodeResult({ r }: { r: NodeRun }) {
  return (
    <div className="ga-res">
      <div className="row"><b className="grow">Last run</b><StatusDot s={r.status} /><span className="dim small">{r.in} in → {r.out} out{r.ms != null && ` · ${(r.ms / 1000).toFixed(1)} s`}</span></div>
      {r.outs && <div className="dim small">{Object.entries(r.outs).map(([k, v]) => `${k}: ${v}`).join(" · ")}</div>}
      {r.error && <div className="ga-err" role="alert">{r.error}</div>}
      {r.note && <div className="dim small">{r.note}</div>}
      {(r.sample ?? []).map((s, i) => (
        <div key={i} className="ga-sample">
          {s.branch && <span className="badge">{s.branch}</span>}
          <div className="ga-sample-t">{s.url ? <a href={s.url} target="_blank" rel="noopener noreferrer nofollow">{s.plan_title || s.idea_title || s.title || s.url}</a> : (s.plan_title || s.idea_title || s.title)}</div>
          {s.idea_title && s.title && s.idea_title !== s.title && <div className="dim small">from: {s.title}</div>}
          {(s.angle || s.summary || s.text) && <div className="dim small ga-clamp">{s.summary || s.angle || s.text}</div>}
          {s.result && <div className="small">{s.result}</div>}
          <div className="dim small">{[s.source, s.views != null && `${Number(s.views).toLocaleString()} views`, s.published_at && ago(s.published_at)].filter(Boolean).join(" · ")}</div>
        </div>))}
      {r.out > (r.sample?.length ?? 0) && <div className="dim small">…and {r.out - (r.sample?.length ?? 0)} more</div>}
    </div>
  );
}

function Field({ p, v, set, disabled, projects, email }: { p: Param; v: any; set: (v: any) => void; disabled: boolean; projects: { id: string; name: string }[]; email: boolean }) {
  const id = `ga-${p.key}`;
  if (p.type === "bool") {
    const off = p.key === "email" && !email;
    return <label className="ga-check"><input type="checkbox" checked={!!v && !off} disabled={disabled || off} onChange={(e) => set(e.target.checked)} />{p.label}{off && <span className="dim small"> (email isn't set up on this server)</span>}</label>;
  }
  return (
    <div className="ga-field">
      <label className="label" htmlFor={id}>{p.label}{p.required && " *"}</label>
      {p.type === "select" ? <select id={id} className="input sm" value={v ?? p.default ?? ""} disabled={disabled} onChange={(e) => set(e.target.value)}>
        {(p.options ?? []).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
        : p.type === "project" ? <select id={id} className="input sm" value={v ?? ""} disabled={disabled} onChange={(e) => set(e.target.value || null)}>
          <option value="">Any project</option>{projects.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}</select>
        : p.type === "number" ? <input id={id} className="input sm" type="number" min={p.min} max={p.max} value={v ?? ""} disabled={disabled} onChange={(e) => set(e.target.value === "" ? null : Number(e.target.value))} />
        : p.type === "time" ? <input id={id} className="input sm" type="time" value={v ?? "09:00"} disabled={disabled} onChange={(e) => set(e.target.value)} />
        : <input id={id} className="input sm" value={v ?? ""} placeholder={p.placeholder} disabled={disabled} onChange={(e) => set(e.target.value)} />}
    </div>
  );
}
