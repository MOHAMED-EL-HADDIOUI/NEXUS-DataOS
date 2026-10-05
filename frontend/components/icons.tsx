"use client";
// Single icon family (Lucide), one stroke, token sizes. Decorative by default.
import type { LucideProps } from "lucide-react";
import {
  Activity, AlertTriangle, ArrowRight, BarChart3, Bell, BookOpen, Boxes, CheckCircle2,
  ChevronDown, ChevronRight, ChevronUp, CircleDot, ClipboardList, Clock, Copy, Cpu, Database,
  FileJson, FileText, FlaskConical, Gauge, GitBranch, Globe, History, Info, Landmark,
  Layers, LineChart, ListFilter, Lock, Menu, Moon, Network, PieChart, Play, Plug,
  RefreshCw, Scale, Search, Send, Settings, ShieldCheck, Sparkles, SquareTerminal,
  Sun, Table2, Tags, Timer, Users, Wallet, Workflow, X, XCircle, Zap,
} from "lucide-react";

export type IconName = "activity" | "alert" | "arrow" | "bar" | "bell" | "book" | "boxes" |
  "check" | "chevD" | "chevR" | "chevU" | "dot" | "clipboard" | "clock" | "copy" | "cpu" | "db" |
  "fileJson" | "file" | "flask" | "gauge" | "branch" | "globe" | "history" | "info" |
  "landmark" | "layers" | "line" | "filter" | "lock" | "menu" | "moon" | "network" |
  "pie" | "play" | "plug" | "refresh" | "scale" | "search" | "send" | "settings" |
  "shield" | "spark" | "terminal" | "sun" | "table" | "tags" | "timer" | "users" |
  "wallet" | "workflow" | "x" | "xcircle" | "zap";

const MAP = {
  activity: Activity, alert: AlertTriangle, arrow: ArrowRight, bar: BarChart3, bell: Bell,
  book: BookOpen, boxes: Boxes, check: CheckCircle2, chevD: ChevronDown, chevR: ChevronRight,
  chevU: ChevronUp,
  dot: CircleDot, clipboard: ClipboardList, clock: Clock, copy: Copy, cpu: Cpu, db: Database,
  fileJson: FileJson, file: FileText, flask: FlaskConical, gauge: Gauge, branch: GitBranch,
  globe: Globe, history: History, info: Info, landmark: Landmark, layers: Layers, line: LineChart,
  filter: ListFilter, lock: Lock, menu: Menu, moon: Moon, network: Network, pie: PieChart,
  play: Play, plug: Plug, refresh: RefreshCw, scale: Scale, search: Search, send: Send,
  settings: Settings, shield: ShieldCheck, spark: Sparkles, terminal: SquareTerminal, sun: Sun,
  table: Table2, tags: Tags, timer: Timer, users: Users, wallet: Wallet, workflow: Workflow,
  x: X, xcircle: XCircle, zap: Zap,
};

export function Icon({name, size = 18, label, ...rest}: {
  name: IconName; size?: number; label?: string } & Omit<LucideProps, "size">) {
  const C = MAP[name];
  if (label) return <C size={size} strokeWidth={2} aria-label={label} role="img" {...rest} />;
  return <C size={size} strokeWidth={2} aria-hidden="true" focusable="false" {...rest} />;
}
