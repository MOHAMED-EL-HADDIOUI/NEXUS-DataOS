import { Alert, Badge, Card, SectionHeader } from "../../components/ui";
import { Icon } from "../../components/icons";
import Logo from "../../components/Logo";

const TRACE = ["Here is the answer", "Here is how it was calculated", "Here is where the data came from",
  "Here is what the agents did", "Here is why the system was allowed to do it"];
const PRINCIPLES: [string, string][] = [
  ["LLM proposes, deterministic systems validate", "Every model output crosses a typed, validated boundary before it has any effect."],
  ["Single choke point for actions", "Agents request tools through one gateway — they never hold connections or credentials."],
  ["Defense in depth for SQL", "Parser, allowlists, policy, read-only role, timeouts and limits — never regex alone."],
  ["Numbers are referenced, not typed", "The model cites fact IDs; code renders and verifies every value."],
  ["Fail safely", "Bounded retries, then an explicit failure — never a fabricated answer."],
  ["Measure everything", "A golden set, a measured ablation and a CI regression gate back every quality claim."],
];
const STACK = ["Next.js", "FastAPI", "LangGraph", "PostgreSQL + pgvector", "Redis", "dbt + Dagster", "OpenTelemetry", "Docker"];
const FLOW: [string, string][] = [
  ["1 · Ask", "Natural language in. Intent, plan and ambiguities are extracted — never touching data."],
  ["2 · Validate", "SQL is parsed and allowlisted deterministically, then compiled against certified metrics."],
  ["3 · Govern", "Risk is classified, policy decides allow / approve / deny, humans approve the rest."],
  ["4 · Answer", "Results are computed, claims verified against facts, provenance recorded."],
];

export const metadata = {title: "About"};

export default function About() {
  return (<>
    <section className="nx-hero" aria-labelledby="about-h">
      <div className="nx-hero-orb" aria-hidden="true" />
      <p className="nx-kicker">System · design creed</p>
      <p className="nx-eyebrow"><Icon name="spark" size={14} /> Governed multi-agent data platform</p>
      <div className="nx-row" style={{alignItems: "center", marginTop: 12}}>
        <Logo size={52} />
        <h1 id="about-h" className="nx-sr-only">NEXUS DataOS</h1>
      </div>
      <p><strong>Governed multi-agent data engineering &amp; intelligence platform.</strong> Connect
        a database, ask questions in natural language, generate pipelines — and get answers
        you can defend.</p>
      <div className="nx-row">
        <a className="nx-btn" href="/ask">Ask a question <Icon name="arrow" size={16} /></a>
        <a className="nx-btn secondary" href="/dashboard">See it measured</a>
      </div>
    </section>

    <Card>
      <SectionHeader title="Every answer must be traceable" />
      <ol className="nx-steps">
        {TRACE.map(t => <li key={t}><span className="nx-dot" aria-hidden="true" /><span>{t}.</span></li>)}
      </ol>
    </Card>

    <SectionHeader title="How it works" />
    <div className="nx-grid" style={{gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))"}}>
      {FLOW.map(([t, d]) => (
        <Card key={t} lift><h3 style={{marginTop: 0, fontSize: 16}}>{t}</h3>
          <p className="nx-muted" style={{marginBottom: 0}}>{d}</p></Card>))}
    </div>

    <SectionHeader title="Principles (non-negotiable)" />
    <div className="nx-grid" style={{gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))"}}>
      {PRINCIPLES.map(([t, d]) => (
        <Card key={t}><h3 style={{marginTop: 0, fontSize: 16, display: "flex", gap: 8, alignItems: "center"}}>
          <Icon name="lock" size={15} />{t}</h3>
          <p className="nx-muted" style={{marginBottom: 0}}>{d}</p></Card>))}
    </div>

    <Card>
      <SectionHeader title="Measured, not claimed" />
      <div className="nx-row">
        <Badge value="0.70 execution" /> <Badge value="1.00 behavior" /> <Badge value="+0.36 semantic" />
      </div>
      <p>Mock-LLM floor on 100 golden cases (100 measurable). Disabling the semantic-first path
        drops execution to 0.34 — the marginal contribution of certified metrics + routers.</p>
      <p><a className="nx-btn secondary sm" href="/eval">Full results, ablation and method</a></p>
    </Card>

    <SectionHeader title="Stack" />
    <p>{STACK.map(s => <span key={s} className="nx-badge info" style={{marginRight: 8, marginBottom: 8}}>{s}</span>)}</p>

    <Alert kind="info">NEXUS DataOS is a working title — check name/trademark collisions
      before any public launch. Code identifiers use <code>nexus</code>.</Alert>

    <SectionHeader title="Go further" />
    <div className="nx-row">
      <a className="nx-btn" href="/ask">Ask</a>
      <a className="nx-btn secondary" href="/pipelines">Generate a pipeline</a>
      <a className="nx-btn ghost" href="http://localhost:8000/docs">API docs</a>
    </div>
    <div className="nx-row">
      <a className="nx-btn" href="/ask">Ask</a>
      <a className="nx-btn secondary" href="/pipelines">Generate a pipeline</a>
      <a className="nx-btn ghost" href="http://localhost:8000/docs">API docs</a>
    </div>
  </>);
}
