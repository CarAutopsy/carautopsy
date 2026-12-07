# OPERATION FRONTLINE II — Design handover (for Claude / Antigravity)

Audience: the visual-system lane. This sprint delivered functional repair only, by explicit
work-order constraint ("Do not attempt a final aesthetic redesign"). Nothing below blocks a
visual pass; it records what exists and where the hooks are.

## Current functional surface (branch `fix/frontline-ii-web-runtime`)

- **Homepage `/`** — hero with headline "Find the true cost of owning any car.", primary
  search form (`action="/catalogue"`, `name="q"`), manufacturer grid from the live engine
  (`/facets`), "Calculation-ready vehicles" grid from `/coverage` `accepted_ids` resolved to
  details, concise evidence notice. Explicit warning states when the engine is unreachable.
- **Catalogue `/catalogue`** — search + make/model/year/powertrain/body-style filters
  (all deep-linkable, URL-synced), inventory-status card with three separated populations
  (calculation-ready configurations / canonical catalogue variants / research families —
  never merged), accepted-first card grid, full table with per-record status labels
  (Calculation-ready / Research only / Quarantined), 24-per-page pagination with history
  support, compare selection capped at six and restricted to calculation-ready records.
- **Vehicle detail `/vehicles/[id]`** — full specification sections; missing fields render as
  "Unavailable" (never fabricated); TCO actions (Calculate / Compare / Report) render only
  when `adapter.accepted` is true; restricted records show a restricted-record notice and no
  raw internal data.
- **Compare `/compare`** — engine TCO numbers only for accepted records; research-only and
  restricted rows are listed without numbers.
- **Calculators** — personal (engine scenario + finance), business (engine scenario +
  user VAT/tax assumptions), fleet (multi-select engine scenarios). Variant lists come from
  the authoritative calculation-ready set; requested-but-ineligible variants are refused
  with an explicit notice.
- **Legacy removal** — `src/lib/site.ts` (`loadSiteData`, `DATA_NOTICE`) and
  `src/components/CompareView.tsx` (duplicated TS math) were deleted; they had zero importers.
  The gated published-artifact explorer (`/explorer`) was left untouched.

## Visual-system notes and constraints

- Existing design language: dark neutral surfaces, mint/emerald accents, `notice` /
  `notice warning` callouts, `card`, `vehicle-card`, `manufacturer-card`, `data-table`,
  `metric-grid` primitives in `globals.css`. Keep those class names or migrate consciously.
- Brand assets in `public/brand/` (squircle logos). Header brand mark is 44px; no hero logo
  duplication exists after this sprint — do not reintroduce an oversized second logo.
- Photography: `vehicle-card-photo` blocks and detail pages intentionally show
  "Photo pending rights clearance" placeholders. PRs #301/#302 staged 95 media files but the
  rights review is pending — wire real photos only after owner approval, and never use a
  photo from a different generation as exact-configuration evidence.
- Honesty constraints are part of the design, not legalese: missing data reads "UNKNOWN"/
  "Unavailable", research records are visually separated, quarantined records are labelled,
  and every calculator result carries user-assumption framing. Preserve these affordances in
  any redesign.
- Diagnostics (engine version, catalog revision, rejected-variant field tables) live on
  `/diagnostics` and `/dashboard`, not on the consumer homepage; keep it that way.

## Suggested next visual steps (owner-gated)

1. Typography/spacing pass on the homepage hero and catalogue filter grid.
2. Status-pill treatment for Calculation-ready / Research only / Quarantined.
3. Skeleton or shimmer states for catalogue loading (currently a text line).
4. Mobile menu polish (current `details`-based menu is functional but plain).
