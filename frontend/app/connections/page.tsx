"use client";
import { useEffect, useState } from "react";
import { Alert, Badge, Button, Card, DataTable, EmptyState, Field, LoadingState,
  PageHeader, StatusIndicator, ToastHost, useToasts } from "../../components/ui";
import { Icon } from "../../components/icons";
import { api } from "../../lib/api";
const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
export default function P() {
  const [tables, setTables] = useState<string[]>([]);
  const [file, setFile] = useState("");
  const [msg, setMsg] = useState("");
  const [msgBad, setMsgBad] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [busy, setBusy] = useState(false);
  const [push, toasts] = useToasts();
  const load = () => fetch(`${API}/connections`)
    .then(x => x.json()).then(() => api.catalog()).then(d => {
      setTables(d.tables.map(t => t.name)); setLoaded(true);
    }).catch(() => setLoaded(true));
  useEffect(() => { load(); }, []);
  async function upload() {
    setMsg(""); setBusy(true);
    try {
      const lines = file.split("\n").filter(l => l.trim());
      if (lines.length < 2 || !lines[0].includes(",")) { setMsg("Paste CSV text with a header row first."); setMsgBad(true); return; }
      const r = await fetch(`${API}/connections/csv`,
        {method: "POST", headers: {"Content-Type": "application/json"},
         body: JSON.stringify({table: "upload_" + Date.now().toString(36), csv_text: file})});
      const j = await r.json();
      if (!r.ok) { setMsg(`Rejected: ${j.detail || "invalid csv"}`); setMsgBad(true); return; }
      setMsg(`Registered ${j.tables[0]} (${j.row_count} rows) in schema ${j.schema}.`);
      setMsgBad(false);
      push("ok", "CSV registered.");
      setFile("");
      load();
    } finally { setBusy(false); }
  }
  if (!loaded) return (<><PageHeader title="Connections" /><LoadingState label="Loading connections" /></>);
  return (<>
    <PageHeader title="Connections" eyebrow="Operate" sub="Postgres stays the only SQL path — CSV lands in a per-upload schema." />
    <div className="nx-grid" style={{gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))"}}>
      <Card>
        <h3 style={{marginTop: 0, display: "flex", alignItems: "center", gap: 8}}>
          <Icon name="plug" size={17} />Sources</h3>
        <ul className="nx-steps" aria-label="Configured sources">
          <li><span className="nx-dot" aria-hidden="true" />
            <span><Badge value="demo" /> postgres-demo <span className="nx-muted">· write_mode off</span></span></li>
          <li><span className="nx-dot" aria-hidden="true" />
            <span><Badge value="meta" /> postgres-meta <span className="nx-muted">· catalog, runs, audit</span></span></li>
        </ul>
        <p><StatusIndicator state={tables.length > 0 ? "ok" : "warn"}
          label={tables.length > 0 ? `${tables.length} tables discovered` : "discovery pending"} /></p>
        <h4>Discovered tables</h4>
        {tables.length === 0 ? <EmptyState title="Nothing discovered" icon="db" hint="Is the API reachable?" />
          : <DataTable columns={["table"]} rows={tables.map(t => [t])} pageSize={10} />}
      </Card>
      <Card>
        <h3 style={{marginTop: 0, display: "flex", alignItems: "center", gap: 8}}>
          <Icon name="file" size={17} />Upload CSV</h3>
        <Field label="Paste CSV text" htmlFor="csv" hint="Header row required; validated before registering.">
          <textarea id="csv" className="nx-textarea" style={{minHeight: 120, fontFamily: "var(--font-mono)", fontSize: 12}}
            placeholder={"id,amount\n1,10.5\n2,20"} value={file} onChange={e => setFile(e.target.value)} />
        </Field>
        <div className="nx-mt"><Button onClick={upload} disabled={busy || !file.trim()}>
          <Icon name={busy ? "timer" : "send"} size={15} />{busy ? "Validating…" : "Validate + register"}</Button></div>
        {msg && <div className="nx-mt"><Alert kind={msgBad ? "bad" : "info"}>{msg}</Alert></div>}
      </Card>
    </div>
    <ToastHost toasts={toasts} />
  </>);
}
