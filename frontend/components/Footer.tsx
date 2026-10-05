import Logo from "./Logo";
const COLS: {head: string; links: [string, string][]}[] = [
  {head: "Product", links: [["Ask", "/ask"], ["Pipelines", "/pipelines"], ["Catalog", "/catalog"], ["Semantic", "/semantic"]]},
  {head: "Governance", links: [["Approvals", "/approvals"], ["Audit", "/audit"], ["Connections", "/connections"]]},
  {head: "Platform", links: [["Dashboard", "/dashboard"], ["Evaluation", "/eval"], ["About", "/about"], ["Login", "/login"]]},
];
export default function Footer() {
  return (
    <footer className="nx-footer">
      <div className="nx-footer-grid">
        <div>
          <Logo size={30} />
          <p className="nx-muted" style={{marginTop: 8}}>Governed answers from your data.</p>
          <p className="nx-muted">Every answer traceable. Every action governed.</p>
        </div>
        {COLS.map(c => (
          <nav key={c.head} aria-label={`Footer — ${c.head}`}>
            <strong>{c.head}</strong>
            <ul>
              {c.links.map(([label, href]) => <li key={href}>
                <a href={href}>{label}</a></li>)}
            </ul>
          </nav>
        ))}
      </div>
      <div className="nx-footer-base nx-muted">
        <small>NEXUS DataOS · working title · MIT · <a href="http://localhost:8000/docs">API docs</a></small>
      </div>
    </footer>
  );
}
