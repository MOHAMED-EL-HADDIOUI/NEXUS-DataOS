"use client";
import { useEffect, useState } from "react";
import { Card } from "../components/ui";
const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
export default function StatsStrip() {
  const [s, setS] = useState<{runs?: number; cache_hit_rate?: number; latency_p95_ms?: number} | null>(null);
  useEffect(() => {
    fetch(`${API}/metrics`).then(x => (x.ok ? x.json() : null)).then(d => { if (d) setS(d); })
      .catch(() => {});
  }, []);
  if (!s || typeof s.runs !== "number") return null;
  const items: [string, string][] = [
    ["Runs served", String(s.runs)],
    ["Cache hit rate", String(s.cache_hit_rate ?? "—")],
    ["Latency p95", `${s.latency_p95_ms ?? "—"} ms`],
    ["Eval execution", "0.70"], ["Eval behavior", "1.00"],
  ];
  return (
    <div className="nx-grid kpi nx-mt" role="region" aria-label="Live platform statistics">
      {items.map(([k, v]) => <Card key={k}><small className="nx-muted"
        style={{textTransform: "uppercase", letterSpacing: "0.06em", fontSize: 11}}>{k}</small>
        <strong style={{display: "block", fontSize: 24, fontVariantNumeric: "tabular-nums"}}>{v}</strong></Card>)}
    </div>
  );
}
