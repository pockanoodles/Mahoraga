"use client";

// The tabs under the bar: the page's own sections. The one on screen is
// marked as the page scrolls, which an IntersectionObserver decides.
import { useEffect, useState } from "react";

export function SubTabs({ tabs, label }: { tabs: { id: string; label: string }[]; label: string }) {
  const [current, setCurrent] = useState(tabs[0]?.id);

  useEffect(() => {
    const els = tabs.map((t) => document.getElementById(t.id)).filter((e): e is HTMLElement => !!e);
    if (!els.length) return;
    const io = new IntersectionObserver(
      (entries) => {
        const on = entries.filter((e) => e.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top)[0];
        if (on) setCurrent(on.target.id);
      },
      { rootMargin: "-140px 0px -60% 0px" },
    );
    els.forEach((e) => io.observe(e));
    return () => io.disconnect();
  }, [tabs]);

  return (
    <nav className="subtabs" aria-label={label}>
      {tabs.map((t) => (
        <a key={t.id} href={`#${t.id}`} aria-current={t.id === current ? "location" : undefined}>
          {t.label}
        </a>
      ))}
    </nav>
  );
}
