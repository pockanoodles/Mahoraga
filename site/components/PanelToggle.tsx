"use client";

// Collapses and restores the side panel. The choice is a per-visitor
// convenience, so it is kept in localStorage when the browser allows it, and
// the page works the same without it. PANEL_SCRIPT runs inline before the page
// paints, so a collapsed panel never flashes open; the button then reads the
// state from the attribute, and only a click writes it back.
import { useEffect, useState } from "react";

const KEY = "mahoraga.panel";

export const PANEL_SCRIPT = `try{localStorage.getItem("${KEY}")==="closed"&&document.querySelector(".portal").setAttribute("data-panel-closed","")}catch(e){}`;

export function PanelToggle({ collapse, expand }: { collapse: string; expand: string }) {
  const [closed, setClosed] = useState(false);

  useEffect(() => {
    setClosed(!!document.querySelector(".portal")?.hasAttribute("data-panel-closed"));
  }, []);

  const toggle = () => {
    const next = !closed;
    setClosed(next);
    document.querySelector(".portal")?.toggleAttribute("data-panel-closed", next);
    try {
      localStorage.setItem(KEY, next ? "closed" : "open");
    } catch {}
  };

  const label = closed ? expand : collapse;
  return (
    <button
      type="button"
      className="panel-toggle"
      aria-controls="side-panel"
      aria-expanded={!closed}
      aria-label={label}
      title={label}
      onClick={toggle}
    >
      <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden>
        <rect x="1.5" y="2.5" width="13" height="11" rx="2" fill="none" stroke="currentColor" strokeWidth="1.4" />
        <rect x="3" y="4" width="4" height="8" rx="0.8" fill="currentColor" />
      </svg>
    </button>
  );
}
