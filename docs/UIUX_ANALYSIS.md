# Operational Console — UI/UX Analysis and Redesign Record

| Field | Value |
|---|---|
| Scope | The React operational console in `src/` (11 screens + login shell) |
| Audience | Coastal scientists, GIS analysts, duty operators, administrators |
| Constraint set | Never imply accuracy or liveness the data cannot support |
| Verified on | 2026-12-11, Chromium in-app browser against a live API on `127.0.0.1:5173` |
| Build state | `tsc --noEmit` exit 0; `npm run build` success; 0 console errors across all screens |

This document records what was wrong, what was changed, and why. It is an engineering
record, not a marketing description. Where something is still limited, it says so.

---

## 1. What the interface has to communicate

The console is not a dashboard for a demo. It sits on top of a scientific instrument with
four uncomfortable truths baked into it:

1. **One good observation is not a trend.** Change assessment needs two or more usable
   scenes for the same site and otherwise abstains.
2. **A readable scene is not a successful comparison.** `READ_SUCCESS` and
   `COMPARISON_SUCCESS` are different events with different evidence.
3. **"Nothing new" is the normal state.** Satellite revisit is 5–16 days; the honest answer
   is usually `NO NEW SUITABLE OBSERVATION AVAILABLE`.
4. **Reliability is a screening category, not a probability.** It is derived from
   observable quality indicators, not calibrated accuracy.

A conventional admin dashboard — big green numbers, rising trend lines, a live ticker —
would actively mislead here. The design goal was therefore **legibility of state**, not
visual excitement: an operator should be able to answer "what did we get, how good is it,
and what are we not allowed to conclude?" in one screen.

---

## 2. Findings in the inherited interface

The console inherited from the R-engine era was assessed against Nielsen's ten heuristics
plus the project's own honesty rules. The material problems:

| # | Finding | Severity | Consequence |
|---|---|---|---|
| 1 | Six different card/table/button treatments across pages | High | Users had to re-learn the layout on every screen |
| 2 | Colour used decoratively, not semantically | High | A warning and a healthy value could look equally "green/blue" |
| 3 | Status strings rendered raw (`COMPLETED_WITH_WARNINGS`, `REQUIRES_REVIEW`) | Medium | Enum names read as machine output, not language |
| 4 | Empty and error states were blank space | High | "No observation" was indistinguishable from "page broken" |
| 5 | Tables overflowed horizontally with no affordance | High | The transect and job tables were unreadable below ~1200 px |
| 6 | Forms had no inline validation or result surface | Medium | Submitting a change analysis gave no visible explanation of abstention |
| 7 | Numbers lacked tabular alignment | Medium | Coordinates, metres and percentages were hard to compare |
| 8 | Destructive and non-destructive actions shared styling | Medium | Retry and cancel were visually adjacent and identical |
| 9 | No persistent location scope indicator | Medium | A user could read S1 numbers while believing they were global |
| 10 | Typography: three competing families, no display/body separation | Low | Headings and body had the same weight and voice |
| 11 | Mobile navigation was a dead end | High | Sidebar was fixed width on small screens |
| 12 | The word "live" appeared in copy | High | Implied continuous measurement the system does not perform |

On top of the heuristic findings, several **honesty** defects were corrected in copy, because
a polished interface makes a misleading claim *more* convincing, not less:

- "Live monitoring" → event-driven wording, with the revisit interval stated.
- "Accuracy" → inter-sensor consistency, with the abstention path described.
- Raw enum output → human labels that keep the machine state visible underneath
  (via `title` attributes and monospace chips).

---

## 3. Design direction

**One token layer, one component vocabulary, four page archetypes.**

### 3.1 Tokens

All visual constants live in `src/index.css`. Nothing in a page hard-codes a hex colour,
shadow or radius except intentional dark sidebar / map-overlay contexts.

