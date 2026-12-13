// The research page, which is the landing page: where local stands now, the
// map of where it has caught up, one task in full, the setting that mattered,
// and the log of every result. Every
// measured number is read from the engine's export through lib/data.ts or
// content/log.ts, and a footnote or a source link names the artifact it came from.
import type { Dict, Locale } from "@/content/copy";
import { STANDING } from "@/content/log";
import { blob, cfg, claim, data, num, pct, points } from "@/lib/data";
import { pagePath } from "@/lib/routes";
import { Log } from "./Log";
import { MapTable } from "./MapTable";
import { Notes } from "./Notes";
import { Reveal } from "./Reveal";
import { SettingsGrid } from "./SettingsGrid";
import { Shell } from "./Shell";
import { Specimen } from "./Specimen";
import { Standing } from "./Standing";

export function Research({ t, locale }: { t: Dict; locale: Locale }) {
  const ja = locale === "ja";
  const run = claim(STANDING.note);
  const own = claim(STANDING.own.claim);
  const span = (d: string) => (ja ? d.replace(" to ", "〜") : d);
  const dates = cfg(run, "dates");
  const settings = data.settings;
  const solved = (key: string) => {
    const arm = settings.arms.find((a) => a.key === key);
    if (!arm) throw new Error(`site.json has no settings arm ${key}`);
    return arm.resolved;
  };
  // The settings lead names the Studio as the machine behind every square, so
  // an arm from anywhere else has to change the copy first.
  const elsewhere = settings.arms.filter((a) => !a.machine.startsWith("Mac Studio"));
  if (elsewhere.length) throw new Error(`the settings lead says a Mac Studio ran every arm, not ${elsewhere.map((a) => a.machine).join(", ")}`);
  // The bar the lead measures them against is the hero's break-even line.
  const be = num(claim(STANDING.breakeven), "breakeven_rate");
  const bar = pct(be);
  const price = STANDING.price;
  // The laptop's own rate, the setup the break-even bar is priced on.
  const rate = num(own, "rate");

  const notes = [
    t.notes.standing({
      dates: span(dates),
      machine: cfg(run, "machine"),
      agent: cfg(run, "agent"),
      artifact: run.artifact,
      own: {
        dates: span(cfg(own, "dates")),
        machine: cfg(own, "machine"),
        limit: ja ? cfg(own, "limit").replace(/^(\d+) minutes$/, "$1 分") : cfg(own, "limit"),
        artifact: own.artifact,
      },
    }),
    t.notes.verdict,
  ];

  return (
    <Shell t={t} locale={locale} page="research">
      {/* ── Hero: where local stands ── */}
      <section id="overview" className="hero" data-hero aria-labelledby="hero-title">
        {/* The question the research answers is the page's main text, and the
            current answer sits under it, dated, as a paper states its finding. */}
        <div className="hero__text">
          <div className="hero__question">
            <p className="hero__label">{t.hero.questionLabel}</p>
            <h1 id="hero-title" className="hero__ask">
              {t.hero.question}
            </h1>
          </div>
          <div className="hero__answer">
            <p className="hero__eyebrow">{t.hero.eyebrow}</p>
            <p className="hero__statement">{t.hero.statement({ rate: pct(rate), bar, saved: price })}</p>
          </div>
          <p className="hero__sub">{t.hero.sub}</p>
          {/* The price of privacy has no claim yet (audit R6), so the page marks
              the slot as a placeholder and never shows a figure for it. */}
          <p className="hero__pending">
            <span className="hero__label">{t.hero.privacyLabel}</span>
            <span>{t.hero.privacyPending}</span>
          </p>
        </div>
        <div className="hero__chart">
          {/* The laptop's own rate, large, as a balance reads over its chart,
              with its distance to the break-even bar under it. */}
          <div className="hero__value">
            <p className="hero__figure-label">{t.hero.figureLabel}</p>
            <p className="hero__figure">{pct(rate)}</p>
            <p className={points(be - rate) > 0 ? "hero__delta" : "hero__delta is-up"}>{t.hero.figure(points(be - rate), bar)}</p>
          </div>
          <Standing t={t.standing} locale={locale} refs={[t.notes.ref(1), t.notes.ref(2)]} />
        </div>
        <div className="hero__cta">
          <a href="#log" className="pill">
            {t.hero.cta}
          </a>
          <a href={pagePath(locale, "engine")} className="hero__more">
            {t.hero.more}
            <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
              <path d="M5 12h14M13 6l6 6-6 6" />
            </svg>
          </a>
        </div>
      </section>

      {/* ── The map: one row per kind of work ── */}
      <section id="map" className="band" aria-labelledby="map-title">
        <div className="band__body">
          <Reveal>
            <h2 id="map-title" className="h2 center">
              {t.map.title}
            </h2>
            <p className="lede center">{t.map.lead(points(num(claim("report_2026_11_laptop_vs_cloud"), "margin")))}</p>
          </Reveal>
          <Reveal delay={80}>
            <MapTable t={t.map} />
          </Reveal>
        </div>
      </section>

      {/* ── One task in full, once its run's rate is published ── */}
      {data.specimen && (
        <section id="task" className="band" aria-labelledby="task-title">
          <div className="band__body">
            <Reveal>
              <h2 id="task-title" className="h2 center">
                {t.specimen.title}
              </h2>
              <p className="lede center">{t.specimen.lead}</p>
            </Reveal>
            <Reveal delay={80}>
              <Specimen t={t.specimen} locale={locale} s={data.specimen} />
            </Reveal>
          </div>
        </section>
      )}

      {/* ── The setting that mattered ── */}
      <section id="settings" className="band" aria-labelledby="settings-title">
        <div className="band__body">
          <Reveal>
            <h2 id="settings-title" className="h2 center">
              {t.settings.title}
            </h2>
            <p className="lede center">
              {t.settings.lead({ k32: solved("32k"), k131: solved("131k"), k35: solved("35b"), n: settings.tasks.length, bar, price })}
            </p>
          </Reveal>
          <Reveal delay={80}>
            <SettingsGrid arms={settings.arms} tasks={settings.tasks} pairs={settings.pairs} locale={locale} />
          </Reveal>
          <p className="sgrid__advice center">{t.settings.advice}</p>
        </div>
      </section>

      {/* ── The log ── */}
      <section id="log" className="band" aria-labelledby="log-title">
        <div className="band__body">
          <Reveal>
            <h2 id="log-title" className="h2 center">
              {t.log.title}
            </h2>
            <p className="lede center">{t.log.lead}</p>
          </Reveal>
          <Log t={t.log} locale={locale} />
          <p className="small center after-grid">
            {t.log.ledger}{" "}
            <a className="textlink" href={blob("brain/state/findings.md")} target="_blank" rel="noreferrer">
              {t.log.ledgerLink} <span aria-hidden>↗</span>
            </a>
          </p>
          <p className="small center">
            <a className="textlink" href="/mahoraga/log.xml" type="application/atom+xml">
              {t.log.follow}
            </a>
          </p>
        </div>
      </section>

      <Notes t={t} notes={notes} />
    </Shell>
  );
}
