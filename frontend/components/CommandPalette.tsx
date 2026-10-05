"use client";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { Icon } from "./icons";
import { SECTIONS } from "./Sidebar";

interface Action { id: string; label: string; hint: string; run: () => void; icon: Parameters<typeof Icon>[0]["name"] }

export function useCommandPalette() {
  const [open, setOpen] = useState(false);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setOpen(o => !o); }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, []);
  return [open, setOpen] as const;
}

export default function CommandPalette({open, onClose}: {open: boolean; onClose: () => void}) {
  const router = useRouter();
  const [q, setQ] = useState("");
  const [idx, setIdx] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);
  const close = useCallback(() => { onClose(); setQ(""); setIdx(0); }, [onClose]);
  const actions: Action[] = useMemo(() => {
    const nav: Action[] = SECTIONS.flatMap(s => s.items.map(it => ({
      id: `go:${it.href}`, label: `Go to ${it.label}`, hint: it.href, icon: it.icon,
      run: () => router.push(it.href),
    })));
    return [
      ...nav,
      {id: "theme", label: "Toggle dark / light mode", hint: "appearance", icon: "moon", run: () => {
        const t = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
        document.documentElement.dataset.theme = t;
        try { localStorage.setItem("nexus_theme", t); } catch { /* private mode */ }
      }},
      {id: "ask-focus", label: "Ask a question…", hint: "/ask", icon: "search", run: () => router.push("/ask")},
      {id: "pipeline", label: "Generate a pipeline…", hint: "/pipelines", icon: "workflow", run: () => router.push("/pipelines")},
    ];
  }, [router]);
  const shown = useMemo(() => {
    const n = q.trim().toLowerCase();
    const list = n ? actions.filter(a => `${a.label} ${a.hint}`.toLowerCase().includes(n)) : actions;
    return list.slice(0, 9);
  }, [actions, q]);
  useEffect(() => {
    if (open) {
      setQ(""); setIdx(0);
      const t = setTimeout(() => inputRef.current?.focus(), 30);
      return () => clearTimeout(t);
    }
  }, [open ]);
  useEffect(() => { setIdx(0); }, [q]);
  if (!open) return null;
  return (
    <div className="nx-palette-scrim" onClick={e => { if (e.target === e.currentTarget) close(); }}>
      <div className="nx-palette" role="dialog" aria-modal="true" aria-label="Command palette">
        <input ref={inputRef} placeholder="Type a command or search pages…" aria-label="Command input"
          aria-expanded="true" aria-controls="nx-palette-list" aria-activedescendant={`nx-pal-${idx}`}
          value={q} onChange={e => setQ(e.target.value)}
          onKeyDown={e => {
            if (e.key === "Escape") close();
            if (e.key === "ArrowDown") { e.preventDefault(); setIdx(i => Math.min(i + 1, shown.length - 1)); }
            if (e.key === "ArrowUp") { e.preventDefault(); setIdx(i => Math.max(i - 1, 0)); }
            if (e.key === "Enter" && shown[idx]) { shown[idx].run(); close(); }
          }} />
        <ul id="nx-palette-list" role="listbox" aria-label="Commands">
          {shown.length === 0 && <li className="nx-muted" style={{padding: "10px 12px"}}>No matches.</li>}
          {shown.map((a, i) => (
            <li key={a.id} role="option" id={`nx-pal-${i}`} aria-selected={i === idx}>
              <button aria-selected={i === idx} onClick={() => { a.run(); close(); }}
                onMouseEnter={() => setIdx(i)}>
                <Icon name={a.icon} size={16} />{a.label}<kbd>{a.hint}</kbd>
              </button>
            </li>))}
        </ul>
      </div>
    </div>
  );
}
