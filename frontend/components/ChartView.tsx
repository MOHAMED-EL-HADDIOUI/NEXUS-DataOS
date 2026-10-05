"use client";
import { BarChart, Bar, LineChart, Line, PieChart, Pie, Cell, ScatterChart, Scatter,
  XAxis, YAxis, Tooltip, CartesianGrid, ResponsiveContainer } from "recharts";

// Theme-safe fixed palette (readable on light + dark); series never hue-only
// (direct labels + table fallback per chart a11y guidance).
export interface ChartSpec { type: string; x: string; y: string; group_by?: string | null; title?: string | null }
const BLUE = "#3b82f6", GREEN = "#16a34a", GRID = "#94a3b8";
const SLICES = ["#3b82f6", "#16a34a", "#d97706", "#7c3aed", "#dc2626"];
const TIP = {backgroundColor: "var(--color-card)", border: "1px solid var(--color-border)", borderRadius: 8};

export default function ChartView({spec, columns, rows}: {spec: ChartSpec; columns: string[]; rows: unknown[][]}) {
  const xi = columns.indexOf(spec.x), yi = columns.indexOf(spec.y);
  if (xi < 0 || yi < 0 || rows.length === 0)
    return <p className="nx-muted">No plottable data — see table.</p>;
  const data = rows.map(r => ({x: String(r[xi]), y: Number(r[yi]) || 0}));
  const title = spec.title || `${spec.y} by ${spec.x}`;
  const table = (
    <details className="nx-mt"><summary className="nx-muted">Data table + summary</summary>
      <p className="nx-muted">{data.length} points, {spec.type} chart.
        Max {spec.y}: {Math.max(...data.map(d => d.y))}.</p>
      <div className="nx-tablewrap"><table className="nx-table">
        <thead><tr><th scope="col">{spec.x}</th><th scope="col">{spec.y}</th></tr></thead>
        <tbody>{data.map((d, i) => <tr key={i}><td>{d.x}</td><td className="num">{d.y}</td></tr>)}</tbody>
      </table></div>
    </details>
  );
  const body = spec.type === "line" ? (
    <ResponsiveContainer width="100%" height={260}>
      <LineChart data={data} role="img" aria-label={title}>
        <CartesianGrid strokeDasharray="3 3" stroke={GRID} /><XAxis dataKey="x" /><YAxis /><Tooltip contentStyle={TIP} />
        <Line type="monotone" dataKey="y" name={spec.y} stroke={BLUE} strokeWidth={2} dot={false} />
      </LineChart>
    </ResponsiveContainer>
  ) : spec.type === "pie" ? (
    <ResponsiveContainer width="100%" height={260}>
      <PieChart role="img" aria-label={title}>
        <Pie data={data} dataKey="y" nameKey="x" label>
          {data.map((_, i) => <Cell key={i} fill={SLICES[i % SLICES.length]} />)}
        </Pie><Tooltip contentStyle={TIP} />
      </PieChart>
    </ResponsiveContainer>
  ) : spec.type === "scatter" ? (
    <ResponsiveContainer width="100%" height={260}>
      <ScatterChart role="img" aria-label={title}>
        <CartesianGrid stroke={GRID} /><XAxis dataKey="x" /><YAxis dataKey="y" /><Tooltip contentStyle={TIP} />
        <Scatter data={data} name={spec.y} fill={GREEN} />
      </ScatterChart>
    </ResponsiveContainer>
  ) : (
    <ResponsiveContainer width="100%" height={260}>
      <BarChart data={data} role="img" aria-label={title}>
        <CartesianGrid strokeDasharray="3 3" stroke={GRID} /><XAxis dataKey="x" /><YAxis /><Tooltip contentStyle={TIP} />
        <Bar dataKey="y" name={spec.y} fill={BLUE} radius={[4, 4, 0, 0]} />
      </BarChart>
    </ResponsiveContainer>
  );
  return <figure style={{margin: "16px 0"}}><figcaption><strong>{title}</strong></figcaption>{body}{table}</figure>;
}
