"use client";
import { useEffect, useMemo, useState } from "react";
import { Badge, Card, DataTable, EmptyState, Field, LoadingState, PageHeader, Reveal } from "../../components/ui";
import { Icon } from "../../components/icons";
import { api } from "../../lib/api";
interface Col { name: string; type: string; pii?: string | null; desc?: string }
export default function P() {
  const [tables, setTables] = useState<{name: string; columns: Col[]}[]>([]);
  const [q, setQ] = useState("");
  const [loaded, setLoaded] = useState(false);
  const [err, setErr] = useState(false);
  useEffect(() => {
    api.catalog().then(d => { setTables(d.tables || []); setLoaded(true); }).catch(() => { setLoaded(true); setErr(true); });
  }, []);
  const shown = useMemo(() => {
    const needle = q.trim().toLowerCase();
    if (!needle) return tables;
    return tables.filter(t => t.name.includes(needle) ||
      t.columns.some(c => c.name.includes(needle) || (c.desc || "").toLowerCase().includes(needle)));
  }, [tables, q]);
  if (!loaded) return (<><PageHeader title="Catalog" /><LoadingState label="Loading catalog" /></>);
  if (err) return (<><PageHeader title="Catalog" />
    <EmptyState title="Catalog unreachable" icon="db" hint="Is the API running?"
      action={<a className="nx-btn" href="/connections">Check connections</a>} /></>);
  return (<>
    <PageHeader title="Catalog" eyebrow="Operate" sub="Tables, columns, descriptions and PII tags — what retrieval and policy reason over."
      actions={<span className="nx-muted">{tables.length} tables</span>} />
    <Field label="Filter tables and columns" htmlFor="cat-q" hint="Matches names and descriptions.">
      <div className="nx-search">
        <Icon name="search" size={16} />
        <input id="cat-q" className="nx-input" placeholder="e.g. email, order, sentiment…"
          value={q} onChange={e => setQ(e.target.value)} role="searchbox" />
      </div>
    </Field>
    {shown.length === 0 && <EmptyState title="No matches" icon="search"
      hint="Try a table name (orders, reviews) or column (email, sentiment)." />}
    {shown.map((t, i) => <Reveal key={t.name} delay={Math.min(i, 4) * 50}><Card>
      <div className="nx-row" style={{justifyContent: "space-between"}}>
        <h3 style={{margin: 0, display: "inline-flex", alignItems: "center", gap: 8}}>
          <Icon name="table" size={17} />{t.name}</h3>
        <span><Badge value={`${t.columns.length} columns`} />
          {t.columns.some(c => c.pii) && <> <Badge value="PII" /></>}</span>
      </div>
      <div className="nx-mt">
      <DataTable columns={["column", "type", "pii tag", "description"]}
        rows={t.columns.map(c => [c.name, <code key="t">{c.type}</code>,
          c.pii ? <Badge key="p" value={c.pii} /> : "—", c.desc || ""])} />
      </div>
      {t.columns.some(c => c.pii) && <p className="nx-muted">
        PII columns are masked unless your role includes pii_reader.</p>}
    </Card></Reveal>)}
  </>);
}
