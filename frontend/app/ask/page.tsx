"use client";
import { useEffect, useRef, useState } from "react";
import ChartView from "../../components/ChartView";
import { Icon } from "../../components/icons";
import { Alert, Badge, Button, Card, Code, CopyButton, DataTable, EmptyState, Field,
  PageHeader, Reveal, SectionHeader, Timeline, type TLStep } from "../../components/ui";
import { api, type RunDetail } from "../../lib/api";
const EXAMPLES = ["What was revenue in September 2025?", "Why did revenue change in September?",
  "Which products had declining sentiment while revenue increased?", "Build a daily customer health pipeline."];
const STAGE_LABEL: Record<string, string> = {
  plan: "Planning", sql_generate: "Generating SQL", sql_validate: "Validating SQL",
  execute: "Executing", analyze_retry: "Re-analyzing", llm: "Reasoning",
};

function LiveProgress({runId, done}: {runId: string | null; done: boolean}) {
  const [steps, setSteps] = useState<TLStep[]>([]);
  useEffect(() => {
    if (!runId || done) return;
    const es = new EventSource(
      `${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}/runs/${runId}/events`);
    es.addEventListener("node", (e: MessageEvent) => {
      try {
        const s = JSON.parse(e.data);
        setSteps(prev => [...prev.filter(p => p.node !== s.node),
          {node: STAGE_LABEL[s.node] || s.node, latency_ms: s.latency_ms, state: "done" as const,
           tokens: s.tokens_in != null ? `${s.tokens_in + s.tokens_out} tok · $${Number(s.cost || 0).toFixed(4)}` : undefined,
           detail: JSON.stringify(s, null, 2)}]);
      } catch { /* partial event; ignore */ }
    });
    es.addEventListener("status", () => es.close());
    es.addEventListener("done", () => es.close());
    es.onerror = () => es.close();
    return () => es.close();
  }, [runId, done]);
  if (!runId || done) return null;
  return (
    <Card>
      <div className="nx-row" style={{justifyContent: "space-between"}}>
        <h3 style={{margin: 0}}>Agent working</h3>
        <span className="nx-badge info nx-pulse">running</span>
      </div>
      <div role="status" aria-busy="true" aria-label="Agent execution progress">
        {steps.length === 0 ? <>
          <p className="nx-muted">Opening execution stream…</p>
          <div className="nx-grid" style={{gap: 8}} aria-hidden="true">
            <div className="nx-skeleton" style={{height: 30}} />
            <div className="nx-skeleton" style={{height: 30}} />
          </div>
        </> : <Timeline steps={steps} />}
      </div>
    </Card>
  );
}

