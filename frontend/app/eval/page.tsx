"use client";
import { useEffect, useMemo, useState } from "react";
import { BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid, ResponsiveContainer } from "recharts";
import { Badge, Button, Card, Code, DataTable, EmptyState, LoadingState, Meter,
  PageHeader, Reveal, SectionHeader } from "../../components/ui";
import { Icon } from "../../components/icons";
import { api } from "../../lib/api";
interface Run { file: string; config?: string; n?: number; execution_accuracy?: number | null;
  behavior_accuracy?: number | null; date?: string }
interface CaseScore { id: string; category: string; execution_accuracy: number | null; behavior_ok: boolean }
export default function P() {
  const [runs, setRuns] = useState<Run[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [running, setRunning] = useState(false);
  const [sel, setSel] = useState<string | null>(null);
  const [detail, setDetail] = useState<CaseScore[] | null>(null);
  const load = () => api.compare().then(d => { setRuns(d.runs || []); setLoaded(true); })
    .catch(() => setLoaded(true));
  useEffect(() => { load(); }, []);
  useEffect(() => {
    if (!sel) { setDetail(null); return; }
    api.evalRun(sel).then(d => setDetail((d.scores as CaseScore[]) || [])).catch(() => setDetail([]));
  }, [sel]);
  async function smoke() {
    setRunning(true);
    try {
      await fetch(`${(process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000")}/eval/runs`,
        {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({limit: 10, config: "ui-smoke"})});
      await load();
    } finally { setRunning(false); }
  }
  const chart = runs.filter(r => typeof r.execution_accuracy === "number")
    .map(r => ({name: r.file.slice(0, 13), acc: r.execution_accuracy as number}));
  const cats = useMemo(() => {
    if (!detail) return [];
    const byCat: Record<string, {n: number; pass: number}> = {};
    for (const s of detail) {
      const b = byCat[s.category] || (byCat[s.category] = {n: 0, pass: 0});
      if (s.execution_accuracy !== null && s.execution_accuracy !== undefined) {
        b.n++; if (s.execution_accuracy === 1) b.pass++;
      }
    }
    return Object.entries(byCat).map(([c, v]) => ({category: c, ...v,
      acc: v.n ? Math.round(v.pass / v.n * 100) / 100 : null}));
  }, [detail]);
  const fails = (detail || []).filter(s => s.execution_accuracy === 0);
  if (!loaded) return (<><PageHeader title="Evaluation" /><LoadingState label="Loading eval history" /></>);
  return (<>
    <PageHeader title="Evaluation" eyebrow="Observe"
      sub="Golden-set execution accuracy from real runs, measured ablation and the regression gate."
      actions={<Button disabled={running} onClick={smoke}>
        <Icon name={running ? "timer" : "play"} size={15} />{running ? "Running…" : "Run 10-case smoke"}</Button>} />
    <p className="nx-muted">Real-LLM runs need provider keys (NEXUS_MOCK_LLM=0).</p>
    <div className="nx-grid" style={{gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))"}}>
      <Card>
        <SectionHeader title="Execution accuracy per recorded run" />
        {chart.length === 0 ? <EmptyState title="No runs yet" hint="Record one with the smoke button." icon="flask" />
          : <ResponsiveContainer width="100%" height={260}>
              <BarChart data={chart} role="img" aria-label="Execution accuracy per recorded eval run">
                <CartesianGrid strokeDasharray="3 3" stroke="#94a3b8" />
                <XAxis dataKey="name" /><YAxis domain={[0, 1]} />
                <Tooltip contentStyle={{backgroundColor: "var(--color-card)", border: "1px solid var(--color-border)"}} />
                <Bar dataKey="acc" name="execution accuracy" fill="#3b82f6" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>}
      </Card>
      <Card>
        <SectionHeader title="Recorded runs" sub="Select a run for per-category drill-down" />
        {runs.length === 0 ? <EmptyState title="No runs yet" hint="Record one with the smoke button." icon="flask" />
          : <DataTable columns={["file", "execution", "behavior", "date"]}
              rows={runs.map(r => [r.file, r.execution_accuracy ?? "n/a",
                r.behavior_accuracy ?? "n/a", (r.date || "").slice(0, 19)])} pageSize={6} />}
        <p className="nx-muted">Drill down:</p>
        <div className="nx-row">
          {runs.slice(0, 4).map(r => <Button key={r.file} kind="ghost" size="sm" onClick={() => setSel(r.file)}>
            {r.file.slice(0, 18)}</Button>)}
        </div>
      </Card>
    </div>
    {sel && <div className="nx-mt"><Reveal><Card>
      <SectionHeader title={`Categories — ${sel.slice(0, 24)}`} actions={<Button kind="ghost" size="sm" onClick={() => setSel(null)}>Close</Button>} />
      {!detail ? <LoadingState label="Loading run detail" lines={2} />
        : detail.length === 0 ? <EmptyState title="No case detail" hint="This recording has no per-case scores." icon="file" />
        : <>
          <div className="nx-grid" style={{gap: 12}}>
            {cats.map(c => (
              <div key={c.category} className="nx-row" style={{alignItems: "center"}}>
                <span style={{flex: 1, minWidth: 160}}>
                  <Meter label={c.category} value={c.pass} max={Math.max(c.n, 1)}
                    display={`${c.pass}/${c.n}`} good={c.acc === 1} />
                </span>
                <Badge value={c.acc === 1 ? "passed" : c.acc === null ? "n/a" : "failed"} />
              </div>))}
          </div>
          {fails.length > 0 && <>
            <h4>Failing cases ({fails.length})</h4>
            <DataTable columns={["id", "category", "behavior"]} pageSize={8}
              rows={fails.map(s => [s.id, s.category, String(s.behavior_ok)])} />
          </>}
        </>}
    </Card></Reveal></div>}
    <details className="nx-details nx-mt"><summary>How scoring works</summary>
      <Code>execution accuracy = result-set equivalence vs reference_sql (order-insensitive, numeric tolerance).
behavior accuracy = clarify / deny / approval cases behaved correctly.
CI gate fails when accuracy drops &gt; 3 points vs evals/baselines/baseline.json.</Code>
    </details>
  </>);
}
