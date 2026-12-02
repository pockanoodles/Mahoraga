// The move between kaitosoeno.com/activity and this page. They are different
// apps on one origin, so it is a cross-document view transition: the row
// clicked on the activity index grows into this page (vt-surface), its name flies
// into the wordmark here (vt-name), and the site's menu pill holds still
// while its colour pours from the site's black into this page's (vt-menu).
// The names are the contract with personal-website
// (components/view-transitions.tsx there, and sigwald/site's twin of this).
// The new document styles the animation, so the way in is in this app's
// globals.css and the way back is in personal-website's.
//
// This script claims only the moves to and from the activity index. Every other
// page switch (the language switch, the menu to the site's other pages) is left
// to the pill's script, /site/menu.js, which runs it as the domain's plain page
// switch; it is loaded after this one, so this one gets the first say.
// `pagereveal` has to be listening before the first frame, so this is a plain
// inline script in <head>.
const script = `(() => {
  const html = document.documentElement;
  const activity = (url) => !!url && /^\\/(ja\\/)?activity\\/?$/.test(new URL(url, location.href).pathname);

  // Where a click is about to go, for browsers whose pageswap carries no
  // activation (no Navigation API). Through the composed path, since the
  // site's menu pill keeps its links in a shadow root, where e.target is the
  // pill itself by the time the click reaches the window.
  let clicked = null;
  addEventListener("click", (e) => {
    const a = e.composedPath().find((n) => n instanceof HTMLAnchorElement && n.hasAttribute("href"));
    clicked = a ? a.href : null;
  }, true);

  addEventListener("pageswap", (e) => {
    if (!e.viewTransition) return;
    if (!activity(e.activation?.entry?.url || clicked)) return;
    html.dataset.vt = "out";
  });

  addEventListener("pagereveal", (e) => {
    delete html.dataset.vt;
    if (!e.viewTransition) return;
    if (!activity(window.navigation?.activation?.from?.url || document.referrer)) return;
    html.dataset.vt = "in";
    e.viewTransition.finished.finally(() => delete html.dataset.vt);
  });
})();`;

export function ViewTransitionScript() {
  return <script dangerouslySetInnerHTML={{ __html: script }} />;
}

// What the activity index's row grows into: the page's own ground, behind
// everything, and indistinguishable from it once the transition is over.
export function ViewTransitionSurface() {
  return <div className="vt-surface" aria-hidden />;
}
