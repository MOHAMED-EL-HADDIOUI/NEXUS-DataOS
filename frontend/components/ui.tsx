"use client";
import { useEffect, useId, useMemo, useRef, useState, type ReactNode } from "react";
import { Icon, type IconName } from "./icons";

export function Card({children, style, lift, ...rest}: {children: ReactNode; style?: React.CSSProperties; lift?: boolean} & React.HTMLAttributes<HTMLDivElement>) {
  return <div className={`nx-card${lift ? " lift" : ""}`} style={style} {...rest}>{children}</div>;
}
export function PageHeader({title, sub, actions, eyebrow}: {title: string; sub?: string; actions?: ReactNode; eyebrow?: string}) {
  return <div className="nx-pagehead">
    {eyebrow && <p className="nx-kicker" aria-hidden="true">{eyebrow}</p>}
    <div className="nx-row" style={{justifyContent: "space-between"}}>
      <h1>{title}</h1>{actions}
    </div>
    {sub && <p>{sub}</p>}
  </div>;
}
export function SectionHeader({title, sub, actions}: {title: string; sub?: string; actions?: ReactNode}) {
  return <div className="nx-sechead"><div><h2>{title}</h2>{sub && <p className="nx-muted" style={{margin: "2px 0 0"}}>{sub}</p>}</div>{actions}</div>;
}
const BADGE: Record<string, string> = {
  succeeded: "ok", approved: "ok", deployed: "ok", high: "ok", ALLOW: "ok", passed: "ok",
  fresh: "ok", "cache hit": "ok", certified: "ok",
  awaiting_clarification: "warn", awaiting_approval: "warn", pending: "warn", MEDIUM: "warn",
  failed_safely: "bad", denied: "bad", rejected: "bad", CRITICAL: "bad", HIGH: "bad", DENY: "bad",
  failed: "bad", error: "bad",
  running: "info", draft: "info", LOW: "info", READ: "info",
};
export function Badge({value, pulse}: {value: string; pulse?: boolean}) {
  return <span className={`nx-badge ${BADGE[value] || "info"}${pulse ? " nx-pulse" : ""}`}>{value}</span>;
}
export function StatusIndicator({state, label}: {state: "ok" | "warn" | "bad" | "info"; label: string}) {
  return <span className={`nx-badge ${state} nx-pulse`}>{label}</span>;
}
/* ---------- Meter: labeled progress bar (never color-only: always has text) ---------- */
export function Meter({label, value, max, display, good}: {
  label: string; value: number; max?: number; display?: string; good?: boolean }) {
  const m = max ?? 100;
  const pct = m > 0 ? Math.max(0, Math.min(100, Math.round(value / m * 100))) : 0;
  const text = display ?? `${pct}%`;
  return (
    <div>
      <div className="nx-row" style={{justifyContent: "space-between"}}>
        <span>{label}</span>
        <span className="nx-muted" style={{fontVariantNumeric: "tabular-nums"}}>{text}</span>
      </div>
      <div className={`nx-meter${good ? " good" : ""}`} role="img" aria-label={`${label}: ${text}`}>
        <div style={{width: `${pct}%`}} />
      </div>
    </div>
  );
}
export function EmptyState({title, hint, action, icon}: {title: string; hint?: string; action?: ReactNode; icon?: IconName}) {
  return <div className="nx-card nx-empty" role="status">
    {icon && <div><Icon name={icon} size={28} /></div>}
    <strong>{title}</strong>{hint && <p>{hint}</p>}{action}</div>;
}
export function LoadingState({label, lines}: {label?: string; lines?: number}) {
  const n = lines ?? 3;
  return <div role="status" aria-busy="true" aria-label={label || "Loading"} className="nx-grid">
    {Array.from({length: n}).map((_, i) => <div key={i} className="nx-skeleton" style={{height: 44}} />)}
  </div>;
}
export function Loading({label}: {label?: string}) { return <LoadingState label={label} lines={3} />; }
export function ErrorState({title, hint, retry}: {title: string; hint?: string; retry?: () => void}) {
  return <div className="nx-card nx-empty" role="alert">
    <div><Icon name="alert" size={28} /></div><strong>{title}</strong>{hint && <p>{hint}</p>}
    {retry && <button className="nx-btn secondary sm" onClick={retry}>Retry</button>}</div>;
}
export function Alert({kind, children}: {kind: "warn" | "bad" | "info" | "ok"; children: ReactNode}) {
  const icon = kind === "bad" ? "alert" : kind === "warn" ? "alert" : kind === "ok" ? "check" : "info";
  return <div className={`nx-alert ${kind}`} role={kind === "bad" ? "alert" : "status"}>
    <Icon name={icon as IconName} size={16} /><span>{children}</span></div>;
}
export function Button({children, kind, size, ...rest}: {
  children: ReactNode; kind?: "primary" | "secondary" | "danger" | "ghost"; size?: "sm" | undefined;
} & React.ButtonHTMLAttributes<HTMLButtonElement>) {
  return <button className={`nx-btn${kind && kind !== "primary" ? ` ${kind}` : ""}${size === "sm" ? " sm" : ""}`} {...rest}>{children}</button>;
}
export function IconButton({label, icon, size}: {label: string; icon: IconName; size?: number} & React.ButtonHTMLAttributes<HTMLButtonElement>) {
  const {size: _s, ...rest} = {size} as {size?: number};
  void _s;
  return <button className="nx-iconbtn" aria-label={label} {...rest}><Icon name={icon} size={size ?? 18} /></button>;
}
export function Field({label, hint, error, children, htmlFor}: {
  label: string; hint?: string; error?: string; children: ReactNode; htmlFor?: string }) {
  const id = useId();
  return <div>
    <label className="nx-label" htmlFor={htmlFor || id}>{label}</label>
    {children}
    {error
      ? <p className="nx-field-err" role="alert"><Icon name="alert" size={14} />{error}</p>
      : hint && <p className="nx-field-hint">{hint}</p>}
  </div>;
}
export function CopyButton({text, label}: {text: string; label?: string}) {
  const [ok, setOk] = useState(false);
  return <button className="nx-iconbtn" aria-label={label || "Copy to clipboard"}
    onClick={async () => { try { await navigator.clipboard.writeText(text); setOk(true); setTimeout(() => setOk(false), 1500); } catch { /* clipboard unavailable */ } }}>
    <Icon name={ok ? "check" : "copy"} size={16} /></button>;
}
/* ---------- DataTable: sortable, paginated, responsive ---------- */
export function DataTable({columns, rows, caption, pageSize, numericCols}: {
  columns: string[]; rows: ReactNode[][]; caption?: string; pageSize?: number; numericCols?: number[] }) {
  const [sort, setSort] = useState<{col: number; dir: 1 | -1} | null>(null);
  const [page, setPage] = useState(0);
  const isNum = (v: unknown) => typeof v === "number";
  const cellText = (v: ReactNode): string => (typeof v === "string" || typeof v === "number" ? String(v) : "");
  const sorted = useMemo(() => {
    if (!sort) return rows;
    const arr = [...rows];
    arr.sort((a, b) => {
      const va = cellText(a[sort.col]), vb = cellText(b[sort.col]);
      if (va === vb) return 0;
      if (va === "") return 1;
      if (vb === "") return -1;
      const na = Number(va), nb = Number(vb);
      const cmp = va !== "" && vb !== "" && !Number.isNaN(na) && !Number.isNaN(nb)
        ? (na < nb ? -1 : 1)
        : (va < vb ? -1 : 1);
      return cmp * sort.dir;
    });
    return arr;
  }, [rows, sort]);
  const size = pageSize ?? 0;
  const pages = size > 0 ? Math.max(1, Math.ceil(sorted.length / size)) : 1;
  const safePage = Math.min(page, pages - 1);
  const view = size > 0 ? sorted.slice(safePage * size, safePage * size + size) : sorted;
  useEffect(() => { setPage(0); }, [rows]);
  return (
    <div>
      <div className="nx-tablewrap">
        <table className="nx-table">
          {caption && <caption style={{textAlign: "left", padding: 8}} className="nx-muted">{caption}</caption>}
          <thead><tr>{columns.map((c, i) => (
            <th key={c} scope="col" aria-sort={sort?.col === i ? (sort.dir === 1 ? "ascending" : "descending") : "none"}>
              <button onClick={() => setSort(s => s?.col === i ? {col: i, dir: s.dir === 1 ? -1 : 1} : {col: i, dir: 1})}
                aria-label={`Sort by ${c}`}>
                {c}<Icon name={sort?.col === i ? (sort.dir === 1 ? "chevU" : "chevD") : "chevD"} size={12} />
              </button>
            </th>))}</tr></thead>
          <tbody>
            {view.map((r, i) => <tr key={i}>{r.map((v, k) => (
              <td key={k} className={numericCols?.includes(k) || isNum(v) ? "num" : undefined}>
                {v === null || v === undefined ? "—" : typeof v === "string" || typeof v === "number" ? String(v) : v}</td>))}</tr>)}
          </tbody>
        </table>
      </div>
      {size > 0 && pages > 1 && (
        <Pagination page={safePage} pages={pages} total={sorted.length} onPage={setPage} />)}
    </div>
  );
}
export function Pagination({page, pages, total, onPage}: {page: number; pages: number; total: number; onPage: (p: number) => void}) {
  return <nav className="nx-pager" aria-label="Table pages">
    <span>Page {page + 1} of {pages} · {total} rows</span>
    <button className="nx-btn secondary sm" disabled={page === 0} onClick={() => onPage(page - 1)} aria-label="Previous page">‹ Prev</button>
    <button className="nx-btn secondary sm" disabled={page >= pages - 1} onClick={() => onPage(page + 1)} aria-label="Next page">Next ›</button>
  </nav>;
}
export function Stat({label, value, delta}: {label: string; value: unknown; delta?: string}) {
  const animatable = typeof value === "number" && Number.isInteger(value);
  return <div className="nx-card nx-kpi"><small>{label}</small>
    <strong>{animatable ? <AnimatedCounter value={value as number} /> : String(value)}</strong>
    {delta && <span className="nx-muted">{delta}</span>}</div>;
}
export function Code({children, copy}: {children: ReactNode; copy?: string}) {
  return <div style={{position: "relative"}}>
    <pre className="nx-code">{children}</pre>
    {copy && <span style={{position: "absolute", top: 6, right: 6}}><CopyButton text={copy} label="Copy code" /></span>}
  </div>;
}
/* ---------- Tabs (roving tabindex, arrow-key navigation) ---------- */
export function Tabs({tabs, initial, label}: {tabs: {id: string; label: string; content: ReactNode}[]; initial?: string; label?: string}) {
  const [active, setActive] = useState(initial || tabs[0]?.id);
  const ids = tabs.map(t => t.id);
  const onKey = (e: React.KeyboardEvent, id: string) => {
    const i = ids.indexOf(id);
    let next: number | null = null;
    if (e.key === "ArrowRight") next = (i + 1) % ids.length;
    else if (e.key === "ArrowLeft") next = (i - 1 + ids.length) % ids.length;
    else if (e.key === "Home") next = 0;
    else if (e.key === "End") next = ids.length - 1;
    if (next !== null) {
      e.preventDefault();
      setActive(ids[next]);
      document.getElementById(`nx-tab-${ids[next]}`)?.focus();
    }
  };
  return <div>
    <div className="nx-tabs" role="tablist" aria-label={label || "Sections"}>
      {tabs.map(t => <button key={t.id} id={`nx-tab-${t.id}`} role="tab" tabIndex={active === t.id ? 0 : -1}
        aria-selected={active === t.id} aria-controls={`nx-panel-${t.id}`}
        onClick={() => setActive(t.id)} onKeyDown={e => onKey(e, t.id)}>{t.label}</button>)}
    </div>
    <div role="tabpanel" id={`nx-panel-${active}`} aria-labelledby={`nx-tab-${active}`} className="nx-mt">
      {tabs.find(t => t.id === active)?.content}</div>
  </div>;
}
/* ---------- Dialog (focus-first, Esc, scrim click, Tab trap) ---------- */
export function Dialog({title, onClose, children, wide}: {
  title: string; onClose: () => void; children: ReactNode; wide?: boolean }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const root = ref.current;
    root?.querySelector<HTMLElement>("button, [href], input, select, textarea, [tabindex]")?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") { onClose(); return; }
      if (e.key !== "Tab" || !root) return;
      const f = Array.from(root.querySelectorAll<HTMLElement>(
        "button:not([disabled]), [href], input, select, textarea, [tabindex]:not([tabindex='-1'])"))
        .filter(el => el.offsetParent !== null);
      if (f.length === 0) return;
      const first = f[0], last = f[f.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);
  return <div className="nx-scrim" onClick={e => { if (e.target === e.currentTarget) onClose(); }}>
    <div ref={ref} className="nx-dialog" role="dialog" aria-modal="true" aria-label={title}
      style={wide ? {maxWidth: 760} : undefined}>
      <div className="nx-row" style={{justifyContent: "space-between"}}>
        <h2 style={{margin: 0, fontSize: 18}}>{title}</h2>
        <button className="nx-iconbtn" aria-label="Close dialog" onClick={onClose}><Icon name="x" size={18} /></button>
      </div>
      <div className="nx-mt">{children}</div>
    </div>
  </div>;
}
/* ---------- Tooltip ---------- */
export function Tooltip({tip, children}: {tip: string; children: ReactNode}) {
  return <span className="nx-tip" tabIndex={0}>{children}<span role="tooltip">{tip}</span></span>;
}
/* ---------- Toasts ---------- */
type Toast = {id: number; kind: "ok" | "bad" | "info"; text: string};
let toastSeq = 1;
export function ToastHost({toasts}: {toasts: Toast[]}) {
  return <div className="nx-toasts" aria-live="polite">
    {toasts.map(t => <div key={t.id} className={`nx-toast ${t.kind === "info" ? "" : t.kind}`} role="status">{t.text}</div>)}
  </div>;
}
export function useToasts(): [(kind: "ok" | "bad" | "info", text: string) => void, Toast[]] {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const push = (kind: "ok" | "bad" | "info", text: string) => {
    const id = toastSeq++;
    setToasts(ts => [...ts, {id, kind, text}]);
    setTimeout(() => setToasts(ts => ts.filter(t => t.id !== id)), 4200);
  };
  return [push, toasts];
}
/* ---------- Timeline (agent execution) ---------- */
export interface TLStep { node: string; latency_ms?: number; detail?: string; state?: "done" | "active" | "failed" | "pending";
  tokens?: string; extra?: string }