| Group | Tokens | Intent |
|---|---|---|
| Ink | `--ink` `--text` `--muted` `--faint` | Four-step text hierarchy on white and canvas |
| Surface | `--surface` `--canvas` `--line` `--line-strong` | Hairline separation, no heavy borders |
| Signal | `--sea` `--sea-dark` `--sea-tint` | The single brand accent: teal, used for action and selection only |
| Status | `--ok` `--warn` `--danger` `--info` (+ `-tint`) | Semantic only; never decorative |
| Elevation | `--shadow-xs/sm/md` `--ring` | Low-contrast depth, teal focus ring |
| Type | `Plus Jakarta Sans` display · `DM Sans` body · `JetBrains Mono` data | Scientific data is monospaced and tabular |
| Geometry | `--radius-card: 14px` `--radius-control: 9px` | Quietly rounded, not playful |

The palette is drawn from the subject: deep navy ink, sea-teal signal, warm neutral canvas.
Status colours are deliberately desaturated so a warning reads as *information*, not alarm.

### 3.2 Components

`ss-card`, `ss-card-raised`, `ss-card-interactive`, `ss-inset`, `ss-btn` (+
`primary`/`secondary`/`ghost`/`danger`), `ss-icon-btn`, `ss-chip` (+ `ok`/`warn`/`danger`/
`info`/`neutral`), `ss-input`/`ss-select`/`ss-textarea`, `ss-table`, `ss-empty`,
`ss-skeleton`, `ss-eyebrow`, `ss-nav-item`/`ss-nav-group`, `ss-enter`.

Each component is a pure class, not a JS abstraction. That keeps the JSX readable and lets
a page compose layout with Tailwind utilities while inheriting all visual decisions.

### 3.3 Page archetypes

| Archetype | Screens | Pattern |
|---|---|---|
| **Overview** | Dashboard | KPI strip → primary observation card → two-column evidence panels |
| **Workbench** | Map, Shorelines, Comparison, Reliability, Change | Sticky filter bar → data surface (table/map) → detail drawer or inline result |
| **Queue** | Processing Centre, Satellite Catalogue | Toolbar + filter row → dense table → selected-row detail |
| **Admin** | Study Areas, Reports, Administration | Sectioned forms/tables with explicit scope and confirmation |

Consistency here is not cosmetic. Once a user learns that the filter bar is always at the
top of the content column and the detail panel is always to the right (or below on narrow
screens), every screen becomes predictable.

---

## 4. Screen-by-screen decisions

| Screen | Primary question it answers | Key redesign decision |
|---|---|---|
| **Login** | Can I get in, and do I trust this system? | Split-panel brand + form; research status and honesty disclaimer stated *before* credentials, not after |
| **Dashboard** | What is the current evidence state? | KPI strip, then one dominant "latest eligible observation" card, then reliability / change / job panels. Duplicate recent-change rows collapsed by site + period + conclusion |
| **Coastal Map** | Where are the sites and what was measured? | Leaflet with rounded container, explicit site selector, cursor coordinate badge, verified baselines and transects only |
| **Study Areas** | Which AOIs are registered and valid? | Table with AOI validation state and lifecycle actions; create/edit in a scoped panel |
| **Satellite Catalogue** | What did the real catalogues return? | STAC search form, then discovered scenes with provider, cloud, eligibility and rejection reason |
| **Processing Centre** | What is running, what finished, what failed? | Job table with progress and status chips; selected job expands to the 24-stage record; retry/cancel are icon buttons separated by intent |
| **Shorelines** | Which transects crossed directly vs bridged? | Direct and bridged counted separately; `gap_m` shown as data, never merged into a single "shoreline" number |
| **Cross-Sensor** | Did a comparison actually succeed? | Three distinct surfaces: attempted, successful, failed/thin — never collapsed |
| **Reliability** | Why is this assessment flagged? | Assessment table plus explanation codes rendered as readable labels with raw code retained in `title` |
| **Shoreline Change** | Is there a defensible conclusion? | Form → result panel that renders the abstention explicitly (`INSUFFICIENT_TEMPORAL_OBSERVATIONS`, `NO DEFENSIBLE CHANGE CONCLUSION`) |
| **Reports & Exports** | What can I take away, and is it intact? | Scope selector, eight formats, checksum shown, auth requirement stated |
| **Administration** | Is the runtime healthy? | Health cards (DB, workers, scheduler, providers), config, users, audit log in one scrollable admin column |

