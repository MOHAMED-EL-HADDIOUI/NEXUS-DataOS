"use client";
import { useEffect, useState } from "react";
export default function ThemeToggle() {
  const [theme, setTheme] = useState("light");
  useEffect(() => {
    const t = localStorage.getItem("nexus_theme") || "light";
    setTheme(t);
    document.documentElement.dataset.theme = t;
  }, []);
  function toggle() {
    const next = theme === "light" ? "dark" : "light";
    setTheme(next);
    document.documentElement.dataset.theme = next;
    localStorage.setItem("nexus_theme", next);
  }
  return (
    <button className="nx-btn ghost" style={{minHeight: 36, padding: "4px 12px"}} onClick={toggle}
      aria-label={theme === "light" ? "Switch to dark mode" : "Switch to light mode"}
      aria-pressed={theme === "dark"}>
      {theme === "light" ? "Dark" : "Light"}
    </button>
  );
}
