"use client";
import { useEffect, useState } from "react";
import { Badge, Button, Card, Code, CopyButton, EmptyState, LoadingState,
  PageHeader, Reveal, ToastHost, useToasts } from "../../components/ui";
import { Icon } from "../../components/icons";
import { api, type Approval } from "../../lib/api";
export default function P() {
  const [items, setItems] = useState<Approval[]>([]);
  const [busy, setBusy] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [push, toasts] = useToasts();
  const load = () => api.approvals().then(d => { setItems(d.items || []); setLoaded(true); })
    .catch(() => setLoaded(true));
  useEffect(() => { load(); }, []);
  async function decide(id: string, approve: boolean) {
    setBusy(true);
    try {
      await api.decide(id, approve, approve ? "approved from console" : "rejected from console");
      push(approve ? "ok" : "info", approve ? "Approval recorded." : "Rejection recorded.");
      await load();
    } catch (e) { push("bad", `Decision failed: ${e}`); } finally { setBusy(false); }
  }
  const pending = items.filter(a => !a.decided).length;
  if (!loaded) return (<><PageHeader title="Approvals" /><LoadingState label="Loading approvals" /></>);
  return (<>
    <PageHeader title="Approvals" eyebrow="Govern"
      sub="Hash-bound human approval: any artifact change requires a new approval; approver must differ from requester."
      actions={pending > 0 ? <Badge value={`${pending} pending`} pulse /> : undefined} />
    {items.length === 0 && <EmptyState title="No approvals" icon="shield"
      hint="Trigger one: ask for a PII export or generate a pipeline, then approve it here."
      action={<a className="nx-btn" href="/ask">Ask something risky</a>} />}
    {items.map((a, i) => <Reveal key={a.id} delay={Math.min(i, 5) * 60}><Card data-risk={a.risk}>
      <div className="nx-row" style={{justifyContent: "space-between"}}>
        <strong style={{display: "inline-flex", alignItems: "center", gap: 8}}>
          <Icon name="shield" size={17} />{a.action}</strong>
        <span><Badge value={a.risk} /> <Badge value={a.decided ? (a.decision || "?") : "pending"} /></span>
      </div>
      <p className="nx-muted">run {a.run_id} · requested by {a.requester}</p>
      <p className="nx-muted">artifact hash: <code>{a.artifact_hash}</code>
        <CopyButton text={a.artifact_hash} label="Copy artifact hash" /></p>
      <Code>{a.artifact_preview}</Code>
      {!a.decided && <div className="nx-row nx-mt">
        <Button disabled={busy} onClick={() => decide(a.id, true)}>
          <Icon name="check" size={15} />Approve</Button>
        <Button kind="danger" disabled={busy} onClick={() => decide(a.id, false)}>
          <Icon name="x" size={15} />Reject</Button>
      </div>}
    </Card></Reveal>)}
    <ToastHost toasts={toasts} />
  </>);
}
