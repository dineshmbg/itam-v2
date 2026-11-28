# ITAM portal front end - audit against the redesign brief (2026-11-28)

Audit only: nothing was changed. Checked against "ITAM portal frontend redesign: recommended Claude tool and copy-ready brief" and `DESIGN.md` (Field Register).
Method: read the code (routes, views, styles, server guards), counted states per view, and looked at key screens in a browser on a test copy of
the database (port 8431, background jobs off) at desktop and phone width. Verified facts are marked as such; anything not opened is marked "not checked".

## 1. What the portal is (verified)

| Item | Finding |
|---|---|
| Stack | Starlette (Python 3.14) API + vanilla JavaScript views (47 files, ~5,800 lines), bundled offline by esbuild (`node build.mjs`); no framework |
| Routes | 37 menu entries: 4 dashboards, 6 registers (assets, calls, inward, outward, OEM RMA, PM worklist), engineers, 6 PM pages, 3 reports, 7 monitoring pages, 9 control / data / administration pages, plus the record window and sign-in |
| Roles | ADMIN / USER groups with extras (team lead, parts access, read-only, extended access) and monitoring grants |
| Authorisation | **Server-side.** 140 API routes use the `read` / `write` wrappers (sign-in, group, CSRF header); the 5 upload routes outside them check the user themselves (verified: `check_upload`, `bulk_upload`, `docs_upload`, `match_file`); `/api/health` and `/api/mon/pulse` are public by design. The menu only hides; it is not the control. |
| Design system | `DESIGN.md` (Field Register): Archivo display + Atkinson Hyperlegible, petrol / signal yellow, hairlines, one easing; Proper Case rule (core/case.js, app/textcase.py) |

## 2. What already meets the brief (verified)

- Distinctive, product-specific look (not a template dashboard); colour used for status; status always has an icon and a word.
- Honest data on the newer pages: monitoring shows "no response", "no recent result", stale and missing figures as such, never as healthy or zero.
- Error states: 41 of 47 views show a readable error with "Try again" (`errorBlock`); list pages (activity log, change log) inherit it from `list-page.js`.
- Identifiers readable: Asset (CI), SR IDs, serials and IPs in a monospaced face; Proper Case elsewhere.
- Tables: sortable headers, filters (facets) with counts, column chooser, CSV export, grouping; wide tables scroll inside their box (verified: the page itself does not overflow on a 375 px phone).
- Destructive actions need confirmation (typed phrase for retention, confirmation dialogs elsewhere).
- Dialogs and the record window trap focus, close on Esc and return focus.

## 3. Gaps (most important first)

| # | Gap | Where | Why it matters (brief) | Fix |
|---|---|---|---|---|
| G1 | **Five style layers fight each other.** `field.css` (the new look) sits on top of `modern.css` (1,228 lines: 47 gradients, 18 bouncy easings, 13 looping animations, 26 heavy shadows), `swiss.css`, `app.css`, `components.css`. Each old rule must be overridden by hand; the shaded strip inside focused fields came back exactly this way. | All pages | "No gradients / glass / motion without meaning"; consistency | Fold what is still needed into `components.css` + `field.css` and stop loading `modern.css` and `swiss.css`. Biggest job; needs a screen-by-screen visual check. |
| G2 | **Page titles are oversized on working pages.** The display title (up to 54 px) and its sub-line take a large block above every register and admin page; long titles ("Preventive Maintenance", "Users And Security") crowd the toolbar. | Registers, PM, admin, reports | "Avoid oversized empty headers"; dense work first | Keep the big title on dashboards only; registers and admin pages get a compact title (about 32-36 px) with the toolbar on the same line. |
| G3 | **Toolbars wrap into two or three rows.** Assets register: 6 buttons wrap to two rows on desktop and three on a phone. | Registers, PM work orders, users | Efficient frequent work | One main action visible, the rest in a "More" menu; same pattern on every register. |
| G4 | **Two menu items called "Monitoring".** Dashboards > Monitoring (figures) and Monitoring > Monitoring (setup). | Menu | Clarity | Rename the setup page "Monitoring setup". |
| G5 | **Loading is silent on many admin pages.** Only 14 of 47 views show a loading line; the others stay blank until data arrives. | Admin, AMC, monitoring setup, users, email | "Make loading ... states clear" | Shared loading line in every view (one helper already exists: `loading()`). |
| G6 | **Live updates are not announced.** 24 views have no `aria-live` region; screen-reader users are not told when a save or refresh happened. | Registers, PM, dashboards | WCAG 2.2 | One shared status region in the shell for "Saved", "Updated" and errors. |
| G7 | **Freshness is not shown everywhere.** Calls dashboard shows its snapshot date; monitoring shows its fresh rule; the Assets dashboard, PM pages and Inventory match do not say how old the figures are. | Dashboards, inventory match (Trend Micro) | "Show freshness ... only when verifiable" | Show the data's own date (snapshot / upload date) under each page title where the API returns it; not checked yet which APIs do. |
| G8 | **Filter panel on phones.** The filter panel stacks above the table, so on a phone the records start far down the page. | Registers | Supported viewports | Collapse filters behind a "Filters (n)" button below 900 px. |
| G9 | **Edit forms show stored UPPER case.** Values typed back into forms appear in capitals (they are saved in capitals by rule). | Record window, dialogs | Consistency with the Proper Case rule | Show Proper Case in read-only fields; keep inputs as typed. Small. |

