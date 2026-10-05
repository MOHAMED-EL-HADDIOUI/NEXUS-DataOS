"use client";
import { useState } from "react";
import { Alert, Badge, Button, Card, Code, Field, PageHeader, Reveal,
  ToastHost, useToasts } from "../../components/ui";
import { Icon } from "../../components/icons";
const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
function auth(): Record<string, string> {
  if (typeof localStorage === "undefined") return {};
  const t = localStorage.getItem("nexus_token");
  return t ? {Authorization: `Bearer ${t}`} : {};
}
const STEPS: [string, string][] = [
  ["Request", "Describe the mart, grain and schedule."],
  ["Discover & profile", "Catalog scan plus column statistics."],
  ["Design", "Model draft for review."],
  ["Generate dbt + Dagster", "Code plus static checks."],
  ["Static checks", "Compile clean before anything runs."],
  ["Sandbox run", "Sandbox Postgres only — never production."],
  ["Quality report", "Pass or fail before a human sees it."],
  ["Human approval", "Hash-bound approve or reject."],
  ["Deploy", "Approval required to unblock."],
  ["Monitor", "Freshness and failure tracking."],
];
export default function P() {
  const [req, setReq] = useState("Build a daily customer health pipeline.");
  const [res, setRes] = useState<any>(null);
  const [msg, setMsg] = useState("");
  const [msgKind, setMsgKind] = useState<"ok" | "bad" | "info">("info");
  const [busy, setBusy] = useState(false);
  const [push, toasts] = useToasts();
  async function gen() {
    setMsg(""); setBusy(true);
    try {
      const d = await fetch(`${API}/pipelines/generate`, {method: "POST",
        headers: {"Content-Type": "application/json", ...auth()}, body: JSON.stringify({request: req})}).then(x => x.json());
      setRes(d);
      push(d?.quality_report?.passed ? "ok" : "info", "Pipeline generated. Review before approving.");
    } catch (e) { push("bad", String(e)); } finally { setBusy(false); }
  }
  async function approve(ok: boolean) {
    if (!res?.approval_id) return;
    await fetch(`${API}/approvals/${res.approval_id}/decision`, {method: "POST",
      headers: {"Content-Type": "application/json", ...auth()},
      body: JSON.stringify({approve: ok, comment: "ui"})});
    setMsg(ok ? "Approved — deploy is now unblocked." : "Rejected.");
    setMsgKind(ok ? "ok" : "bad");
    push(ok ? "ok" : "info", ok ? "Approved." : "Rejected.");
  }
  async function deploy() {
    if (!res?.approval_id) return;
    const d = await fetch(`${API}/pipelines/${res.pipeline_id}/deploy`, {method: "POST",
      headers: {"Content-Type": "application/json", ...auth()},
      body: JSON.stringify({approval_id: res.approval_id})}).then(x => x.json());
    const done = d.status === "deployed";
    setMsg(done ? `Deployed to ${d.path}` : `Deploy blocked: ${d.detail || "needs approval"}`);
    setMsgKind(done ? "ok" : "bad");
    push(done ? "ok" : "bad", done ? "Deployed." : "Deploy blocked — approve first.");
  }
  return (<>
    <PageHeader title="Data pipelines" eyebrow="Operate" sub="The data-engineering agent: profile → design → generate → test → approve → deploy." />
    <Card>
      <ol className="nx-stepper" aria-label="Pipeline flow">
        {STEPS.map(([s, hint], i) => (
          <li key={s} className={i > 6 ? "gate" : "done"}>
            <span className="nx-step-num" aria-hidden="true">{i + 1}</span>
            <span><strong>{s}{i > 7 && " · gate"}</strong><p>{hint}</p></span>
          </li>))}
      </ol>
    </Card>
    <div className="nx-mt"><Card>
      <Field label="Pipeline request" htmlFor="pipe-req" hint="Describe the mart, grain and schedule.">
        <textarea id="pipe-req" className="nx-textarea" value={req} onChange={e => setReq(e.target.value)} />
      </Field>
      <div className="nx-mt"><Button onClick={gen} disabled={busy || !req.trim()}>
        <Icon name={busy ? "timer" : "workflow"} size={15} />{busy ? "Generating…" : "Generate + static checks"}</Button></div>
    </Card></div>
    {res && <div className="nx-grid" style={{gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))"}}>
      <Reveal><Card><h3 style={{marginTop: 0}}>Design</h3>
        <Code>{JSON.stringify(res.design, null, 2)}</Code></Card></Reveal>
      <Reveal delay={80}><Card>
        <div className="nx-row" style={{justifyContent: "space-between"}}>
          <h3 style={{margin: 0}}>Quality report</h3>
          <Badge value={res.quality_report?.passed ? "passed" : "failed"} />
        </div>
        <Code>{JSON.stringify(res.quality_report, null, 2)}</Code>
        <p className="nx-muted">approval {res.approval_id} · artifact {res.artifact_hash?.slice(0, 12)}…</p>
        <div className="nx-row">
          <Button kind="secondary" onClick={() => approve(true)}>
            <Icon name="check" size={15} />Approve</Button>
          <Button kind="danger" onClick={() => approve(false)}>
            <Icon name="x" size={15} />Reject</Button>
          <Button kind="ghost" onClick={deploy}>
            <Icon name="send" size={15} />Deploy (needs approval)</Button>
        </div>
        {msg && <div className="nx-mt"><Alert kind={msgKind}>{msg}</Alert></div>}
      </Card></Reveal>
    </div>}
    <ToastHost toasts={toasts} />
  </>);
}