export default function AskPage() {
  const [q, setQ] = useState(EXAMPLES[0]);
  const [res, setRes] = useState<RunDetail | null>(null);
  const [runId, setRunId] = useState<string | null>(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const boxRef = useRef<HTMLTextAreaElement>(null);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "/" && document.activeElement?.tagName !== "TEXTAREA" && document.activeElement?.tagName !== "INPUT") {
        e.preventDefault(); boxRef.current?.focus();
      }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, []);
  async function run() {
    setErr(""); setRes(null); setBusy(true);
    try {
      const j = await api.ask(q);
      setRunId(j.run_id);
      setRes(await api.run(j.run_id));
    } catch (e) { setErr(String(e)); } finally { setBusy(false); }
  }
  async function answerClar() {
    if (!res) return;
    const opts = Object.fromEntries((res.ambiguities || []).map(a => [a.kind, a.options?.[0] || "2025-09"]));
    setBusy(true);
    try { const r = await api.clarify(res.run_id, opts); setRunId(r.run_id); setRes(r); }
    catch (e) { setErr(String(e)); } finally { setBusy(false); }
  }
  const a = res?.answer;
  return (<>
    <PageHeader title="Ask NEXUS" eyebrow="Ask"
      sub="Natural language in — validated SQL, chart and verified explanation out."
      actions={<span className="nx-muted">Press <kbd>/</kbd> to focus</span>} />
    <Card>
      <Field label="Question" htmlFor="ask-q" hint="Try revenue, sentiment, comparisons — or destructive requests to see governance.">
        <textarea id="ask-q" ref={boxRef} className="nx-textarea" style={{minHeight: 64}} value={q}
          onChange={e=>setQ(e.target.value)} onKeyDown={e => {
            if ((e.ctrlKey || e.metaKey) && e.key === "Enter" && !busy && q.trim()) run(); }} />
      </Field>
      <div className="nx-row nx-mt">
        <Button onClick={run} disabled={busy || !q.trim()}>
          <Icon name={busy ? "timer" : "play"} size={16} />{busy ? "Running…" : "Run"}<kbd>⌃↵</kbd>
        </Button>
        {EXAMPLES.map(ex => <Button key={ex} kind="ghost" size="sm" onClick={()=>setQ(ex)}>
          {ex.length > 42 ? ex.slice(0, 42) + "…" : ex}</Button>)}
      </div>
    </Card>
    {err && <Alert kind="bad">{err}</Alert>}
    {busy && !res && <LiveProgress runId={runId} done={false} />}
    {res?.status === "awaiting_clarification" && <Reveal><Card>
      <h3 style={{marginTop: 0}}>Clarification needed</h3>
      {(res.ambiguities || []).map(x => <p key={x.kind}><strong>{x.question}</strong><br />
        <span className="nx-muted">{x.options?.join(", ")}</span></p>)}
      <Button onClick={answerClar} disabled={busy}>Answer with first options</Button>
    </Card></Reveal>}
    {res && ["denied", "failed_safely"].includes(res.status) && (
      <Alert kind={res.status === "denied" ? "bad" : "warn"}>
        <strong>{res.status === "denied" ? "Denied by policy" : "Refused safely"}</strong>
        <Code copy={JSON.stringify(res)}>{JSON.stringify(res, null, 2)}</Code>
      </Alert>)}
    {a && <div className="nx-grid nx-mt">
      <Reveal><Card>
        <div className="nx-row" style={{justifyContent: "space-between"}}>
          <h3 style={{margin: 0}}>Answer</h3>
          <span><Badge value={a.reliability} /> <Badge value={a.cache_hit ? "cache hit" : "fresh"} /></span>
        </div>
        <p style={{fontSize: 17}}>{a.narrative}</p>
        {(a.assumptions?.length || 0) > 0 && <Alert kind="warn">Assumptions: {a.assumptions?.join("; ")}</Alert>}
        {(a.warnings?.length || 0) > 0 && <Alert kind="warn">Warnings: {a.warnings.join("; ")}</Alert>}
        {(a.reliability_reasons?.length || 0) > 0 &&
          <p className="nx-muted">Why {a.reliability} reliability: {(a.reliability_reasons || []).join(", ")}</p>}
      </Card></Reveal>
      {Boolean((a.chart as any)?.type) && (a.chart as any).type !== "table" && (
        <Reveal><Card><ChartView spec={a.chart as any} columns={a.columns} rows={a.rows as unknown[][]} /></Card></Reveal>)}
      <Reveal><Card>
        <SectionHeader title="Results" actions={<a href={`/runs/${res.run_id}`}>Trace</a>} />
        {a.rows.length === 0
          ? <EmptyState title="No rows returned" hint="Loosen filters or check the time range." icon="db" />
          : <DataTable columns={a.columns} rows={a.rows} pageSize={8} />}
      </Card></Reveal>
      <details className="nx-details nx-mt"><summary>Evidence — SQL, facts, plan</summary>
        <div className="nx-row" style={{justifyContent: "space-between", alignItems: "center"}}>
          <span className="nx-muted">Validated SQL</span><CopyButton text={a.sql} label="Copy SQL" />
        </div>
        <Code copy={a.sql}>{a.sql}{"\n\n"}Facts: {JSON.stringify(a.facts, null, 2)}</Code>
        <p><a href={`/runs/${res.run_id}`}>Full trace and lineage</a></p>
      </details>
    </div>}
  </>);
}
