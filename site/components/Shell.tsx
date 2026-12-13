// What every page shares: the bar with its three pages, the footer and the
// site's own menu pill, <site-menu>, which kaitosoeno.com serves at
// /site/menu.js (loaded in the layouts). Each page passes its sections as children.
import type { Dict, Locale } from "@/content/copy";
import { UPDATED } from "@/content/log";
import { REPO_URL } from "@/lib/data";
import { PAGES, pagePath, type Page } from "@/lib/routes";
import { Footer } from "./Footer";
import { LocalNav } from "./LocalNav";
import { PANEL_SCRIPT, PanelToggle } from "./PanelToggle";
import { SidePanel } from "./SidePanel";
import { SubTabs } from "./SubTabs";

export function Shell({ t, locale, page, children }: { t: Dict; locale: Locale; page: Page; children: React.ReactNode }) {
  const { github, label, cta } = t.nav;
  const links = PAGES.map((p) => ({ href: pagePath(locale, p), label: t.nav[p], current: p === page }));
  const other =
    locale === "en"
      ? { href: pagePath("ja", page), label: "日本語", lang: "ja" }
      : { href: pagePath("en", page), label: "English", lang: "en" };

  return (
    <>
      <LocalNav
        t={{ github, label }}
        repo={REPO_URL}
        home={pagePath(locale, "research")}
        links={links}
        other={other}
        hero={page === "research"}
        cta={{ href: pagePath(locale, "install"), label: cta }}
      />
      {/* The portal: the shared side panel at the left, and the page's own
          tabs over its sections at the right. */}
      <div className="portal" suppressHydrationWarning>
        <SidePanel t={t} locale={locale} updated={UPDATED} />
        <div className="portal__main">
          <div className="portal__tabs">
            <PanelToggle collapse={t.panel.collapse} expand={t.panel.expand} />
            {page !== "privacy" && <SubTabs tabs={t.tabs[page]} label={t.nav[page]} />}
          </div>
          <main id="top">{children}</main>
        </div>
      </div>
      <script dangerouslySetInnerHTML={{ __html: PANEL_SCRIPT }} />
      <Footer t={t} locale={locale} page={page} />
      <site-menu lang={locale} />
    </>
  );
}
