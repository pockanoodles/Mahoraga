# Mahoraga brand

One look for the app (`frontend/`) and the landing page (kaitosoeno.com/mahoraga). The
tokens live in `tokens.css`; this file says why they are what they are, so a later change
can disagree with a reason instead of a hex.

## The idea

Mahoraga is an engine that keeps measuring what it costs to keep coding AI on your own
machines, and the landing page is its log. Each entry answers with a measurement and its
uncertainty, and the corrections and voided runs stay in the log next to the findings. The
page opens on the latest answer and the chart behind it, so a reader meets the result before
the method. The look follows from that: calm and exact, laid out like a brokerage client
portal since 2026-12-13 (see Colour). Spacing comes from ui-master Design 03 ("Studio"),
which is the spacing Kaito picked on 2026-10-12.

## Mark

An eight-spoke wheel. Mahoraga's wheel turns one notch each time it adapts, and the single
lit spoke is that notch. Files: `mark-dark.svg` (on dark), `mark-light.svg` (on light),
`mark-mono.svg` (`currentColor`, for inline use), `favicon.svg` (heavier strokes for 16px,
follows the OS theme).

- Keep the lit spoke at twelve o'clock. Rotating it is reserved for motion that means
  something (the verdict moving).
- Minimum size 16px. Clear space around it is half its width.
- Never add a container, a gradient, a shadow, or a second accent.
- The wordmark is live text: "Mahoraga" in Geist 600 at -0.02em, 8–10px from the mark.

## Colour

The look since 2026-12-13 is a brokerage client portal: the screen founders and investors
already read money on. It replaced the amber-on-black, Apple-like stage, because the page's
job is now a cost question ("the price of going local") and the portal is where that kind of
figure is read: a white page, a summary panel at the left, sections as cards with title rows,
and one big figure with its delta.

| Token | Light | Dark | Job |
|---|---|---|---|
| `--mh-stage` / `--mh-bg` | `#ffffff` | `#08090b` / `#0e1013` | Page, cards |
| `--mh-surface` | `#f5f6f8` | `#15181c` | Sidebar, grouped panels, hover |
| `--mh-raised` | `#ffffff` | `#1c2025` | Inputs, popovers |
| `--mh-line` / `-strong` | `#e2e4e8` / `#c8ccd2` | `#2a2e34` / `#3d424a` | Hairlines |
| `--mh-ink` | `#1d2025` (16.3:1) | `#f2f4f7` (17.3:1) | Text |
| `--mh-muted` | `#59606a` (6.4:1) | `#b3b8bf` (9.6:1) | Secondary text |
| `--mh-faint` | `#6b717a` (4.9:1) | `#8b919a` (6.0:1) | Tertiary text, labels |
| `--mh-accent` | `#1f62d6` (5.6:1) | `#5b9cff` (6.9:1) | What you can act on |
| `--mh-up` / `--mh-down` | `#117a36` / `#d42f37` | `#3fbf6a` / `#f2716a` | A figure's direction |
| `--mh-fill` | `#eef0f3` | `#23272d` | Tags, chart tracks |
| `--mh-danger` | `#d42f37` | `#f2716a` | Errors only |

Contrast is against `--mh-bg`, and every light text colour also clears 4.5:1 on
`--mh-surface`. **One accent, and it is blue**: links, buttons, the selected tab, keyboard
focus, the lit spoke, and the measured share of work local can take. **Red and green say
which side of its line a figure is on** (below the break-even, a cloud lead), as a
portfolio's day change does. They are never decoration, and nothing else is coloured.

## Type

Geist for everything that is read and Geist Mono for anything a machine prints (commands,
SHAs, model tags, tables of figures). Both are SIL OFL and self-hosted, so the app makes no
font request to anyone.

- Display: 500, set like a portal's figures rather than a poster: the question at 22–28px
  and the big figure at 40–52px, tracking -0.015em to -0.02em, leading 1.05–1.25.
- Body 15px at 400 with 1.5 leading. Labels 12–13px in sentence case, as a portal labels its fields.
- Figures are tabular wherever they line up in a column.

## Space and shape

Design 03's 4 → 128px ladder still sets the spacing. The shape follows the portal:

- Cards and buttons are square-cut at 3px (`--mh-radius-panel`, `--mh-radius-control`).
  Buttons are 40px high.
- Pills are kept for chips, the outlined shortcuts in the summary panel.
- A section is a white card whose heading is its title row, ruled off by a hairline.
- No shadows and no stage lighting. Depth comes from hairlines and the surface step.

The site's layout is a fixed white bar (64px) with the pages beside the name, a 300px
summary panel at the left that collapses, and a sticky row of the page's sections as tabs,
underlined in the accent. On a phone the page comes first and the summary follows it.

## Motion

One curve, `cubic-bezier(0.2, 0.8, 0.2, 1)`. UI feedback 160–240ms, entrances 700ms with a
12–16px rise, staggered 60–90ms in a series. Scroll-linked motion is CSS
(`animation-timeline`) behind `@supports`, never a scroll listener. Everything has a
reduced-motion state that shows the final frame.

Motion reveals a figure and never changes what it says. A figure opens on its finding, a
number changes only when the reader changes a setting, and it rolls to its new value. A
segmented control's thumb slides to the reader's choice.

## Voice

Plain, specific, and honest about uncertainty. Every number on a page comes from
`docs/site/site.json`, which the engine generates from committed data, and carries the
sentence that says what it means. The engine is allowed to say "you're not wasting money".
