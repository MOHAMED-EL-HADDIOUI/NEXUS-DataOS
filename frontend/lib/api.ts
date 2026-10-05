// Typed API client (spec §25: generated from OpenAPI; this hand-written client
// mirrors GET /docs schemas until openapi-typescript generation runs in CI).
import type { ReactNode } from "react";
const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

function auth(): Record<string, string> {
  if (typeof localStorage === "undefined") return {};
  const t = localStorage.getItem("nexus_token");
  return t ? {Authorization: `Bearer ${t}`} : {};
}

export type RunStatus = "running" | "awaiting_clarification" | "awaiting_approval"
  | "succeeded" | "failed_safely" | "denied" | "cancelled";
export interface Fact { id: string; value: unknown; ref: { column: string } }
export interface Answer {
  narrative: string; columns: string[]; rows: ReactNode[][]; chart: unknown;
  reliability: string; reliability_reasons: string[]; warnings: string[];
  sql: string; facts: Fact[]; assumptions?: string[]; cache_hit?: boolean;
}
export interface RunDetail { run_id: string; status: RunStatus; question?: string;
  answer?: Answer; plan?: unknown; ambiguities?: {kind: string; question: string; options: string[]}[]; }
export interface TraceStep { node: string; latency_ms: number; [k: string]: unknown }
export interface Lineage { nodes: unknown[]; edges: unknown[]; sql?: string }
export interface Approval { id: string; run_id: string; requester: string; action: string;
  risk: string; artifact_hash: string; artifact_preview: string; decided: boolean; decision?: string | null }

async function j<T>(res: Response): Promise<T> {
  if (!res.ok) throw new Error(`${res.status} ${await res.text()}`);
  return res.json() as Promise<T>;
}
export const api = {
  ask: (question: string, init?: RequestInit) =>
    fetch(`${API}/ask`, {method: "POST", headers: {"Content-Type": "application/json", ...auth()},
      body: JSON.stringify({question}), ...init}).then(j<{run_id: string; status: RunStatus}>),
  run: (id: string) => fetch(`${API}/runs/${id}`).then(j<RunDetail>),
  trace: (id: string) => fetch(`${API}/runs/${id}/trace`).then(j<{steps: TraceStep[]}>),
  lineage: (id: string) => fetch(`${API}/runs/${id}/lineage`).then(j<Lineage>),
  clarify: (id: string, answers: Record<string, string>) =>
    fetch(`${API}/runs/${id}/clarify`, {method: "POST", headers: {"Content-Type": "application/json", ...auth()},
      body: JSON.stringify({answers})}).then(j<RunDetail>),
  approvals: () => fetch(`${API}/approvals`).then(j<{items: Approval[]}>),
  decide: (id: string, approve: boolean, comment = "") =>
    fetch(`${API}/approvals/${id}/decision`, {method: "POST", headers: {"Content-Type": "application/json", ...auth()},
      body: JSON.stringify({approve, comment})}).then(j<{id: string; decision: string}>),
  audit: () => fetch(`${API}/audit`).then(j<{items: unknown[]}>),
  catalog: () => fetch(`${API}/catalog/tables`).then(j<{tables: {name: string; columns: {name: string; type: string; pii?: string | null; desc?: string}[]}[]}>),
  compare: () => fetch(`${API}/eval/compare`).then(j<{runs: {file: string; execution_accuracy: number}[]}>),
  evalRun: (id: string) => fetch(`${API}/eval/runs/${encodeURIComponent(id)}`).then(j<{
    scores: {id: string; category: string; execution_accuracy: number | null; behavior_ok: boolean}[];} & Record<string, unknown>>),
};