Two cross-cutting decisions:

- **The abstention is styled as a first-class result**, not an error. It uses an information
  chip, not a red one. A system that says "I cannot conclude" is working correctly.
- **Every table states its own scope.** Site, sensor and date range are repeated in the
  table header area rather than relying on a global filter the user might have forgotten.

---

## 5. Interaction and accessibility

| Concern | Implementation |
|---|---|
| Focus visibility | Global `:focus-visible` teal ring (`--ring`), never removed |
| Keyboard path | Sidebar is a list of real buttons; drawer has explicit open/close labels |
| Colour contrast | Body text `#16232f` on `#ffffff` and `#5a6b7c` on white both clear 4.5:1; chips pair tint + dark text |
| Non-colour status | Status is always a word (`OK`, `REQUIRES REVIEW`), never colour alone |
| Data alignment | `font-variant-numeric: tabular-nums` on `.num` and all mono cells |
| Motion | One 260 ms fade-up on mount; no looping animation except the loading shimmer |
| Responsive | Sidebar collapses to a drawer below `lg`; tables scroll inside their card; grids step 1 → 2 → 3 columns |
| Empty/error | `ss-empty` and `ss-skeleton` every data surface; API failure surfaces a named message |
| Density | Base 14 px, 11–12 px for tabular metadata; targets are 32 px minimum |

Known limits, stated honestly:

- The login brand column is hidden below 1024 px. That is a deliberate responsive choice,
  not a bug; the form remains fully usable and the brand is present in the top bar after auth.
- The map is a single Leaflet view without clustering. With 7 sites that is correct; at
  hundreds of sites it would need clustering.
- The console has not been tested with a screen reader end to end. Landmarks, labels and
  focus order were reviewed manually, but no automated a11y audit (axe/Lighthouse) was run.

---

## 6. Evidence

- **Type and build**: `npx tsc --noEmit` → exit 0; `npm run build` → exit 0.
- **Runtime**: FastAPI on `127.0.0.1:8001`, Vite on `127.0.0.1:5173`.
- **Sweep**: authenticated session, navigated all 10 sidebar destinations plus login and the
  dashboard. **Zero console errors** on every screen.
- **Live data**: every screen read the real API with a bearer token. Counts and identifiers
  matched the database (7 study areas, 134 transect observations, 1 completed job).
- **Responsive**: sidebar drawer opened and closed correctly at a 1000 px viewport; content
  column reflowed without horizontal overflow (`document.scrollWidth ≤ innerWidth`).
- **Copy audit**: no occurrence of "live measurement", "accurate", or "real-time accuracy"
  remains in the operational UI.

Nothing here is a mock, screenshot or seeded fixture. That is the point: the visual polish
is layered over the same evidence the API returns.

---

## 7. What was intentionally not done

| Idea | Why not |
|---|---|
| Chart library for trends | There are not enough operational observations to plot a trend; a chart would imply one |
| Sparklines on KPIs | Same reason — would manufacture a signal |
| Dark mode | The map and data tables are tuned for daylight readability; no requirement, and a half-tested theme is worse than none |
| Global command palette | Eleven screens do not justify the interaction cost |
| Toast for every fetch | The notification stack is reserved for operator actions (trigger, retry, export), not background reads |
| Replacing Leaflet | It is stable, small, and the tile/geo layers already work |

The design is deliberately conservative. In an instrument console, restraint is a feature:
the loudest thing on screen should be the evidence.
