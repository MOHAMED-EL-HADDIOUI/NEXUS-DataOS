"use client";
import { useEffect, useState } from "react";
import { Badge, Card, DataTable, EmptyState, LoadingState,
  Meter, PageHeader, SectionHeader, Sparkline, Stat } from "../../components/ui";
import { Icon } from "../../components/icons";
import { api } from "../../lib/api";
const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
interface Metrics { runs: number; runs_by_status: Record<string, number>; cache_hit_rate: number;
  latency_p50_ms: number; latency_p95_ms: number; latency_p99_ms: number;
  tokens_total: number; cost_total_usd: number; audit_events: number; pending_approvals: number }
export default function P() {
  const [m, setM] = useState<Metrics | null>(null);
  const [acc, setAcc] = useState<number[]>([]);
  const [err, setErr] = useState("");
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    let live = true;
    Promise.all([
      fetch(`${API}/metrics`).then(x => { if (!x.ok) throw new Error(`HTTP ${x.status}`); return x.json(); }),
      api.compare().catch(() => ({runs: []})),
    ]).then(([d, c]) => { if (!live) return;
      setM(d);
      setAcc((c.runs || []).filter((r: any) => typeof r.execution_accuracy === "number")
        .map((r: any) => r.execution_accuracy));
    }).catch(e => { if (live) setErr(String(e)); });
    return () => { live = false; };
  }, [retry]);
  if (err) return (<>
    <PageHeader title="Dashboard" sub="System health, agent runs, cost and governance load." />
    <Card><EmptyState title="Metrics unavailable" icon="gauge"
      hint="Is the API running at localhost:8000?"
      action={<span className="nx-row">
        <a className="nx-btn" href="/ask">Ask anyway</a>
        <button className="nx-btn secondary" onClick={() => { setErr(""); setRetry(r => r + 1); }}>Retry</button>
      </span>} /></Card>
  </>);
  if (!m) return (<><PageHeader title="Dashboard" sub="System health, agent runs, cost and governance load." />
    <LoadingState label="Loading metrics" lines={4} /></>);
  const kpis: [string, string | number, string?][] = [
    ["Runs", m.runs], ["Cache hit rate", String(m.cache_hit_rate)],
    ["Latency p50", `${m.latency_p50_ms} ms`], ["Latency p95", `${m.latency_p95_ms} ms`],
    ["Latency p99", `${m.latency_p99_ms} ms`], ["Tokens total", m.tokens_total],
    ["Cost total", `$${m.cost_total_usd}`], ["Audit events", m.audit_events],
    ["Pending approvals", m.pending_approvals],
  ];
  const total = Object.values(m.runs_by_status || {}).reduce((a, b) => a + (b as number), 0) || 1;
  return (<>
    <PageHeader title="Dashboard" eyebrow="Observe" sub="System health, agent runs, cost and governance load."
      actions={<a className="nx-btn secondary sm" href="/eval"><Icon name="flask" size={15} /> Evaluation</a>} />
    <div className="nx-grid kpi">
      {kpis.map(([k, v]) => (
        <Stat key={k} label={k} value={v} />
      ))}
    </div>
    <div className="nx-grid nx-mt" style={{gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))"}}>
      <Card>
        <SectionHeader title="Execution accuracy trend" sub="Recorded eval runs, oldest → newest" />
        {acc.length >= 2 ? <Sparkline values={acc} width={320} height={64} /> :
          <EmptyState title="Not enough history" hint="Run evaluations to build a trend." icon="line" />}
      </Card>
      <Card>
        <SectionHeader title="Runs by status" sub="Share of total runs" />
        <div className="nx-grid" style={{gap: 12}}>
          {Object.entries(m.runs_by_status || {}).map(([s, n]) => (
            <Meter key={s} label={s} value={n as number} max={total}
              display={`${n} (${Math.round((n as number) / total * 100)}%)`} />
          ))}
        </div>
      </Card>
    </div>
    <div className="nx-mt"><Card>
      <SectionHeader title="Status detail" actions={<a href="/audit">Audit trail</a>} />
      <DataTable columns={["status", "count"]}
        rows={Object.entries(m.runs_by_status || {}).map(([s, n]) => [<Badge key={s} value={s} />, n])} />
    </Card></div>
  </>);
}
