# ITAM Portal design: "Field Register"

Approved by the user on 2026-11-28. Applies to everything in `portal/frontend/`. The CSS that carries it is
`portal/frontend/src/css/field.css` (loaded last by `main.css`). A static mock-up is in `samples/redesign-proposal/`.

## Subject

An IT asset register for ONGC Ankleshwar, used daily by engineers and administrators to find assets, log calls and run
preventive maintenance. The visual source is the oilfield's own vernacular: stamped equipment nameplates, an engineer's
ruled register, safety yellow used only where it matters. The work is dense data, so the design is calm everywhere except
the page title, which is the one bold element on each screen.

## Type

| Role | Face | Setting |
|---|---|---|
| Display (page titles, window titles, KPI figures, panel titles, brand) | Archivo, variable | `font-stretch` 112-125% (Expanded), weight 700-800, letter-spacing -0.015em (small) to -0.05em (largest) |
| Interface (everything else) | Atkinson Hyperlegible Next 400/500/600/700 | 14 px base, 0.01em tracking |
| Data (asset tags, serials, IPs, codes) | Fira Code | unchanged, slashed zero, tabular figures |

All three are vendored through npm (`@fontsource-variable/archivo`, `@fontsource/atkinson-hyperlegible-next`,
`@fontsource/fira-code`) and bundled by `node build.mjs`. Nothing is fetched at run time.

**Text case (the user's rule, 2026-11-28, replacing the old UPPER CASE rule):** everything on screen and in reports is shown in
**Proper Case**, except Asset (CI) and serial numbers, any word containing a digit (models, host names such as ROOM-3), codes with
underscores (location codes), abbreviations (CPU, SNMP, PM, AMC, ONGC, UPS ...) and e-mail addresses. Sentences (help text, messages)
stay in sentence case. Data is still **stored in UPPER case** (register tables and the monitoring inventory, by database trigger). The rule
lives in one place per side: `portal/frontend/src/js/core/case.js` (screen, charts) and `portal/app/textcase.py` (CSV, Excel, PDF).

**Dates (the user's rule, 2026-11-28):** every date on screen, in reports (CSV, Excel, PDF), e-mails and messages is **DD-MM-YYYY**
(07-10-2026), with the time after it where there is one (07-10-2026 14:05). Screen: `date()` / `when()` in `core/format.js`; server: the
`%d-%m-%Y` format strings and Excel's `DD-MM-YYYY` cell format in `app/export.py`. The importer reads DD-MM-YYYY as well as ISO, so an
exported file can be imported back. Month-only labels ("Oct 2026") and the date pickers (the browser's own) are not dates in this sense.

**Controls:** every button is the "Show archived" pill (fully rounded, 32 px, medium weight); the page's main action keeps its petrol
fill, icon-only buttons are round. Every checkbox has one look (square, fine edge, petrol fill with a white tick when checked); every
dropdown opens the portal's own list (`ui/dropdown.js`).

## Colour

| Token | Light | Dark | Use |
|---|---|---|---|
| Ground `--c-bg` | `#EEF0EF` | `#0E151B` | page background (cool grey, not cream) |
| Surface `--c-surface` | `#FFFFFF` | `#141D24` | panels, tables, windows |
| Ink `--c-text` | `#14202B` | `#E6ECEE` | text, and the rule under page and window titles |
| Petrol `--c-accent` | `#0B5D63` | `#6CC5C8` | links, primary buttons, bars, focus ring, selected state |
| Signal `--c-cta` | `#F2B705` (ink text) | same | the single main action on a page, the current menu item marker. Nowhere else. |
| Hairline `--c-border` / strong | `#D3D8D9` / `#8A969C` | `#26333C` / `#5F6F78` | dividers / control edges |

Status colours (ok `#17663A`, warn `#8A5600`, bad `#B3261E`, lighter in dark) always come with an icon and a text label.
Contrast (WCAG 2.2 AA): ink on ground about 14:1, secondary text `#4A5864` on ground 6.4:1, petrol on white 7.5:1,
ink on signal yellow 8.9:1, control edges at least 3:1 in both themes.

## Layout

- **Shell:** plain white header with a hairline, a menu bar under it (approved by the user on 2026-12-20, replacing the
  left rail; the current menu has bold ink text over a 3 px signal-yellow line, the current item the same mark on its left, no filled
  pill), a hairline footer. All dashboards sit under Dashboard. At 900 px and below the same menus open as a list from the side. No coloured header bar, no gradients.
- **Page title block:** asymmetric. The title sits large on the left (up to 54 px), its sub-line under it (max 64ch), page
  tools on the right aligned to the baseline. A full-width 1 px ink rule closes the block.
- **KPI figures:** one ruled strip, cells divided by hairlines, the first figure is the headline (up to 76 px). Not tiles,
  not a hue per tile. Tone (bad/warn/ok) colours the label and its icon only.
- **Panels:** flat white sheets with a hairline edge and a 4 px radius, titles in the display face. No coloured top strips,
  no shadows, no hover lift.
- **Tables:** 1 px ink rule under the header row, hairlines between rows, petrol tint and a 3 px petrol edge on hover.
- **Windows (drawers, dialogs):** hairline frame and one soft drop for depth, an ink rule under the title.
- **Space:** pages use the full screen on every monitor (the user's rule, 2026-12-20, replacing the 1680 px limit, the wide margins and the
  40% empty-ground rule): no width limit, one side margin of 12 to 20 px (`--gutter`) shared by header, menu bar, page and footer.
  16-28 px between blocks. Registers and the Report builder fill the window height, and their tables scroll.
- Left-aligned everywhere. Centred only on the sign-in card.

## Motion

One easing for everything: `cubic-bezier(0.16, 1, 0.3, 1)` (`--ease`), 240 ms for state changes.
One orchestrated moment per page load: the title block and KPI figures rise 10 px and fade in, and bars grow from the
left. Drawers slide in 24 px and dialogs rise when opened. Nothing else animates on its own: no pops, pulses, staggered
rows or looping motion. `prefers-reduced-motion` turns all of it off.

## Do not

Purple or neon gradients, glassmorphism or backdrop blur, rows of identical icon cards, Inter/Roboto/system-default type,
heavy drop shadows, bouncy (overshooting) easing, a colour per tile or per menu group, decorative dots and eyebrows.

## Kept from before

Carbon icons, the ITAM layered-register logo (same mark, redrawn in ink/petrol/teal/yellow, also `favicon.svg`), the
footer and brand without a personal name, light/dark/automatic themes, visible focus rings, 44 px touch targets.