export function Timeline({steps}: {steps: TLStep[]}) {
  const [open, setOpen] = useState<Record<number, boolean>>({});
  return <ol className="nx-tl">
    {steps.map((s, i) => (
      <li key={i} className={`nx-tl-item ${s.state || "done"}`}>
        <span className="nx-tl-dot" aria-hidden="true">
          <Icon name={s.state === "failed" ? "xcircle" : s.state === "active" ? "dot" : "check"} size={14} />
        </span>
        <div className="nx-tl-body">
          <div className="nx-tl-head">
            <strong>{s.node}</strong>
            {typeof s.latency_ms === "number" && <span className="nx-tl-meta">{s.latency_ms} ms</span>}
            {s.tokens && <span className="nx-tl-meta">{s.tokens}</span>}
            {s.detail && (
              <button className="nx-btn ghost sm" style={{minHeight: 28}} aria-expanded={!!open[i]}
                onClick={() => setOpen(o => ({...o, [i]: !o[i]}))}>
                {open[i] ? "Hide" : "Details"}</button>)}
          </div>
          {s.extra && <div className="nx-muted">{s.extra}</div>}
          {s.detail && open[i] && <div className="nx-tl-detail"><pre className="nx-code">{s.detail}</pre></div>}
        </div>
      </li>))}
  </ol>;
}
/* ---------- Sparkline + AnimatedCounter ---------- */
export function Sparkline({values, width, height}: {values: number[]; width?: number; height?: number}) {
  const w = width ?? 120, h = height ?? 32;
  const id = useId().replace(/:/g, "");
  if (values.length < 2) return <span className="nx-muted">—</span>;
  const max = Math.max(...values), min = Math.min(...values), span = max - min || 1;
  const pts = values.map((v, i) => `${(i / (values.length - 1)) * w},${h - 4 - ((v - min) / span) * (h - 8)}`).join(" ");
  return <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} role="img" aria-label={`Trend: ${values.join(", ")}`}>
    <defs><linearGradient id={`sg-${id}`} x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stopColor="var(--color-secondary)" stopOpacity="0.35" />
      <stop offset="1" stopColor="var(--color-secondary)" stopOpacity="0" /></linearGradient></defs>
    <polygon points={`0,${h} ${pts} ${w},${h}`} fill={`url(#sg-${id})`} />
    <polyline points={pts} fill="none" stroke="var(--color-secondary)" strokeWidth="2" strokeLinecap="round" />
  </svg>;
}
export function AnimatedCounter({value}: {value: number | string}) {
  const [shown, setShown] = useState(0);
  const target = typeof value === "number" ? value : Number(String(value).replace(/[^0-9.-]/g, "")) || 0;
  const isNum = typeof value === "number" || !Number.isNaN(Number(value));
  useEffect(() => {
    if (!isNum) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) { setShown(target); return; }
    let raf = 0; const t0 = performance.now(), dur = 600;
    const tick = (t: number) => {
      const p = Math.min(1, (t - t0) / dur), e = 1 - Math.pow(1 - p, 3);
      setShown(Math.round(target * e));
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [target, isNum]);
  if (!isNum) return <>{String(value)}</>;
  return <>{shown.toLocaleString()}</>;
}
/* ---------- Reveal (scroll/enter animation, reduced-motion safe) ---------- */
export function Reveal({children, anim, delay, className}: {
  children: ReactNode; anim?: "up" | "fade"; delay?: number; className?: string }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) { el.classList.add("in"); return; }
    const io = new IntersectionObserver(es => es.forEach(e => {
      if (e.isIntersecting) { el.classList.add("in"); io.disconnect(); }
    }), {threshold: 0.12});
    io.observe(el);
    return () => io.disconnect();
  }, []);
  return <div ref={ref} className={`nx-reveal${className ? ` ${className}` : ""}`}
    data-anim={anim || "up"} style={delay ? {transitionDelay: `${delay}ms`} : undefined}>{children}</div>;
}
