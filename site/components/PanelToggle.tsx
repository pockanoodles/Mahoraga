"use client";

// Collapses and restores the side panel. The choice is a per-visitor
// convenience, so it is kept in localStorage when the browser allows it, and
// the page works the same without it.
import { useEffect, useState } from "react";

const KEY = "mahoraga.panel";

export function PanelToggle({ collapse, expand }: { collapse: string; expand: string }) {
  const [closed, setClosed] = useState(false);

  useEffect(() => {
    try {
      if (localStorage.getItem(KEY) === "closed") setClosed(true);
    } catch {}
  }, []);

  useEffect(() => {
    document.querySelector(".portal")?.toggleAttribute("data-panel-closed", closed);
    try {
      localStorage.setItem(KEY, closed ? "closed" : "open");
    } catch {}
  }, [closed]);

  const label = closed ? expand : collapse;
  return (
    <button
      type="button"
      className="panel-toggle"
      aria-controls="side-panel"
      aria-expanded={!closed}
      aria-label={label}
      title={label}
      onClick={() => setClosed((c) => !c)}
    >
      <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden>
        <rect x="1.5" y="2.5" width="13" height="11" rx="2" fill="none" stroke="currentColor" strokeWidth="1.4" />
        <rect x="3" y="4" width="4" height="8" rx="0.8" fill="currentColor" />
      </svg>
    </button>
  );
}
