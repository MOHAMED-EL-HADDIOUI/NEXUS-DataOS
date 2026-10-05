"use client";
import { useEffect, useState } from "react";
import { Badge, Button, Card, Code, CopyButton, EmptyState, Field, LoadingState,
  PageHeader, SectionHeader, ToastHost, useToasts } from "../../components/ui";
import { Icon } from "../../components/icons";
const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
export default function P() {
  const [m, setM] = useState<{version: number; metrics: string[]} | null>(null);
  const [yaml, setYaml] = useState("");
  const [push, toasts] = useToasts();
  useEffect(() => {
    fetch(`${API}/semantic/metrics`).then(x => x.json()).then(d => {
      setM(d);
      setYaml(`version: ${d.version}\nmetrics:\n${(d.metrics || []).map((x: string) => `  ${x}:\n    certified: true`).join("\n")}`);
    }).catch(() => push("bad", "Could not load metrics."));
  }, []);
  if (!m) return (<><PageHeader title="Semantic metrics" /><LoadingState label="Loading metrics" /></>);
  return (<>
    <PageHeader title={`Semantic metrics (v${m.version})`} eyebrow="Operate"
      sub="Certified definitions agents must use instead of inventing their own. Editing bumps the version and invalidates the plan cache."
      actions={<Badge value={`${m.metrics.length} certified`} />} />
    {m.metrics.length === 0
      ? <EmptyState title="No certified metrics" icon="book" hint="Add metrics to demo/semantic/metrics.yaml." />
      : <div className="nx-grid" style={{gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))"}}>
          {m.metrics.map((x) => (
            <Card key={x} lift>
              <div className="nx-row" style={{justifyContent: "space-between"}}>
                <h3 style={{margin: 0, display: "inline-flex", alignItems: "center", gap: 8}}>
                  <span className="nx-card-ic" style={{margin: 0}}><Icon name="book" size={16} /></span>{x}</h3>
                <Badge value="certified" />
              </div>
              <p className="nx-muted" style={{marginBottom: 0}}>versioned · cache-keyed · validator-checked</p>
            </Card>))}
        </div>}
    <Card>
      <SectionHeader title="demo/semantic/metrics.yaml" actions={<CopyButton text={yaml} label="Copy YAML" />} />
      <Code>{yaml}</Code>
    </Card>
    <ToastHost toasts={toasts} />
  </>);
}
