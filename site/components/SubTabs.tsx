"use client";

// The tabs under the bar: the page's own sections. The one on screen is
// marked as the page scrolls, which IntersectionObservers decide.
import { useEffect, useRef, useState } from "react";

export function SubTabs({ tabs, label }: { tabs: { id: string; label: string }[]; label: string }) {
  const [current, setCurrent] = useState(tabs[0]?.id);
  // A clicked tab holds its mark while the page scrolls to it, so a short last
  // section or the footer arriving can't take it.
  const held = useRef(0);
  const mark = (id: string) => Date.now() > held.current && setCurrent(id);

  useEffect(() => {
    const els = tabs.map((t) => document.getElementById(t.id)).filter((e): e is HTMLElement => !!e);
    if (!els.length) return;
    const io = new IntersectionObserver(
      (entries) => {
        const on = entries.filter((e) => e.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top)[0];
        if (on) mark(on.target.id);
      },
      { rootMargin: "-140px 0px -60% 0px" },
    );
    els.forEach((e) => io.observe(e));
    // The last section may be too short to reach the band above, so the footer
    // coming into view marks it instead.
    const foot = document.querySelector(".foot");
    const end = new IntersectionObserver(([e]) => e.isIntersecting && mark(els[els.length - 1].id));
    if (foot) end.observe(foot);
    return () => {
      io.disconnect();
      end.disconnect();
    };
  }, [tabs]);

  return (
    <nav className="subtabs" aria-label={label}>
      {tabs.map((t) => (
        <a
          key={t.id}
          href={`#${t.id}`}
          aria-current={t.id === current ? "location" : undefined}
          onClick={() => {
            held.current = Date.now() + 1000;
            setCurrent(t.id);
          }}
        >
          {t.label}
        </a>
      ))}
    </nav>
  );
}
