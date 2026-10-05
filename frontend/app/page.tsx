import { Badge, Card } from "../components/ui";
import { Icon, type IconName } from "../components/icons";
import Logo from "../components/Logo";
import StatsStrip from "../components/StatsStrip";

const FLOWS: {href: string; title: string; text: string; icon: IconName; tags?: string[]}[] = [
  {href: "/ask", title: "Ask in natural language", text: "Validated SQL, chart and verified explanation — every number traced to its source.", icon: "search",
    tags: ["Validated SQL", "Full provenance", "Policy gates"]},
  {href: "/dashboard", title: "Cost & latency", text: "Runs, cache hits, token spend and p50/p95 latency from real traces.", icon: "gauge"},
  {href: "/approvals", title: "Approvals", text: "Hash-bound human approval for exports, pipelines and high-risk actions.", icon: "shield"},
  {href: "/pipelines", title: "Pipelines", text: "dbt + Dagster generation with sandbox tests, quality report and gated deploy.", icon: "workflow"},
  {href: "/catalog", title: "Catalog", text: "Tables, columns, descriptions and PII tags that drive retrieval and policy.", icon: "db"},
  {href: "/eval", title: "Evaluation", text: "Golden-set accuracy, measured ablation and the CI regression gate.", icon: "flask"},
];
const STEPS: [string, string, IconName][] = [
  ["Ask", "Questions become plans — the model never touches data.", "search"],
  ["Validate", "SQL is parsed, allowlisted and compiled against certified metrics.", "check"],
  ["Govern", "Risk → policy → human approval → append-only audit.", "shield"],
  ["Answer", "Computed facts, verified claims, full provenance.", "spark"],
];
const PROOF: [string, string][] = [
  ["0.70 / 1.00", "execution / behavior accuracy, 100 golden cases"],
  ["+0.36", "measured semantic-layer contribution (ablation)"],
  ["73", "backend tests green, gates enforced"],
];

export default function Home() {
  return (<>
    <section className="nx-hero" aria-labelledby="hero-h">
      <div className="nx-hero-orb" aria-hidden="true" />
      <div className="nx-hero-grid">
        <div>
          <p className="nx-eyebrow"><Icon name="spark" size={14} /> Governed multi-agent data platform</p>
          <h1 id="hero-h">Governed answers<br />from your data.</h1>
          <p>NEXUS DataOS turns natural-language questions into validated SQL, charts and
            explanations — with provenance for every number and policy enforcement on every action.</p>
          <div className="nx-row">
            <a className="nx-btn" href="/ask">Ask a question <Icon name="arrow" size={16} /></a>
            <a className="nx-btn secondary" href="/about">How it works</a>
          </div>
          <dl className="nx-proof">
            {PROOF.map(([v, k]) => <div key={k}><dt>{v}</dt><dd>{k}</dd></div>)}
          </dl>
        </div>
        <div className="nx-hero-card" aria-hidden="true">
          <div className="nx-hero-card-inner">
            <div className="nx-hero-card-head"><Logo size={26} /><span>live run</span></div>
            <p className="nx-hero-q"><span className="nx-type">“What was revenue in September 2025?”</span></p>
            <ol>
              <li><i />plan <b>2ms</b></li>
              <li><i />sql · validate <b>1ms</b></li>
              <li><i />execute <b>5ms</b></li>
              <li><i />verify <b>1ms</b></li>
            </ol>
            <p className="nx-hero-a">Revenue is <strong>84548.45</strong></p>
          </div>
        </div>
      </div>
      <StatsStrip />
    </section>

    <h2>How it works</h2>
    <ol className="nx-flow" aria-label="How NEXUS works">
      {STEPS.map(([t, d, icon], i) => (
        <li key={t}>
          <span className="nx-flow-ic"><Icon name={icon} size={20} /></span>
          <div><strong>{i + 1} · {t}</strong><p className="nx-muted">{d}</p></div>
        </li>))}
    </ol>

    <h2 className="nx-mt">Start somewhere</h2>
    <div className="nx-grid nx-bento">
      {FLOWS.map((f) => (
        <Card key={f.href} lift>
          <span className="nx-card-ic"><Icon name={f.icon} size={20} /></span>
          <h3><a href={f.href} className="nx-card-link">{f.title}</a></h3>
          <p className="nx-muted">{f.text}</p>
          {f.tags && <div className="nx-chiprow" aria-label="Ask capabilities">
            {f.tags.map(t => <Badge key={t} value={t} />)}</div>}
        </Card>))}
    </div>
  </>);
}