Not checked (needs more time or real use): keyboard-only walk-through of every page, the two-factor and forgot-password steps on the new sign-in, dark mode on every page,
screen-reader pass, Trend Micro (Inventory match) detailed views with real uploaded files.

## 4. Route-by-route plan (for your approval)

| Order | Routes | Work | Gaps |
|---|---|---|---|
| 1 | All | **Done 2026-11-28.** `modern.css` and `swiss.css` are no longer loaded (kept on disk). Their layout rules live on in `structure.css`, generated by `frontend/tools/make-structure-css.py` with every gradient, animation, blur, heavy shadow, hover lift, colour-per-card and forced capital removed; the few `swiss.css` rules still needed are in `structure-swiss.css`. Checked: assets/calls/PM/monitoring dashboards, assets and calls registers, record window (light and dark), monitoring inventory, phone width (no overflow). | G1 |
| 2 | Shell | **Done 2026-11-28.** Registers, admin and tool pages get a compact title on the toolbar line (dashboards keep the large one); one 2 px loading line under the header for any request slower than 300 ms (`core/api.js`); every toast is also read out through one permanent screen-reader region (errors urgently); "Monitoring setup" renamed in the menu, page and tab title. Checked in a browser. | G2, G4, G5, G6 |
| 3 | Registers (assets, calls, inward, outward, RMA, PM worklist, engineers) | **Done 2026-11-28.** Every register shows one toolbar line: "Show archived", a "More" menu (Assign engineer, Columns, Export CSV, Print barcode labels - each runs the same action as before) and the main action ("New …", "Record PM for listed assets"). Below 900 px the filter panel folds behind a "Filters" button so the records come first. "New OEM RMA" no longer lower-cased. Checked in a browser: all 7 registers at desktop, assets at 375 px (no overflow), menu by mouse and keyboard (arrows, Esc). | G3, G8 |
| 4 | Dashboards (assets, calls, engineers, PM, monitoring) and Inventory match | **Done 2026-11-28.** Found on checking: Assets, Calls and Engineers already showed the register's own snapshot date, and Inventory match already shows each report's date and warns when it is old. Added: PM shows the register snapshot date and the date of the latest completed PM; Monitoring shows the time of the newest fresh measurement (or "No fresh measurement") instead of the time the page was fetched. Checked in a browser on the test copy (no collector there, so only the "No fresh measurement" case was seen). | G7 |
| 5 | Record window, dialogs | **Done 2026-11-28.** Found on checking: the only locked boxes ever shown are identifiers (host name, serial, ONGC IDs), which keep their case anyway; the capitals were in the editable boxes. Free-text and note boxes (description, remarks, problem / part description, PM signed by …) now open in Proper Case; code fields the server marks upper-case, identifiers and pick lists stay as stored. A field counts as changed only if it differs from what the box showed, so opening and closing a form sends nothing; what is saved is still stored in capitals. WRTY and CCD added to the abbreviations. Checked in a browser: asset and call edit forms (Save stays disabled until something is typed). | G9 |
| 6 | Verification | **Done 2026-11-28** - results in section 5 below. | - |

## 5. Final verification (2026-11-28, step 6)

Done on the test copy of the database (port 8431, background jobs off), signed in as an administrator.

| Check | Result |
|---|---|
| Test suite | 1,223 passed, 1 skipped (full suite, before the two small fixes below; they touch only CSS and page titles) |
| Front-end build | Clean (`node build.mjs`, offline) |
| Every menu route (37) at 1440, 900 and 375 px | Each page loads with its title; no error block, no script error, no sideways page overflow at any width |
| Dark mode, all 37 routes at 1440 px | No light panel left over, no text below 3:1 contrast against its background (automatic check of every text element) |
| Keyboard, all 37 routes | Skip link present; real Tab presses show a 2 px focus ring; every focusable control on every page checked for a ring after keyboard use. **Found and fixed:** the column-resize handles on six registers showed only a thin coloured line - they now get the same ring |
| Menu labels vs page titles | **Found and fixed:** "AMC removals" (Reports) opened a page titled "Remove from AMC", the same name as the admin page; page and tab title now read "AMC removals" |

Not checked: a screen-reader pass; a non-administrator account (menus and locked fields differ for a User); two-factor and forgot-password
steps on the sign-in page; the contrast check covers text on solid backgrounds only (not text over images or charts); dark mode was swept at
desktop width only.

No route, API, permission, data or workflow changes are part of this plan; if a step turns out to need one, it stops and asks first (as the brief requires).
