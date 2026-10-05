"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Icon, type IconName } from "./icons";

export interface NavItem { href: string; label: string; icon: IconName }
export interface NavSection { head: string; items: NavItem[] }

export const SECTIONS: NavSection[] = [
  {head: "Ask", items: [{href: "/ask", label: "Ask", icon: "search"}]},
  {head: "Operate", items: [
    {href: "/pipelines", label: "Pipelines", icon: "workflow"},
    {href: "/connections", label: "Connections", icon: "plug"},
    {href: "/catalog", label: "Catalog", icon: "db"},
    {href: "/semantic", label: "Semantic", icon: "book"},
  ]},
  {head: "Govern", items: [
    {href: "/approvals", label: "Approvals", icon: "shield"},
    {href: "/audit", label: "Audit", icon: "clipboard"},
  ]},
  {head: "Observe", items: [
    {href: "/dashboard", label: "Dashboard", icon: "gauge"},
    {href: "/eval", label: "Evaluation", icon: "flask"},
  ]},
  {head: "System", items: [
    {href: "/about", label: "About", icon: "info"},
    {href: "/login", label: "Login", icon: "lock"},
  ]},
];

export function SidebarNav({onNavigate}: {onNavigate?: () => void}) {
  const path = usePathname();
  return (
    <nav aria-label="Primary">
      {SECTIONS.map(s => (
        <div key={s.head}>
          <h4>{s.head}</h4>
          {s.items.map(it => (
            <Link key={it.href} href={it.href}
              aria-current={path === it.href ? "page" : undefined}
              onClick={onNavigate}>
              <Icon name={it.icon} size={17} />{it.label}
            </Link>
          ))}
        </div>
      ))}
    </nav>
  );
}

export function Sidebar() {
  return (
    <aside className="nx-side">
      <SidebarNav />
      <div className="nx-side-foot">
        <a href="http://localhost:8000/docs"><Icon name="terminal" size={14} />API docs</a>
        <a href="/eval"><Icon name="flask" size={14} />Regression gate</a>
      </div>
    </aside>
  );
}
