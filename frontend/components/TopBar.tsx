"use client";
import { useEffect, useState } from "react";
import Logo from "./Logo";
import ThemeToggle from "./ThemeToggle";
import CommandPalette, { useCommandPalette } from "./CommandPalette";
import { SidebarNav } from "./Sidebar";
import { Icon } from "./icons";

export default function TopBar() {
  const [palOpen, setPalOpen] = useCommandPalette();
  const [drawer, setDrawer] = useState(false);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setDrawer(false); };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, []);
  return (
    <>
      <header className="nx-topbar">
        <span className="nx-mobile-menu">
          <button className="nx-iconbtn" aria-label="Open navigation" aria-expanded={drawer}
            onClick={() => setDrawer(true)}><Icon name="menu" size={20} /></button>
        </span>
        <a className="nx-brand" href="/" aria-label="NEXUS DataOS home"><Logo size={30} /></a>
        <button className="nx-palette-trigger" onClick={() => setPalOpen(true)} aria-label="Open command palette">
          <Icon name="search" size={15} /><span>Search or command…</span><kbd>Ctrl K</kbd>
        </button>
        <ThemeToggle />
      </header>
      {drawer && (
        <div className="nx-drawer-scrim" onClick={e => { if (e.target === e.currentTarget) setDrawer(false); }}>
          <div className="nx-drawer" role="dialog" aria-modal="true" aria-label="Navigation">
            <div className="nx-row" style={{justifyContent: "space-between", marginBottom: 8}}>
              <Logo size={26} />
              <button className="nx-iconbtn" aria-label="Close navigation" onClick={() => setDrawer(false)}>
                <Icon name="x" size={20} /></button>
            </div>
            <SidebarNav onNavigate={() => setDrawer(false)} />
          </div>
        </div>
      )}
      <CommandPalette open={palOpen} onClose={() => setPalOpen(false)} />
    </>
  );
}
