"use client";
import { useEffect, useState } from "react";
import { Badge, Card, Code, CopyButton, EmptyState, ErrorState, LoadingState,
  PageHeader, SectionHeader, Timeline, type TLStep } from "../../../components/ui";
const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

function toSteps(steps: any[]): TLStep[] {
  return (steps || []).map(s => {
    const tokens = s.tokens_in != null || s.tokens_out != null
      ? `${s.tokens_in ?? 0}+${s.tokens_out ?? 0} tok${s.cost != null ? ` · $${Number(s.cost).toFixed(4)}` : ""}`
      : undefined;
    const extra = [s.model && `model ${s.model}`, s.sql && `sql ${(s.sql as string).slice(0, 90)}…`,
      s.cache_hit != null && `cache_hit=${s.cache_hit}`,
      s.failed ? `failed: ${s.failed}` : undefined].filter(Boolean).join(" · ") || undefined;
    return {node: s.node, latency_ms: s.latency_ms, state: "done" as const,
      tokens, extra, detail: JSON.stringify(s, null, 2)};
  });
}

export default function RunDetail({id}: {id: string}) {
  const [run, setRun] = useState<any>(null);
  const [trace, setTrace] = useState<any>(null);
  const [lin, setLin] = useState<any>(null);
  const [err, setErr] = useState("");
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    let live = true;
    Promise.all([
      fetch(`${API}/runs/${id}`).then(x => { if (!x.ok) throw new Error(`run ${x.status}`); return x.json(); }),
      fetch(`${API}/runs/${id}/trace`).then(x => x.json()),
      fetch(`${API}/runs/${id}/lineage`).then(x => x.json()),
    ]).then(([r, t, l]) => { if (live) { setRun(r); setTrace(t); setLin(l); } })
      .catch(e => { if (live) setErr(String(e)); });
    return () => { live = false; };
  }, [id, retry]);
  if (err) return (<><PageHeader title={`Run ${id}`} eyebrow="Observe" />
    <ErrorState title="Run not found" hint="Runs persist across restarts when Postgres is reachable."
      retry={() => { setErr(""); setRetry(r => r + 1); }} /></>);
  if (!run) return (<><PageHeader title={`Run ${id}`} eyebrow="Observe" /><LoadingState label="Loading run" lines={4} /></>);
  const steps = toSteps(trace?.steps || []);
  const totalMs = steps.reduce((a, s) => a + (s.latency_ms || 0), 0);
  return (<>
    <PageHeader title={`Run ${id}`} eyebrow="Observe" sub={run.question}
      actions={<span><Badge value={run.status} /> <a className="nx-btn ghost sm" href="/dashboard">Dashboard</a></span>} />
    <Card>
      <SectionHeader title="Agent execution" sub={`${steps.length} steps · ${totalMs} ms total`} />
      {steps.length === 0
        ? <EmptyState title="No trace recorded" hint="Older runs may predate tracing." icon="history" />
        : <Timeline steps={steps} />}
    </Card>
    <div className="nx-grid nx-mt" style={{gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))"}}>
      <Card><SectionHeader title="Validated SQL"
        actions={<CopyButton text={run?.answer?.sql || run?.sql || ""} label="Copy SQL" />} />
        <Code>{run?.answer?.sql || run?.sql || "—"}</Code></Card>
      <Card><SectionHeader title="Lineage"
        sub="fact → result → query → tables/columns → connection" />
        <ol className="nx-steps">
          {(lin?.nodes || []).slice(0, 8).map((n: any) => (
            <li key={n.id}><span className="nx-dot" aria-hidden="true" />
              <span><strong>{n.type}</strong> <span className="nx-muted">{String(n.ref || n.id).slice(0, 80)}</span></span></li>))}
        </ol>
        <p className="nx-muted">semantic v{lin?.semantic_version} · policy v{lin?.policy_version} ·
          provenance recorded: {String(lin?.provenance)}</p>
      </Card>
    </div>
  </>);
}
