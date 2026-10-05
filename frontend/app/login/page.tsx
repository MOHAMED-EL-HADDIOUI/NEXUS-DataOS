"use client";
import { useState } from "react";
import { Alert, Badge, Button, Card, Field, PageHeader, ToastHost, useToasts } from "../../components/ui";
import { Icon } from "../../components/icons";
import Logo from "../../components/Logo";
const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const USERS = ["admin@nexus.local", "engineer@nexus.local", "analyst@nexus.local", "viewer@nexus.local"];
const PW: Record<string, string> = {admin: "admin", engineer: "engineer", analyst: "analyst", viewer: "viewer"};
const ROLE_HINT: Record<string, string> = {
  admin: "Full access + approvals + PII.",
  engineer: "Pipelines, deploy, approvals.",
  analyst: "Ask, eval, pipelines.",
  viewer: "Ask read-only. PII is masked or denied.",
};
export default function P() {
  const [email, setEmail] = useState(USERS[2]);
  const [password, setPassword] = useState("analyst");
  const [info, setInfo] = useState("");
  const [ok, setOk] = useState<boolean | null>(null);
  const [busy, setBusy] = useState(false);
  const [push, toasts] = useToasts();
  const who = email.split("@")[0];
  async function login() {
    setOk(null); setBusy(true);
    try {
      const r = await fetch(`${API}/auth/login`, {method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({email, password})});
      if (!r.ok) { setInfo("Login failed — check the password."); setOk(false); return; }
      const j = await r.json();
      localStorage.setItem("nexus_token", j.access_token);
      localStorage.setItem("nexus_roles", JSON.stringify(j.roles));
      setInfo(`Logged in as ${email} — roles: ${j.roles.join(", ")}. Token is now sent on ask, approve and eval calls.`);
      setOk(true);
      push("ok", `Welcome, ${who}.`);
    } catch (e) { setInfo(String(e)); setOk(false); } finally { setBusy(false); }
  }
  function logout() {
    localStorage.removeItem("nexus_token"); localStorage.removeItem("nexus_roles");
    setInfo("Logged out — back to anonymous viewer."); setOk(null);
    push("info", "Logged out.");
  }
  return (<>
    <PageHeader title="Login" eyebrow="System" sub="Local users + JWT. Compare viewer (masked PII) against pii_reader flows." />
    <div style={{maxWidth: 520}}>
      <Card>
        <div className="nx-row" style={{justifyContent: "space-between"}}>
          <Logo size={36} />
          <Badge value={who} />
        </div>
        <p className="nx-muted"><Icon name="info" size={13} /> {ROLE_HINT[who] || ""}</p>
        <div className="nx-row" role="group" aria-label="Quick role select">
          {USERS.map(u => {
            const r = u.split("@")[0];
            const current = email === u;
            return <Button key={u} kind={current ? "primary" : "ghost"} size="sm"
              aria-pressed={current}
              onClick={() => { setEmail(u); setPassword(PW[r] || ""); }}>{r}</Button>;
          })}
        </div>
        <Field label="Email" htmlFor="login-email">
          <select id="login-email" className="nx-select" value={email}
            onChange={e => { setEmail(e.target.value); setPassword(PW[e.target.value.split("@")[0]] || ""); }}>
            {USERS.map(u => <option key={u} value={u}>{u}</option>)}
          </select>
        </Field>
        <div className="nx-mt">
        <Field label="Password" htmlFor="login-pw" hint="Demo passwords equal the role name.">
          <input id="login-pw" className="nx-input" type="password" value={password}
            autoComplete="current-password" onChange={e => setPassword(e.target.value)}
            onKeyDown={e => { if (e.key === "Enter") login(); }} />
        </Field>
        </div>
        <div className="nx-row nx-mt">
          <Button onClick={login} disabled={busy}><Icon name="lock" size={15} />{busy ? "Signing in…" : "Login"}</Button>
          <Button kind="secondary" onClick={logout}>Logout</Button>
        </div>
        {info && <div className="nx-mt"><Alert kind={ok === false ? "bad" : ok ? "ok" : "info"}>{info}</Alert></div>}
      </Card>
    </div>
    <ToastHost toasts={toasts} />
  </>);
}
