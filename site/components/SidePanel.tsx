// The side panel every page shares, laid out like an account summary: local's
// standing on the same real commits as its balance, then the figures around
// it. Every figure reads a claim in the engine's export. The price of privacy
// has no claim yet (audit R6), so it says it is a placeholder and never shows
// a figure. A toggle (PanelToggle) collapses it.
import type { Dict, Locale } from "@/content/copy";
import { blob, claim, num, pct, points } from "@/lib/data";
import { usdSmall } from "@/lib/format";
import { pagePath } from "@/lib/routes";

const REPORT = "docs/report/2026-10-local-coding-ai.md";

export function SidePanel({ t, locale, updated }: { t: Dict; locale: Locale; updated: string }) {
  const p = t.panel;
  const vs = claim("report_2026_11_laptop_vs_cloud");
  const n = num(vs, "pairs");
  const k = num(vs, "pair_resolved");
  const tiers = [
    { model: "Opus 5.5", c: vs },
    { model: "Sonnet 5.5", c: claim("report_2026_11_laptop_vs_sonnet55") },
    { model: "Haiku 5.5", c: claim("report_2026_11_laptop_vs_haiku55") },
  ];
  const research = pagePath(locale, "research");

  return (
    <aside id="side-panel" className="side" aria-label={p.title}>
      <div className="side__account">
        <p className="side__head">
          <span className="side__title">{p.title}</span>
          <span className="side__tag">{p.tag(n)}</span>
        </p>
        <p className="side__balance">{pct(k / n)}</p>
        <p className="side__sub">{p.resolved(k, n)}</p>
        <dl className="side__grid">
          <div>
            <dt>{p.breakeven}</dt>
            <dd>{pct(num(vs, "breakeven_rate"))}</dd>
          </div>
          <div>
            <dt>{p.gap}</dt>
            <dd className={points(num(vs, "gap")) > 0 ? "is-down" : undefined}>{p.lead(points(num(vs, "gap")))}</dd>
          </div>
          {tiers.map(({ model, c }) => (
            <div key={model}>
              <dt>{model}</dt>
              <dd>
                {pct(num(c, "versus_resolved") / n)}
                <span className="side__note">{p.perTask(usdSmall(num(c, "cloud_usd_per_task")))}</span>
              </dd>
            </div>
          ))}
          <div>
            <dt>{p.privacy}</dt>
            <dd className="is-pending">{p.pending}</dd>
          </div>
        </dl>
        <p className="side__updated">
          <time dateTime={updated}>{t.nav.updated(updated)}</time>
        </p>
      </div>
      <nav className="side__actions" aria-label={p.title}>
        <a className="chip" href={`${research}#log`}>{p.links.log}</a>
        <a className="chip" href={`${research}#map`}>{p.links.map}</a>
        <a className="chip" href={pagePath(locale, "engine")}>{t.nav.engine}</a>
        <a className="chip" href={pagePath(locale, "install")}>{t.nav.install}</a>
        <a className="chip" href={blob(REPORT)} target="_blank" rel="noreferrer">
          {p.links.report} <span aria-hidden>↗</span>
        </a>
        <a className="chip" href="/mahoraga/log.xml" type="application/atom+xml">{p.links.feed}</a>
      </nav>
    </aside>
  );
}
