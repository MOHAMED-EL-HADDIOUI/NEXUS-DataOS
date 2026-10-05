"use client";
import { useEffect, useMemo, useState } from "react";
import { Badge, Button, Card, DataTable, EmptyState, Field, LoadingState, PageHeader, Reveal } from "../../components/ui";
import { Icon } from "../../components/icons";
import { api } from "../../lib/api";
interface Item { actor: string; run_id: string; tool: string; action_class: string;
  risk: string; decision: string; reason_codes: string[]; policy_version: string }
const DECISIONS = ["all", "ALLOW", "DENY", "REQUIRE_APPROVAL"] as const;
export default function P() {
  const [items, setItems] = useState<Item[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [f, setF] = useState("");
  const [dec, setDec] = useState<(typeof DECISIONS)[number]>("all");
  useEffect(() => { api.audit().then(d => { setItems(d.items as Item[] || []); setLoaded(true); })
    .catch(() => setLoaded(true)); }, []);
  const shown = useMemo(() => {
    const n = f.trim().toLowerCase();
    return items.filter(a => (dec === "all" || a.decision === dec) &&
      (!n || [a.actor, a.tool, a.decision, a.action_class, a.run_id].join(" ").toLowerCase().includes(n)));
  }, [items, f, dec]);
  if (!loaded) return (<><PageHeader title="Audit" /><LoadingState label="Loading audit trail" /></>);
  return (<>
    <PageHeader title="Audit trail" eyebrow="Govern" sub="Append-only record of every tool call with policy version — including denials."
      actions={<Badge value="append-only" />} />
    <div className="nx-filterrow">
      <Field label="Filter" htmlFor="audit-q" hint="Actor, tool, decision, action class or run id.">
        <div className="nx-search">
          <Icon name="search" size={16} />
          <input id="audit-q" className="nx-input" placeholder="analyst, postgres.query, DENY…"
            value={f} onChange={e => setF(e.target.value)} role="searchbox" />
        </div>
      </Field>
      <div className="nx-tabs" role="tablist" aria-label="Decision filter">
        {DECISIONS.map(d => <button key={d} role="tab" aria-selected={dec === d} onClick={() => setDec(d)}>{d}</button>)}
      </div>
    </div>
    {shown.length === 0 && <EmptyState title="No audit events match" icon="clipboard"
      hint="Ask a question or trigger a denial first."
      action={<span className="nx-row"><a className="nx-btn" href="/ask">Ask</a>
        <Button kind="secondary" size="sm" onClick={() => { setF(""); setDec("all"); }}>Clear filters</Button></span>} />}
    {shown.length > 0 && <Reveal><Card>
      <DataTable columns={["actor", "tool", "class", "risk", "decision", "reasons", "policy"]} pageSize={15}
        rows={shown.map(a => [a.actor, a.tool, a.action_class, <Badge key="r" value={a.risk} />,
          <Badge key="d" value={a.decision} />, (a.reason_codes || []).join(", "), a.policy_version])} />
      <p className="nx-muted"><Icon name="info" size={13} /> Decisions render as text badges, never color alone.
        Application role has INSERT only.</p>
    </Card></Reveal>}
  </>);
}
