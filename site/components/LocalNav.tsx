"use client";

// The site's own bar: a white bar with the mark and name at the left and the
// three pages beside them, then the language, the repository and the one
// button at the right. On a phone the pages fold into a menu.
import { useEffect, useState } from "react";
import type { Dict } from "@/content/copy";
import { Mark } from "./Mark";

export type NavLink = { href: string; label: string; current: boolean };

// Every href comes resolved for the page and language being served.
export function LocalNav({
  t,
  repo,
  home,
  links,
  other,
  hero,
  cta,
}: {
  t: Pick<Dict["nav"], "github" | "label">;
  repo: string;
  home: string;
  links: NavLink[];
  other: { href: string; label: string; lang: string };
  hero: boolean;
  cta: { href: string; label: string };
}) {
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open]);

  return (
    <header className="lnav" data-open={open || undefined}>
      <div className="lnav__row">
        <a href={hero ? "#top" : home} className="lnav__brand" aria-label={hero ? `${t.label}, back to the top` : undefined}>
          <Mark size={22} />
          <span>Mahoraga</span>
        </a>
        <nav className="lnav__links" aria-label={t.label}>
          {links.map((l) => (
            <a key={l.href} href={l.href} aria-current={l.current ? "page" : undefined}>
              {l.label}
            </a>
          ))}
        </nav>
        <div className="lnav__end">
          <a className="lnav__lang" href={other.href} hrefLang={other.lang} lang={other.lang}>
            {other.label}
          </a>
          <a className="lnav__gh" href={repo} target="_blank" rel="noreferrer">
            {t.github} <span aria-hidden>↗</span>
          </a>
          <a className="lnav__cta" href={cta.href}>
            {cta.label}
          </a>
          <button
            type="button"
            className="lnav__toggle"
            aria-expanded={open}
            aria-controls="lnav-panel"
            aria-label={open ? "Close" : "Pages"}
            onClick={() => setOpen((o) => !o)}
          >
            <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" aria-hidden>
              {open ? <path d="M6 6l12 12M18 6L6 18" /> : <path d="M4 8h16M4 16h16" />}
            </svg>
          </button>
        </div>
      </div>
      {open && (
        <nav id="lnav-panel" className="lnav__panel" aria-label={t.label}>
          {links.map((l) => (
            <a key={l.href} href={l.href} aria-current={l.current ? "page" : undefined} onClick={() => setOpen(false)}>
              {l.label}
            </a>
          ))}
          <a href={repo} target="_blank" rel="noreferrer" onClick={() => setOpen(false)}>
            {t.github} ↗
          </a>
          <a href={other.href} hrefLang={other.lang} lang={other.lang}>
            {other.label}
          </a>
        </nav>
      )}
    </header>
  );
}
