# ROSETTA R-IDENTITY-001 — Complete Normative Engineering Specification (Proposed)

- **Document ID:** `ROSETTA-R-IDENTITY-001-SPEC`
- **Status:** `PROPOSED / IMPLEMENTATION HOLD` (awaits explicit owner approval and independent reviews)
- **Original Condensed Draft:** [`docs/operations/rosetta-r-identity-001-review.md`](rosetta-r-identity-001-review.md) (`c3212018ab3ef31013e0ffab62025174d1826610`) — preserved verbatim without modification
- **Audit History:** Round I, Round II, and Round III findings on PR #414 remain preserved in PR comments
- **Authorization:** Documentation-only revision; **no schema migration, database modification, registry population, or production code change is authorized by this document**

---

## 1. Document Control & Pinned Immutable Baseline

All counts, schema mappings, worked examples, and acceptance conditions in this specification are pinned to the following immutable repository commits and SHA-256 artifact digests:

| Artifact | Branch / Path | Exact SHA / SHA-256 |
|---|---|---|
| `ORIGINAL_PROPOSAL_HEAD` | `docs/rosetta-identity-standard-owner-review` (PR #414) | `c3212018ab3ef31013e0ffab62025174d1826610` |
| `MAIN_HEAD` | `main` | `f2f086764042f7982311209d612f047a09fdb2e5` |
| `LIVE_LEDGER_HEAD` | `feat/first-drive-web-restoration` (PR #362) | `7c14354b3898280df3a802df5f80b19634fec7a7` |
| `INVENTORY_SHA256` | `data/inventory/carautopsy.db` (`scripts/shadow_verify.py:77`) | `d817af3e66794ad6f93280f3b53ce8eb9efef9bc3f0be58beed8ae46660e2431` |
| `CONSOLIDATED_INVENTORY_JSON_SHA256` | `data/inventory/consolidated_vehicle_inventory.json` | `fa21c052f41dc5cb6920718cc3d085e6b9b44a9ceb55cd134d907373f1218470` |
| `ROSETTA_CSV_SHA256` | `data/master/rosetta_cars.csv` | `4a8a2ee525eaa8d51f8c7987c85a02812a6ec92487e653be1c3d9ed8e31ba7a8` |
| `READINESS_MATRIX_SHA256` | `data/inventory/tco_readiness_matrix.json` | `41ed3c20a1673ee6241985c8bff9028ccf4d6e07218391e8987c6bfea98b3bb3` |

### Non-Negotiable Owner Policy Constraints
1. Pre-2025-only configurations remain excluded from automatic new-car pricing unless the owner explicitly approves an exception.
2. Discontinued configurations remain in ROSETTA (`lifecycle_status` / market lifecycle preserves history; rows are never deleted).
3. Historical OEM prices are preserved as historical observations (`historical_oem_prices`), never current used-car valuations or current new-car prefills.
4. Dealer stock / observed / promotional / financing-linked prices are never promoted to unconditional manufacturer list prices.
5. Austrian (`AT`), German (`DE`), and Italian (`IT`) market prices remain strictly independent; foreign BDP references (`foreign_bdp_references`) are isolated from local `list_cash` offers and strict local coverage denominators.
6. Existing permanent identifiers (`476` active + `6` retired `ca_id`s) are never destructively regenerated or overwritten.
7. Publication firewall: no `restricted` or `LOCAL_ONLY` artifact/source data may enter public exports (`scripts/build_canonical_index.py:29-30`).
8. Zero autonomous entity merging: `merged_from` legacy IDs are historical observations requiring verification and explicit owner approval.

---

## 2. Existing Schema Mapping

| Proposed Concept / Table | Existing Column / Field | Existing Table / File | Compatible | Required Change (Gate B/C) | Risk |
|---|---|---|---|---|---|
| Permanent `ca_id` registry | `ca_id`, `seq`, `origin` | `ca_issuance` (`db/migrations/0002_index_v2_1.sql:1-23`), `<master>.issuance`, `rosetta_master_load.py:129-131` | Partial | Commit `data/master/ca_id_registry.jsonl`; stop SHA-256 re-derivation on rename; grandfather 482 issued ROSETTA IDs; unify `shadow_pack` (`ca.tmp.*`) and `index_db.mint()` (`ca.v2.*`). | **HIGH** |
| Legacy alias table | `merged_from` / `merged_from_json` | `consolidated_vehicle_inventory.json`, `configurations` (`carautopsy.db`) | Partial | Add `config_id_aliases` SQLite table + `data/master/config_id_aliases.jsonl` with 7-class verification enum; populate via owner-reviewed manifest only. | **MEDIUM** |
| Non-unique readable slug | `make_slug`, `model_slug`, `generation_slug`, `variant_slug` | `vehicle_config` (`db/carautopsy_index_v2.sql`, `rosetta_master_load.py:479-481`) | Partial | Add nullable non-unique `canonical_display_slug` (`make.model.generation.body_style.version.drivetrain.powertrain`); never enforce `UNIQUE` on 7-segment slug; preserve UTF-8 display labels. | **LOW** |
| Body style projection | `body_style` | `configurations.body_style` (`carautopsy.db`, 83/476 BEVs); `vehicle_config.body_style` (`carautopsy_index_v2.sql`) | Yes (unprojected) | Add `body_style` to `rosetta_cars.csv` `HEADER` and `rosetta_master_load.py:_insert_row` (`NULL` when unknown); normalize 9 BEV spellings to controlled enum. | **LOW** |
| Model-year applicability | `model_year`, `model_year_from`, `model_year_to` | `configurations` (`carautopsy.db`), `rosetta_cars.csv`; `vehicle_config.prod_from` (`NULL`) | No (overloaded) | Create `vehicle_model_year_applicability` supporting fractional codes (`MY2027.75`) and discontinuous ranges; stop populating/zeroing `prod_from` from `model_year`. | **MEDIUM** |
| Factory production span | `prod_from`, `prod_to`, `prod_span_status` | `production_interval` (`0002_index_v2_1.sql:86-120`) | Yes (unused) | Populate `production_interval` ONLY from evidenced factory start/end dates; never infer from `model_year`. | **MEDIUM** |
| Commercial trim identity | `commercial_id`, `family_key`, `trim_label` | `commercial_versions`, `commercial_aliases`, `commercial_technical_links` (`0002_index_v2_1.sql:123-151`) | Partial | Fix `UNIQUE (commercial_id, ca_id, market, effective_from)` NULL gap using `COALESCE(effective_from, '')`; populate commercial versions and bind local prices. | **MEDIUM** |
| Local OEM price offers | `market_observations`, `market_offer` | `carautopsy.db`, `carautopsy_master.sqlite3` (`0002_index_v2_1.sql:160-175`) | No | Separate into `local_oem_price_offers` (requires `commercial_id NOT NULL`, never BDP), `historical_oem_prices`, `dealer_and_promotional_observations`. | **HIGH** |
| Foreign BDP reference | `price_basis='bdp'`, `source_market` | `configurations.market_observations`, `rosetta_cars.csv`, `shadow_gateway.py`, `bdp.ts` | No (leaks) | Isolate into `foreign_bdp_references` (10 mandatory attributes); forbid entry into `local_oem_price_offers` / `list_cash` / strict AT coverage; propagate end-to-end into TCO receipts. | **HIGH** |
| Customer UI assumption | `confirmed_fields`, `inputs.gross_price_eur` | `shadow_gateway.py:335-385`, `apps/web/src/app/page.tsx:141-144` | Partial | Create `customer_price_assumptions` / receipt schema preserving `origin_class` (`foreign_reference_bdp` vs `customer_assumption`) even when user ticks acknowledgement checkbox. | **HIGH** |
| Per-market lifecycle | `market_status`, `section` | `configurations.market_status`, `rosetta_cars.csv`, `rosetta_master_load.py:207-209` | No | Replace 3-status denylist `section_for()` with `market_lifecycle_status` (`AT`/`DE`/`IT` independent, 7-state enum + dated evidence). | **HIGH** |
| External national IDs | `identifier_observations`, `vehicle_identifiers` | `carautopsy.db` (0 rows), `carautopsy_master.sqlite3` (`0002_index_v2_1.sql:132-155`) | Yes | Preserve leading-zero strings; enforce 50% stratified peer check before `mapping_status='accepted'`. | **LOW** |

---

## 3. Proposed Logical Model (10-Layer Separation & Cardinalities)

CarAutopsy ROSETTA separates vehicle identity into ten distinct domain concepts rather than collapsing them into a single slug or row:

```
Manufacturer (1) ──< (N) Model Family (1) ──< (N) Generation (1) ──< (N) Technical Revision
                                                                              │
   ┌──────────────────────────────────────────────────────────────────────────┘
   ▼ (1:N, scoped by body_style + homologation + hardware)
Technical Configuration [ca_id]  (M) ◄── commercial_technical_links ──► (N) Commercial Version [commercial_id]
   │                                                                              │
   ├── (1:N) vehicle_model_year_applicability (MY2025, MY2027.75, gaps)           ├── (1:N) Equipment Trim / Order Code
   ├── (1:N) production_interval (factory start/end, discontinuous)               ├── (1:N) commercial_aliases (AT/DE/IT locale)
   ├── (M:N) vehicle_identifiers (WVTA/TVV, AT NatCode, DE HSN/TSN, CH)           └── (1:N) local_oem_price_offers (AT/DE/IT)
   ├── (1:N) source_assertions (statutory weight, power, WLTP, battery)                 └── (0..1) foreign_bdp_references
   └── (1:N) Individual Vehicle [ISO 3779 VIN] (runtime/lookup only; never a catalogue PK)
```

### Role of the 7-Segment Slug
- Proposed grammar: `make.model.generation.body_style.version.drivetrain.powertrain` (lowercase ASCII `[a-z0-9-]`, dot-separated; segment `null` if unknown).
- **Normative Rule:** Stored ONLY as `canonical_display_slug` (nullable, **non-unique**). Never used as primary key, foreign key, merge key, or unique constraint, because vehicles with identical 7-segment slugs frequently differ in usable battery capacity, continuous 30-min power, peak power, OEM order code, or EU TVV homologation.

---

## 4. Permanent Identity Registry & Issuance Architecture (Task 2)

### 4.1 Complete Inventory of Recoverable Identifiers (`7c14354b` + Git History)

| Identity Pool | Count | Format / Location | Permanent or Ephemeral |
|---|---|---|---|
| Active ROSETTA BEV `ca_id`s | `476` | `ca.<12-hex>` (`SHA-256(config_id)[:12]`) in `data/master/rosetta_cars.csv` | **Permanent (grandfathered)** |
| Dropped / retired ROSETTA `ca_id`s recovered from git history (`15` commits of `rosetta_cars.csv`) | `6` | `ca.499da7107400` (Toyota Yaris Cross HEV), `ca.83c978e3b4bf` (Dacia Sandero ICE), `ca.945813c1971a` (KGM Actyon HEV), `ca.cf2bde99a30c` (Dacia Duster MHEV), `ca.e4f0b9493216` (XPeng L03 EREV), `ca.fa921c1d222a` (Skoda Enyaq 85 dup) | **Permanent (retired — must NEVER be reused)** |
| Unissued non-BEV inventory configurations | `1,287` | `1,763 - 476` in `data/inventory/carautopsy.db` / JSON | **Unissued (not yet in ROSETTA master)** |
| Legacy `merged_from` configuration IDs | `283` | `243` BEV + `40` non-BEV strings across `226` inventory configs | **Legacy strings (mapped via `config_id_aliases`)** |
| TCO scenario references | `20` + `11` | `20` in `ev_tco_scenarios_expanded.json`; `10` targets + `1` fallback in `scripts/build_r_int_009_artifacts.py:90-106` (keyed by `config_id`) | **External pinned scenario keys** |
| Shadow-mode temporary IDs | `1..476` (`69` leaked) | Ephemeral `ca.000000000001..ca.{N:012d}` minted per build by `scripts/shadow_pack.py:159`; `69` leaked into committed `docs/shadow/repair_queue.json` (`ca.000000000001..ca.000000000069`) | **Temporary workspace IDs (must isolate to `ca.tmp.*`)** |
| Existing aliases | `283` + `12` | `0` rows in master SQLite; `283` `merged_from` strings in JSON; `12` family maps in `scripts/first100_alias_reconciler.py` | **Unverified consolidation observations** |
| Committed `ca_issuance` records | `0` | `carautopsy_master.sqlite3` & `.issuance` sidecar are git-ignored; rebuilt locally by `rosetta_master_load.py` | **Uncommitted (defect fixed by `ca_id_registry.jsonl`)** |

### 4.2 Namespace Overlap & Collision Analysis
1. **Strict Subset Overlap:** The existing sequential format `ca.{seq:012d}` (`^ca\.[0-9]{12}$`, `scripts/index_db.py:314`) is a **proper subset** of the 12-hex SHA-256 format `^ca\.[0-9a-f]{12}$` (`scripts/rosetta_master_load.py:131`).
2. **Empirical Overlap Proof:** Checking all `1,763` inventory hashes and `283` legacy hashes yields **`3` inventory `config_id`s whose `SHA-256[:12]` contains digits only** (matching `^ca\.[0-9]{12}$`):
   - Active ROSETTA BEV: **`ca.321542090461`** (`xpeng.g6.oct-2026-facelift.awd-performance.bev`)
   - Non-BEV inventory: `ca.271958559920` (`porsche.911.gt3...`) and `ca.925147824797` (`toyota.proace.city...`)
3. **Pairwise Collision Check (`7c14354b`):** Zero pairwise collisions exist among the `2,046` current+legacy `SHA-256[:12]` hashes or between the `482` ROSETTA IDs and the `476` shadow sequential IDs (`ca.000000000001..476`), EXCEPT future sequential IDs can collide with random decimal-only SHA prefixes unless namespaces are separated or guarded.

### 4.3 One Authoritative Issuance Mechanism
1. **Temporary Workspace Namespace (`shadow_pack.py`):** Ephemeral builds MUST use `ca.tmp.{seq:012d}` (`CHECK` blocked from `ca_issuance` and production exports).
2. **Permanent Issuance (`index_db.mint()`):** Sole authoritative issuer for all permanent `ca_id`s.
   - **Recommended Format (`ca.v2.<12-dec>`):** All new permanent issuances after cutover use `ca.v2.{seq:012d}`, making collisions with grandfathered `ca.<12-hex>` mathematically impossible (`0` overlap).
   - **Grandfathered & Reserved Registry (`data/master/ca_id_registry.jsonl`):** Committed append-only JSONL preserving all `476` active + `6` retired `ca.<12-hex>` IDs (`origin='grandfathered_sha256_prefix'`), plus reserving all `283` legacy `merged_from` hashes and `69` leaked `docs/shadow/repair_queue.json` IDs (`origin='reserved_legacy_do_not_reuse'`).
3. **Concurrency, Atomicity, Recovery & Deterministic Rebuild:**
   - **Locks:** `index_db._locked()` (`ops` exclusive + `use` shared/exclusive sidecar SQLite locks).
   - **Sequence Reservation & Crash Recovery:** Before `BEGIN IMMEDIATE` insert into `ca_issuance`, append `seq\n` to `<master>.issuance` and call `os.fsync()`. If crash occurs after log fsync and before DB commit, next `mint()` burns `seq` (`origin='burned'`) via `_burn_through()` so an issued or failed sequence number is **never reused**.
   - **Atomic Registry Write:** Registry JSONL updates write to `<path>.tmp`, `fsync()`, and atomically `os.replace()`.
   - **Deterministic Rebuild:** `rosetta_master_load.py` must load `ca_id_registry.jsonl` first (`grandfathered` + `retired` + `burned` + `minted`), verify `high_water`, reject any `ca_id` collision in `build_rows()` before touching CSV/SQLite, and never derive a new `ca_id` when a `config_id` matches an approved alias or registry entry.

---

## 5. Complete Proposed SQLite DDL (Normative Target Schema)

All migrations remain additive/non-destructive (`ON DELETE RESTRICT`, `PRAGMA foreign_keys = ON`). Triggers enforce immutability of issued IDs, lifecycle states, and evidence bindings.

```sql
PRAGMA foreign_keys = ON;

-- 1. Authoritative Permanent Identity Registry (replaces hash derivation)
CREATE TABLE ca_issuance (
  seq                INTEGER PRIMARY KEY CHECK (seq >= 1),
  ca_id              TEXT NOT NULL UNIQUE
                     CHECK (ca_id GLOB 'ca.[0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]'
                         OR ca_id GLOB 'ca.v2.[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]'),
  origin             TEXT NOT NULL CHECK (origin IN (
                       'minted', 'burned', 'backfill',
                       'grandfathered_sha256_prefix', 'retired_historical',
                       'reserved_legacy_do_not_reuse'
                     )),
  initial_config_id  TEXT,
  issued_utc         TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

CREATE TRIGGER trg_ca_issuance_no_update BEFORE UPDATE ON ca_issuance
BEGIN SELECT RAISE(ABORT, 'ca_issuance is strictly append-only'); END;
CREATE TRIGGER trg_ca_issuance_no_delete BEFORE DELETE ON ca_issuance
BEGIN SELECT RAISE(ABORT, 'ca_issuance is strictly append-only'); END;

-- 2. Technical Configuration Identity (strictly technical specs; non-unique 7-segment display slug)
CREATE TABLE vehicle_config (
  ca_id                            TEXT PRIMARY KEY REFERENCES ca_issuance(ca_id) ON DELETE RESTRICT,
  lifecycle_status                 TEXT NOT NULL DEFAULT 'active'
                                   CHECK (lifecycle_status IN ('active','retired','superseded')),
  superseded_by                    TEXT REFERENCES vehicle_config(ca_id) ON DELETE RESTRICT,
  retired_utc                      TEXT,
  make                             TEXT NOT NULL CHECK (make <> ''),
  make_slug                        TEXT NOT NULL CHECK (make_slug <> '' AND make_slug NOT GLOB '*[^a-z0-9-]*'),
  model                            TEXT NOT NULL CHECK (model <> ''),
  model_slug                       TEXT NOT NULL CHECK (model_slug <> '' AND model_slug NOT GLOB '*[^a-z0-9-]*'),
  generation_id                    INTEGER REFERENCES generations(generation_id) ON DELETE RESTRICT,
  generation                       TEXT CHECK (generation IS NULL OR generation <> ''),
  generation_slug                  TEXT CHECK (generation_slug IS NULL OR (generation_slug <> '' AND generation_slug NOT GLOB '*[^a-z0-9-]*')),
  technical_revision_code          TEXT,
  homologation_version             TEXT,
  body_style                       TEXT CHECK (body_style IS NULL OR body_style IN (
                                     'hatchback','sedan','liftback','estate','suv','suv_coupe',
                                     'crossover','coupe','cabriolet','mpv','van','pickup'
                                   )),
  powertrain                       TEXT NOT NULL CHECK (powertrain IN (
                                     'BEV','PHEV','HEV','MHEV','EREV','ICE_PETROL','ICE_DIESEL','FCEV'
                                   )),
  drivetrain                       TEXT CHECK (drivetrain IS NULL OR drivetrain IN ('RWD','FWD','AWD')),
  vehicle_class                    TEXT NOT NULL DEFAULT 'M1' CHECK (vehicle_class IN ('M1','N1','L7e','unknown')),
  canonical_display_slug           TEXT CHECK (canonical_display_slug IS NULL OR canonical_display_slug GLOB '*.*.*.*.*.*.*'),
  legacy_config_id                 TEXT UNIQUE,
  battery_usable_wh                INTEGER CHECK (battery_usable_wh IS NULL OR battery_usable_wh > 0),
  battery_gross_wh                 INTEGER CHECK (battery_gross_wh IS NULL OR battery_gross_wh > 0),
  electric_motor_continuous_power_w INTEGER CHECK (electric_motor_continuous_power_w IS NULL OR electric_motor_continuous_power_w > 0),
  electric_motor_peak_power_w      INTEGER CHECK (electric_motor_peak_power_w IS NULL OR electric_motor_peak_power_w > 0),
  own_weight_kg                    INTEGER CHECK (own_weight_kg IS NULL OR own_weight_kg > 0),
  own_weight_basis                 TEXT CHECK (own_weight_basis IS NULL OR own_weight_basis IN ('at_eigengewicht','eu_mro','manufacturer_curb')),
  max_permissible_mass_kg          INTEGER CHECK (max_permissible_mass_kg IS NULL OR max_permissible_mass_kg > 0),
  wltp_wh_km                       REAL CHECK (wltp_wh_km IS NULL OR wltp_wh_km > 0),
  record_status                    TEXT NOT NULL DEFAULT 'research'
                                   CHECK (record_status IN ('research','engine_accepted','published')),
  CHECK (lifecycle_status <> 'retired' OR superseded_by IS NULL),
  CHECK (lifecycle_status <> 'superseded' OR (superseded_by IS NOT NULL AND superseded_by <> ca_id)),
  CHECK (lifecycle_status = 'active' OR retired_utc IS NOT NULL)
);

CREATE INDEX idx_vc_display_slug ON vehicle_config (canonical_display_slug);
CREATE TRIGGER trg_vc_ca_immutable BEFORE UPDATE OF ca_id ON vehicle_config
WHEN NEW.ca_id IS NOT OLD.ca_id
BEGIN SELECT RAISE(ABORT, 'ca_id is permanently immutable'); END;
CREATE TRIGGER trg_vc_no_delete BEFORE DELETE ON vehicle_config
BEGIN SELECT RAISE(ABORT, 'vehicle_config rows are never deleted; retire or supersede'); END;

-- 3. Discontinuous Model-Year Applicability (Task 7 — strictly distinct from production_interval)
CREATE TABLE vehicle_model_year_applicability (
  my_id          INTEGER PRIMARY KEY,
  ca_id          TEXT NOT NULL REFERENCES vehicle_config(ca_id) ON DELETE RESTRICT,
  model_year_code TEXT NOT NULL CHECK (model_year_code GLOB 'MY[0-9][0-9][0-9][0-9]*'),
  model_year_num INTEGER NOT NULL CHECK (model_year_num BETWEEN 1990 AND 2099),
  fractional_tag TEXT CHECK (fractional_tag IS NULL OR fractional_tag GLOB '.[0-9][0-9]'),
  market         TEXT CHECK (market IS NULL OR market IN ('AT','DE','IT','EU')),
  source_ref     TEXT NOT NULL CHECK (source_ref <> ''),
  UNIQUE (ca_id, model_year_code, COALESCE(market, 'ALL'))
);

-- 4. Factory Production Intervals (Task 7 — NEVER populated from model_year)
CREATE TABLE production_interval (
  interval_id    INTEGER PRIMARY KEY,
  ca_id          TEXT NOT NULL REFERENCES vehicle_config(ca_id) ON DELETE RESTRICT,
  from_state     TEXT NOT NULL CHECK (from_state IN ('closed','unknown')),
  from_value     TEXT,
  from_precision TEXT CHECK (from_precision IN ('day','month','year')),
  to_state       TEXT NOT NULL CHECK (to_state IN ('closed','open_confirmed','unknown')),
  to_value       TEXT,
  to_precision   TEXT CHECK (to_precision IN ('day','month','year')),
  observed_at    TEXT CHECK (observed_at IS NULL OR date(observed_at) IS observed_at),
  evidence_ref   TEXT NOT NULL CHECK (evidence_ref <> ''),
  rights_status  TEXT NOT NULL DEFAULT 'unknown'
                 CHECK (rights_status IN ('open','attribution','research_only','restricted','unknown')),
  CHECK ((from_state = 'closed') = (from_value IS NOT NULL)),
  CHECK ((to_state = 'closed') = (to_value IS NOT NULL)),
  CHECK ((from_value IS NULL) = (from_precision IS NULL)),
  CHECK ((to_value IS NULL) = (to_precision IS NULL))
);

-- 5. Legacy Identifier & Alias Registry (Task 3 — read-only unless owner-approved exact duplicate)
CREATE TABLE config_id_aliases (
  legacy_config_id    TEXT PRIMARY KEY CHECK (legacy_config_id <> ''),
  legacy_ca_id        TEXT REFERENCES ca_issuance(ca_id) ON DELETE RESTRICT,
  surviving_ca_id     TEXT REFERENCES vehicle_config(ca_id) ON DELETE RESTRICT,
  relationship        TEXT NOT NULL CHECK (relationship IN (
                        'VERIFIED_EXACT_DUPLICATE',
                        'SAME_TECHNICAL_CONFIGURATION',
                        'DISTINCT_COMMERCIAL_VERSION',
                        'HISTORICAL_PREDECESSOR',
                        'TECHNICAL_SUCCESSOR',
                        'INCORRECT_PRIOR_CONSOLIDATION',
                        'UNRESOLVED'
                      )),
  auto_resolve        INTEGER NOT NULL DEFAULT 0 CHECK (auto_resolve IN (0,1)),
  approval_status     TEXT NOT NULL DEFAULT 'pending'
                      CHECK (approval_status IN ('pending','approved','rejected','informational')),
  approved_by         TEXT,
  approved_utc        TEXT,
  evidence_refs_json  TEXT NOT NULL CHECK (evidence_refs_json <> ''),
  reason              TEXT NOT NULL CHECK (reason <> ''),
  CHECK (auto_resolve = 0 OR (
    relationship = 'VERIFIED_EXACT_DUPLICATE'
    AND approval_status = 'approved'
    AND surviving_ca_id IS NOT NULL
    AND approved_by IS NOT NULL
    AND approved_utc IS NOT NULL
  )),
  CHECK (legacy_ca_id IS NULL OR surviving_ca_id IS NULL OR legacy_ca_id <> surviving_ca_id)
);

CREATE TRIGGER trg_alias_no_cycle BEFORE INSERT ON config_id_aliases
WHEN NEW.surviving_ca_id IS NOT NULL AND EXISTS (
  SELECT 1 FROM config_id_aliases WHERE legacy_ca_id = NEW.surviving_ca_id AND auto_resolve = 1
)
BEGIN SELECT RAISE(ABORT, 'alias chains / cycles are forbidden: target must be terminal active ca_id'); END;

-- 6. Commercial Versions & Technical M:N Links (Task 8)
CREATE TABLE commercial_versions (
  commercial_id   INTEGER PRIMARY KEY,
  generation_id   INTEGER NOT NULL REFERENCES generations(generation_id) ON DELETE RESTRICT,
  family_key      TEXT NOT NULL CHECK (family_key <> ''),
  commercial_name TEXT NOT NULL CHECK (commercial_name <> ''),
  trim_level      TEXT,
  equipment_pack  TEXT,
  oem_order_code  TEXT,
  body_style      TEXT,
  drivetrain      TEXT CHECK (drivetrain IS NULL OR drivetrain IN ('RWD','FWD','AWD')),
  UNIQUE (generation_id, family_key)
);

CREATE TABLE commercial_technical_links (
  link_id         INTEGER PRIMARY KEY,
  commercial_id   INTEGER NOT NULL REFERENCES commercial_versions(commercial_id) ON DELETE RESTRICT,
  ca_id           TEXT NOT NULL REFERENCES vehicle_config(ca_id) ON DELETE RESTRICT,
  market          TEXT NOT NULL CHECK (market IN ('AT','DE','IT')),
  effective_from  TEXT CHECK (effective_from IS NULL OR date(effective_from) IS effective_from),
  effective_to    TEXT CHECK (effective_to IS NULL OR date(effective_to) IS effective_to),
  match_status    TEXT NOT NULL CHECK (match_status IN ('accepted','ambiguous','rejected','superseded')),
  evidence_ref    TEXT NOT NULL CHECK (evidence_ref <> ''),
  CHECK (effective_from IS NULL OR effective_to IS NULL OR effective_to >= effective_from)
);
-- Fix SQLite NULL uniqueness gap so two NULL effective_from rows cannot duplicate:
CREATE UNIQUE INDEX idx_ctl_unique_window
  ON commercial_technical_links (commercial_id, ca_id, market, COALESCE(effective_from, ''));

-- 7. Per-Market Lifecycle State (Task 5 — replaces binary section_for)
CREATE TABLE market_lifecycle_status (
  ca_id            TEXT NOT NULL REFERENCES vehicle_config(ca_id) ON DELETE RESTRICT,
  market           TEXT NOT NULL CHECK (market IN ('AT','DE','IT')),
  lifecycle_state  TEXT NOT NULL CHECK (lifecycle_state IN (
                     'ORDERABLE_NEW','DEALER_STOCK_ONLY','DISCONTINUED',
                     'USED_MARKET_ONLY','ANNOUNCED_NOT_ORDERABLE',
                     'NOT_SOLD_IN_MARKET','UNKNOWN'
                   )),
  queue_disposition TEXT NOT NULL CHECK (queue_disposition IN (
                     'OUT_OF_SCOPE','IDENTITY_UNRESOLVED','DUPLICATE_REVIEW',
                     'HISTORICAL_ONLY','DISCONTINUED','USED_ONLY','STOCK_ONLY',
                     'NOT_SOLD_IN_MARKET','UPCOMING','MARKET_UNKNOWN','PRICE_ON_REQUEST',
                     'CURRENT_PRICE_VERIFIED','CURRENT_PRICE_CONFLICTING',
                     'CURRENT_PRICE_UNVERIFIED','CURRENT_PRICE_MISSING'
                   )),
  secondary_blockers_json TEXT NOT NULL DEFAULT '[]',
  evidence_date    TEXT CHECK (evidence_date IS NULL OR date(evidence_date) IS evidence_date),
  evidence_ref     TEXT,
  PRIMARY KEY (ca_id, market),
  CHECK (lifecycle_state = 'UNKNOWN' OR (evidence_date IS NOT NULL AND evidence_ref IS NOT NULL))
);

-- 8A. Price Structure 1: Local OEM List & Starting-From Offers (NO foreign BDP, NO promo, NO used)
CREATE TABLE local_oem_price_offers (
  offer_id          INTEGER PRIMARY KEY,
  ca_id             TEXT NOT NULL REFERENCES vehicle_config(ca_id) ON DELETE RESTRICT,
  commercial_id     INTEGER NOT NULL REFERENCES commercial_versions(commercial_id) ON DELETE RESTRICT,
  market            TEXT NOT NULL CHECK (market IN ('AT','DE','IT')),
  price_kind        TEXT NOT NULL CHECK (price_kind IN ('exact_trim_list','starting_from_ab','model_starting_ab_model')),
  currency          TEXT NOT NULL CHECK (currency = 'EUR'),
  gross_amount_minor INTEGER NOT NULL CHECK (gross_amount_minor > 0),
  net_amount_minor  INTEGER CHECK (net_amount_minor IS NULL OR net_amount_minor > 0),
  tax_basis         TEXT NOT NULL CHECK (tax_basis IN ('incl_vat_and_nova','incl_vat','unknown')),
  price_date        TEXT NOT NULL CHECK (date(price_date) IS price_date),
  valid_to          TEXT CHECK (valid_to IS NULL OR date(valid_to) IS valid_to),
  verification_status TEXT NOT NULL CHECK (verification_status IN ('verified_primary','unverified_candidate','conflicting')),
  source_url        TEXT NOT NULL CHECK (source_url <> ''),
  source_sha256     TEXT CHECK (source_sha256 IS NULL OR length(source_sha256) = 64),
  retrieval_utc     TEXT NOT NULL,
  quote_excerpt     TEXT NOT NULL CHECK (quote_excerpt <> ''),
  rights_status     TEXT NOT NULL CHECK (rights_status IN ('open','attribution','research_only','restricted','unknown')),
  is_active         INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0,1)),
  superseded_by_offer_id INTEGER REFERENCES local_oem_price_offers(offer_id) ON DELETE RESTRICT
);

-- 8B. Price Structure 2: Isolated Foreign BDP References (Task 6 — 10 mandatory attributes)
CREATE TABLE foreign_bdp_references (
  bdp_id             INTEGER PRIMARY KEY,
  ca_id              TEXT NOT NULL REFERENCES vehicle_config(ca_id) ON DELETE RESTRICT,
  commercial_id      INTEGER REFERENCES commercial_versions(commercial_id) ON DELETE RESTRICT,
  source_country     TEXT NOT NULL CHECK (source_country IN ('DE','IT')),
  target_country     TEXT NOT NULL CHECK (target_country IN ('AT','DE','IT')),
  original_amount_minor INTEGER NOT NULL CHECK (original_amount_minor > 0),
  original_currency  TEXT NOT NULL CHECK (original_currency GLOB '[A-Z][A-Z][A-Z]'),
  original_tax_basis TEXT NOT NULL CHECK (original_tax_basis IN ('incl_19pct_de_vat','incl_22pct_it_vat','incl_vat','excl_vat','unknown')),
  price_date         TEXT NOT NULL CHECK (date(price_date) IS price_date),
  source_offer_id    INTEGER REFERENCES local_oem_price_offers(offer_id) ON DELETE RESTRICT,
  source_evidence_ref TEXT NOT NULL CHECK (source_evidence_ref <> ''),
  derivation_method  TEXT NOT NULL CHECK (derivation_method IN ('de_else_it_list_fallback_v1')),
  verification_status TEXT NOT NULL CHECK (verification_status IN ('unverified_foreign_reference','verified_source_foreign_reference')),
  CHECK (source_country <> target_country)
);

-- 8C. Price Structure 3: Historical OEM Prices (never eligible for current new-car prefill)
CREATE TABLE historical_oem_prices (
  hist_price_id     INTEGER PRIMARY KEY,
  ca_id             TEXT NOT NULL REFERENCES vehicle_config(ca_id) ON DELETE RESTRICT,
  commercial_id     INTEGER REFERENCES commercial_versions(commercial_id) ON DELETE RESTRICT,
  market            TEXT NOT NULL CHECK (market GLOB '[A-Z][A-Z]'),
  currency          TEXT NOT NULL CHECK (currency GLOB '[A-Z][A-Z][A-Z]'),
  gross_amount_minor INTEGER NOT NULL CHECK (gross_amount_minor > 0),
  tax_basis         TEXT NOT NULL,
  price_date        TEXT NOT NULL,
  source_evidence_ref TEXT NOT NULL CHECK (source_evidence_ref <> '')
);

-- 8D. Price Structure 4: Dealer, Stock & Promotional Observations (never OEM list)
CREATE TABLE dealer_and_promotional_observations (
  obs_id            INTEGER PRIMARY KEY,
  ca_id             TEXT NOT NULL REFERENCES vehicle_config(ca_id) ON DELETE RESTRICT,
  commercial_id     INTEGER REFERENCES commercial_versions(commercial_id) ON DELETE RESTRICT,
  market            TEXT NOT NULL CHECK (market IN ('AT','DE','IT')),
  obs_kind          TEXT NOT NULL CHECK (obs_kind IN ('promo_cash','financing_linked','dealer_stock','observed_gross','leasing_headline')),
  currency          TEXT NOT NULL CHECK (currency = 'EUR'),
  amount_minor      INTEGER NOT NULL CHECK (amount_minor > 0),
  conditions_text   TEXT,
  observed_date     TEXT NOT NULL,
  source_url        TEXT NOT NULL CHECK (source_url <> '')
);

-- 8E. Price Structure 5: Customer-Entered Assumptions (scenario calculation audit log)
CREATE TABLE customer_price_assumptions (
  assumption_id     INTEGER PRIMARY KEY,
  scenario_receipt_sha256 TEXT NOT NULL UNIQUE CHECK (length(scenario_receipt_sha256) = 64),
  ca_id             TEXT NOT NULL REFERENCES vehicle_config(ca_id) ON DELETE RESTRICT,
  target_country    TEXT NOT NULL CHECK (target_country IN ('AT','DE','IT')),
  entered_amount_minor INTEGER NOT NULL CHECK (entered_amount_minor > 0),
  entered_currency  TEXT NOT NULL CHECK (entered_currency = 'EUR'),
  origin_class      TEXT NOT NULL CHECK (origin_class IN (
                      'local_oem_prefill_adopted','foreign_reference_bdp_adopted',
                      'foreign_reference_bdp_modified','customer_manual_entry'
                    )),
  bdp_id            INTEGER REFERENCES foreign_bdp_references(bdp_id) ON DELETE RESTRICT,
  created_utc       TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  CHECK (origin_class NOT IN ('foreign_reference_bdp_adopted','foreign_reference_bdp_modified') OR bdp_id IS NOT NULL)
);
```

---

## 6. Controlled Vocabularies

- **`body_style`:** `hatchback`, `sedan`, `liftback`, `estate`, `suv`, `suv_coupe`, `crossover`, `coupe`, `cabriolet`, `mpv`, `van`, `pickup`, `null`. *(Normalizes the 9 existing unnormalized inventory BEV spellings: `SUV`/`suv` -> `suv`, `SUV-coupe` -> `suv_coupe`, `Crossover SUV` -> `crossover`, `Hatchback`/`hatchback` -> `hatchback`, `Estate / Station Wagon` -> `estate`, `sedan`, `liftback`.)*
- **`drivetrain`:** `RWD`, `FWD`, `AWD`, `null`.
- **`powertrain`:** `BEV`, `PHEV`, `HEV`, `MHEV`, `EREV`, `ICE_PETROL`, `ICE_DIESEL`, `FCEV`.
- **`alias_relationship`:** `VERIFIED_EXACT_DUPLICATE`, `SAME_TECHNICAL_CONFIGURATION`, `DISTINCT_COMMERCIAL_VERSION`, `HISTORICAL_PREDECESSOR`, `TECHNICAL_SUCCESSOR`, `INCORRECT_PRIOR_CONSOLIDATION`, `UNRESOLVED`.
- **`market_lifecycle`:** `ORDERABLE_NEW`, `DEALER_STOCK_ONLY`, `DISCONTINUED`, `USED_MARKET_ONLY`, `ANNOUNCED_NOT_ORDERABLE`, `NOT_SOLD_IN_MARKET`, `UNKNOWN`.
- **`queue_disposition`:** `OUT_OF_SCOPE`, `IDENTITY_UNRESOLVED`, `DUPLICATE_REVIEW`, `HISTORICAL_ONLY`, `DISCONTINUED`, `USED_ONLY`, `STOCK_ONLY`, `NOT_SOLD_IN_MARKET`, `UPCOMING`, `MARKET_UNKNOWN`, `PRICE_ON_REQUEST`, `CURRENT_PRICE_VERIFIED`, `CURRENT_PRICE_CONFLICTING`, `CURRENT_PRICE_UNVERIFIED`, `CURRENT_PRICE_MISSING`.
- **`price_table` / `price_kind`:** `local_oem_price_offers` (`exact_trim_list`, `starting_from_ab`, `model_starting_ab_model`), `foreign_bdp_references` (`de_else_it_list_fallback_v1`), `historical_oem_prices`, `dealer_and_promotional_observations` (`promo_cash`, `financing_linked`, `dealer_stock`, `observed_gross`, `leasing_headline`), `customer_price_assumptions`.

---

## 7. Commercial Identity Architecture & Worked Live Examples (Task 8)

### Cardinality & Foreign-Key Binding
1. A **Technical Configuration** (`vehicle_config.ca_id`) is defined solely by homologation/hardware attributes (powertrain, drivetrain, body style, usable battery, continuous 30-min power, peak power, unladen/GVW envelope, generation/revision).
2. A **Commercial Version** (`commercial_versions.commercial_id`) represents an equipment trim / commercial package within a model generation (`generation_id`).
3. `commercial_technical_links` resolves the **many-to-many** (`M:N`) mapping per market and effective window (`commercial_id -> FK commercial_versions`, `ca_id -> FK vehicle_config`).
4. **Every market price MUST bind `commercial_id NOT NULL`** (`local_oem_price_offers.commercial_id`), preventing two equipment trims sharing one hardware configuration from overwriting each other or leaking copied base prices onto higher trims.

### Concrete Worked Examples (`7c14354b`)

| Vehicle Family | Technical `vehicle_config` (`ca_id`s) | Linked `commercial_versions` (`commercial_id`s) | Market Price Binding & Live Defects Resolved |
|---|---|---|---|
| **Tesla Model 3** | **6 distinct hardware rows:** 3 `Pre-Highland` (MY2021–2023: 55 kWh RWD, 75 kWh LR AWD, 75 kWh Perf AWD) + 3 `Highland` (MY2023/2024+: `60 kWh / 88 kW cont RWD`, `79 kWh / 88 kW cont LR RWD`, `79 kWh / 153 kW cont LR AWD`, `79 kWh / 190 kW cont Perf AWD` — 4 Highland hardware rows, 7 total). | 1:1 commercial versions per trim (`Standard RWD`, `Long Range RWD`, `Long Range AWD`, `Performance AWD`) within `Pre-Highland` vs `Highland` generations. | Separates `Pre-Highland` (`historical_oem_prices` EUR 44,990 from 2023-01-13) cleanly from `Highland` (`local_oem_price_offers` EUR 36,990 / 44,990 / 49,990 / 59,990), preserving existing `ca_id`s and fixing incorrect `my2023`/`my2024` open-span folds. |
| **Škoda Enyaq Selection & Sportline** | Technical hardware units: `85 RWD (77 kWh / 210 kW peak / 89 kW cont)` and `85x AWD (77 kWh / 210–220 kW peak / 77 kW cont)`. **Live ledger defects flagged:** `skoda.enyaq.85x-selection-suv.bev` erroneously records `58 kWh` battery instead of `77 kWh`, and `skoda.enyaq.rs-suv.bev` records `RWD` instead of `AWD`. | Multiple equipment packages link to the same technical `ca_id` (`M:1` `commercial_versions -> ca_id`): `85 Selection` vs `85 Sportline`; `85x Selection` vs `85x Sportline`. | `skoda.enyaq.85x-sportline.bev` (AT `uvp_gross` EUR 55,190) and `85x Selection` (currently DE BDP EUR 53,790 -> isolated to `foreign_bdp_references`) carry separate `commercial_id`s pointing to the single `85x AWD` technical `ca_id` once the `58 kWh` spec bug is corrected. |
| **smart #1 Pro & Pro+** | **2 distinct technical configurations:** `Pro` (49 kWh LFP / 47 kWh usable, RWD) vs `Pro+` (66 kWh NMC / 62 kWh usable, RWD). **Live ledger defect:** `smart.1.pro.bev` has slug `pro` while `variant`/`trim` says `Pro+`. | `Pure` (49 kWh), `Pro` (49 kWh), `Pro+` (66 kWh), `Premium` (66 kWh, EUR 46,200 `ab`), `Brabus` (66 kWh AWD). | Blocks merging `Pro` and `Pro+`; resolves `smart.1.pro.bev` (`IDENTITY_UNRESOLVED`) by keeping its existing `ca_id` pinned to whichever technical battery pack evidence confirms (`Pro` 49 kWh vs `Pro+` 66 kWh) and issuing a fresh `ca.v2.*` for the missing sibling. |
| **Renault 5 E-Tech** | **2 technical configurations:** (A) `40 kWh / 90 kW peak / 78 kW cont FWD` and (B) `52 kWh / 110 kW peak / 78 kW cont FWD`. *(Currently stored as 5 duplicated rows after R-INT-031.)* | **5 distinct `commercial_versions`:** `Evolution 120` & `Techno 120` -> Technical Config A (40 kWh); `Techno 150`, `Iconic Five 150`, & `Roland Garros 150` -> Technical Config B (52 kWh). | All 5 official AT list prices (`27,590`, `29,690`, `32,690`, `34,890`, `36,590` EUR) bind to their exact `commercial_id` while sharing only 2 homologated technical configs — without altering existing issued `ca_id`s until owner-approved alias cutover. |

---

## 8. Legacy Alias Verification Census (283 Mappings) & Resolution Algorithm (Task 3)

All `283` `merged_from` legacy strings across `226` inventory configurations at `7c14354b` are historical consolidation observations, **never automatically verified aliases**:

| Alias Classification | Count | Auto-Resolve Eligible | Policy & Action |
|---|---|---|---|
| `VERIFIED_EXACT_DUPLICATE` (candidate) | `76` | **Only after owner approval** | Pure `.elektrizitaet -> .bev` powertrain-suffix normalization on identical stem with `0` conflicts; queued for single owner batch sign-off. |
| `SAME_TECHNICAL_CONFIGURATION` | `51` | **No** (informational / review) | MY/drivetrain suffix folds with `0` conflicts; requires affirmative hardware equivalence check before merge approval. |
| `DISTINCT_COMMERCIAL_VERSION` | `7` | **No (split / `commercial_versions`)** | Trimless or `standard` rows folded into named trims (`Citroën Max/You/Plus`, `Renault Arkana Esprit Alpine`, `Renault 5/Twingo Evolution`); keep commercial separation. |
| `HISTORICAL_PREDECESSOR` | `15` | **No (informational only)** | `8` pre-2025 Tesla `.my2021/2023/2024.` IDs folded into open-ended `Highland`/`Palladium` spans + `7` Renault `seit-2024` IDs folded into `MY2026`. Never redirect old scenarios. |
| `TECHNICAL_SUCCESSOR` | `0` | **No (informational only)** | Newer revision superseding older closed configuration. |
| `INCORRECT_PRIOR_CONSOLIDATION` | `1` | **Blocked — must split** | `renault.clio.evolution-tce-115-my26-84-kw-115-ps-6-speed-manual-petrol.bev` erroneously folded into `.ice-petrol`. |
| `UNRESOLVED` | `133` | **No — manual audit** | Multi-token rewrites or conflict-bearing folds (`conflicts > 0`). |
| **Total** | **`283`** | `0` auto-resolved today | — |

### Deterministic Alias Resolution & Historical Scenario Replay
1. **Resolution Algorithm:**
   - Lookup `config_id_aliases WHERE legacy_config_id = :q OR legacy_ca_id = :q`.
   - If not found, lookup active `vehicle_config` directly.
   - If found with `relationship = 'VERIFIED_EXACT_DUPLICATE' AND approval_status = 'approved' AND auto_resolve = 1`: return `surviving_ca_id` (single terminal active record; reject chains/cycles or `>1` target).
   - For all other 6 relationships (`SAME_TECHNICAL_CONFIGURATION`, `DISTINCT_COMMERCIAL_VERSION`, `HISTORICAL_PREDECESSOR`, `TECHNICAL_SUCCESSOR`, `INCORRECT_PRIOR_CONSOLIDATION`, `UNRESOLVED`): return `HTTP 409 / READ_ONLY_ALIAS_NOTICE` showing the original archived record and informational link; **never silently redirect a lookup or scenario to a technically different vehicle**.
2. **Pinned-Input Scenario Replay:** Every TCO scenario receipt (`customer_price_assumptions` / `render_receipt`) stores immutable `request_sha256`, `ca_id`, `inventory_config_id`, `gross_price_eur`, `origin_class`, and all 4 statutory vehicle inputs (`own_weight_kg`, `maximum_mass_kg`, `continuous_power_kw`, `consumption_kwh_100km`). Replaying an older scenario MUST recalculate strictly against those pinned input snapshots, never substituting specs or prices from a later consolidated configuration.
3. **Alias Rollback:** Because `ca_issuance` and `vehicle_config` retain retired rows (`lifecycle_status='superseded'`) and `config_id_aliases` never deletes source rows, reverting an erroneous alias only sets `approval_status='rejected', auto_resolve=0` and reactivates the retired record via an owner-signed restoration migration (never reusing sequence numbers).

---

## 9. Price Eligibility, BDP End-to-End Provenance & Dual Coverage Metrics (Tasks 4 & 6)

### 9.1 Mandatory BDP Provenance Propagation Contract
When a `foreign_bdp_references` record is displayed or used in `/api/shadow/configs`, `/api/shadow/estimate`, the web UI, `request_sha256`, the one-page A4 PDF summary, or the technical audit receipt:
1. **Mandatory 10 BDP Fields:** `source_country` (`DE`|`IT`), `target_country` (`AT`|`DE`|`IT`), `original_amount_minor`, `original_currency`, `original_tax_basis`, `price_date`, `ca_id`, `commercial_id`, `source_evidence_ref`, `derivation_method`, `verification_status`.
2. **Zero Silent Erasure on User Confirmation:** Ticking `acknowledged_uncertain_inputs` (`page.tsx:142-143`) when `gross_price_eur` equals the BDP prefill MUST record `origin_class = 'foreign_reference_bdp_adopted'` (with `bdp_id`, `source_country`, `original_tax_basis`, `price_date`) inside `/estimate` payload, `request_sha256`, `render_summary` (explicitly printing `"Foreign reference price (BDP from DE, incl. 19% VAT, dated YYYY-MM-DD — Austrian VAT/NoVA may differ)"`), and `render_receipt`. Only an operator typing a different number switches `origin_class` to `foreign_reference_bdp_modified` or `customer_manual_entry` (still keeping `bdp_id` audit trail).
3. **No Automatic Currency or VAT Rewriting:** BDP never auto-converts non-EUR currencies and never mathematically adjusts DE 19% VAT / IT 22% VAT into AT 20% VAT / NoVA.
4. **Hard Isolation:** `foreign_bdp_references` never enters `local_oem_price_offers`, SQLite `list_cash`, `confirmed_orderable`, `not_offered_in_market` rows, or strict local AT coverage counts.

### 9.2 Dual Price Coverage Metrics (`7c14354b` — `476` BEVs / `430` `section='new'` BEVs)

> **Correction of Round II Headline (`342/476 = 71.8%`):** That combined `217` exact OEM trim list prices with `125` starting-from (`ab`) prices. Per Task 4, exact trim list observations, starting-from prices, verified current local prices, BDP, promotional, historical, unverified candidates, and missing prices are published separately below.

| Price Classification | AT (`476` BEVs / `430` new) | DE (`476` BEVs / `430` new) | IT (`476` BEVs / `430` new) |
|---|---|---|---|
| **Confirmed orderable configurations** (`index_db.confirmed_orderable`) | **`0`** (`0.0%`) / **`0`** (`0.0%`) | **`0`** (`0.0%`) / **`0`** (`0.0%`) | **`0`** (`0.0%`) / **`0`** (`0.0%`) |
| **Verified current local OEM list prices** (CHRONOS-accepted) | **`0`** (`null` on 0 eligible denom.) | **`0`** (`null`) | **`0`** (`null`) |
| **Exact local OEM list-price observations** (`!bdp`, `!ab/from`, live) | **`217` (`45.6%`)** / **`216` (`50.2%`)** | **`169` (`35.5%`)** / **`157` (`36.5%`)** | **`0` (`0.0%`)** / **`0` (`0.0%`)** |
| **OEM starting-from (`ab` / `from`) observations** (excl. `ab_model`) | **`125` (`26.3%`)** / **`125` (`29.1%`)** | **`38` (`8.0%`)** / **`37` (`8.6%`)** | **`0` (`0.0%`)** / **`0` (`0.0%`)** |
| **Foreign BDP references** (from DE; isolated from local OEM) | `26` (`5.5%`) / `26` (`6.0%`) | `0` | `0` |
| **Model-level starting-from (`ab_model`) only** | `7` / `7` | `0` | `0` |
| **Promotional-only observations (`promo` / `aktions`)** | `3` / `3` | `0` | `0` |
| **Dealer / observed-only (`observed_gross`, `dealer`)** | `8` / `4` | `1` / `1` | `0` |
| **Historical-only (`historical_list_price` / `kind=historical`)** | `4` / `0` | `13` / `1` | `0` |
| **Superseded-only / other non-list observations** | `8` / `8` | `2` / `2` | `0` |
| **Unverified candidate evidence (not ingested in `7c14354b`)** | `2` (Kia EV3 capture) + `5` (Mercedes owner statement; PDFs uncommitted) | `0` | `2` (Lancia Ypsilon owner PDF/screenshot `2026-12-15`) |
| **Missing (0 local EUR price observations)** | `78` / `41` | `253` / `232` | `476` / `430` |

- **Catalogue Observation Coverage (Exact Local OEM List Only):** AT = `217/476` (`45.6%`), DE = `169/476` (`35.5%`), IT = `0/476` (`0.0%`).
- **Verified Current Market Coverage (Confirmed Orderable Denominator = `0`):** `null` (`0 / 0` — never reported as `0%` or `100%`).

---

## 10. Market Lifecycle & Queue Disposition Decision Table (Task 5)

### Normative Evidence Rules
1. `MY2027` model-year designation does **NOT** imply `UPCOMING` (`ANNOUNCED_NOT_ORDERABLE`).
2. November 2026 effective dates (`ab 11/26`, `2026-11-01`) are **already in the past** relative to `2026-12-15` and do NOT imply `UPCOMING`.
3. A Chinese market specification (`CN-spec`, `CLTC`) does **NOT** prove unavailability (`NOT_SOLD_IN_MARKET`) across AT, DE, or IT (`MARKET_UNKNOWN` unless EU identity resolved and local exit proven).
4. Absence from a single national price list (e.g., BMW i4 M50 absent from one AT PDF) does **NOT** prove permanent `DISCONTINUED` status without explicit OEM discontinuation notice.
5. Unknown market status MUST remain `UNKNOWN` (never coerced into `section='new'` / `ORDERABLE_NEW`).
6. A missing price on a vehicle with `UNKNOWN` market availability MUST receive `MARKET_UNKNOWN`, **not** `CURRENT_PRICE_MISSING`.

### Reclassified 59-Record Price Gap Register Summary (`7c14354b`)
Applying all 6 rules with both primary disposition and secondary blockers preserved:
- **Identity & Scope Blockers (`16`):** `1` `OUT_OF_SCOPE` (`seat.ibiza-entry` ICE), `10` `IDENTITY_UNRESOLVED` (`2` CN-spec EXEED, `2` Kia EV3 trim/MY ambiguity, `2` combined Lotus, `2` bundled Mercedes Sprinter, `1` unparseable `skoda.rs`, `1` `smart.1.pro` vs `Pro+`), `5` `DUPLICATE_REVIEW` (`DS N°8 Aktionspreis`, `2` Leapmotor B10 Zaragoza, `2` Skoda Enyaq `gen2-facelift-2025`).
- **Non-Current Lifecycle (`19`):** `4` `DISCONTINUED` (Skoda Enyaq/Coupe `gen1-2021` `50`/`60`/`80x` superseded by facelift), `9` `HISTORICAL_ONLY` (pre-2025 `gen1-2021` `85/85x/RS`, `ev6 my2024`, `leaf-40kwh`, `corsa 136 PS`), `6` `USED_ONLY` (Tesla MY pre-Juniper, XPeng pre-facelift G9/P7).
- **Market Status Blockers (`MARKET_UNKNOWN`):** `22` in AT, `24` in DE, `22` in IT (includes BMW i4 M50, Cupra Born e-Boost 58, Rolls-Royce `ab 11/26`, Rimac, Mercedes EQE, Opel Astra/Grandland `MY=NULL`, Lancia AT/DE).
- **Actionable Price Gaps (confirmed market presence + resolved identity):**
  - `ACTIONABLE_AT_PRICE_GAPS = 2` (`CURRENT_PRICE_MISSING`: `leapmotor.b05.life.rwd.my2026.bev`, `mg.mgs5-ev.comfort-standard-range.bev` — both carry dated `2026-12` AT promo observations proving current AT availability while lacking an OEM list price).
  - `ACTIONABLE_DE_PRICE_GAPS = 0`.
  - `ACTIONABLE_IT_PRICE_GAPS = 2` (`CURRENT_PRICE_UNVERIFIED` candidates: `lancia.ypsilon.elettrica-156pk...` EUR 35,500 PDF & `lancia.ypsilon.hf-elettrica-hf-280pk...` EUR 43,400 screenshot; `0 CURRENT_PRICE_MISSING`).

---

## 11. Temporal & Model-Year Semantics (Task 7)

1. **`model_year` (`vehicle_model_year_applicability`):** Commercial model-year designation (`MY2025`, `MY2026`, `MY2027.75`). Discontinuous applicability (e.g., `MY2024` + `MY2026` with `MY2025` gap) is stored as multiple rows, never coerced into an unbroken interval or `production_interval`.
2. **`production_interval`:** Strictly factory start (`from_value`) and end (`to_value`) dates (`day`/`month`/`year` precision). **NEVER populated from `model_year`, `model_year_from`, or `model_year_to`.**
3. **`commercial_technical_links.effective_from/to`:** Market validity window for a commercial trim/technical link.
4. **`market_introduction_date` & `price_list_date`:** Publication/order-book dates attached directly to `local_oem_price_offers` / `market_lifecycle_status`.
5. **`first_registration_date`:** Calculation-time scenario input (`shadow_gateway.py`), never a catalogue identity attribute.
6. **Ban on Tolerance-Based Hardware Merging:** Numeric similarity or percentage tolerances (`scripts/merge_model_identity.py:38` `HARDWARE_TOLERANCE = 0.03`) MUST NOT merge configurations automatically across model years or revisions; affirmative evidence of identical homologation/hardware is mandatory.

---

## 12. Migration Dry-Run Plan (Gates A–G)

1. **Gate A (Read-Only Census — Complete):** Zero writes; baseline SHAs pinned.
2. **Gate B (Non-Destructive Registry & Alias Staging):** Generate candidate `ca_id_registry.jsonl` and `config_id_aliases.jsonl` in an isolated dry-run workspace (`shadow-*`); verify zero loss of the `482` ROSETTA IDs and zero collisions with `69` leaked shadow IDs.
3. **Gate C (Owner Approval Gate):** Owner signs off decisions in Section 15 (ID format, 76 candidate exact duplicates, Clio split, BDP isolation, `section_for()` replacement).
4. **Gate D (Schema Migration Dry Run):** Backup production/staging master (`index_db.backup()`), execute SQLite migration `0007_r_identity_001.sql` on a disposable copy, run `PRAGMA integrity_check` and `PRAGMA foreign_key_check`.
5. **Gate E (Backfill & Isolation Verification):** Run `rosetta_master_load.py` dry run populating `body_style`, `vehicle_model_year_applicability`, `commercial_versions`, and splitting `foreign_bdp_references` out of `local_oem_price_offers`; assert `0` BDP rows in `local_oem_price_offers` and `0` `prod_from` inferred from `model_year`.
6. **Gate F (Integration & Gateway Parity):** Run `/configs` and `/estimate` contract tests verifying `foreign_reference_bdp` propagation through UI, `request_sha256`, A4 PDF summary, and technical receipt.
7. **Gate G (Independent Exact-Head Review):** Consolidate independent reviews on PR before explicit owner merge request.

---

## 13. Rollback Plan

1. **Pre-Migration Mandatory Backup:** Every migration begins with `index_db.backup(master, backup_dir)` creating an immutable SQLite `VACUUM INTO` snapshot + SHA-256 manifest + `<master>.issuance` copy.
2. **No Down-Migrations (`docs/index/BOUNDARIES.md:39`):** Schema rollback restores the verified pre-migration backup via `index_db.restore --db <master> --manifest <manifest.json>`, preserving `<master>.pre-restore` and burning any sequence numbers issued post-backup via `minimum_high_water` so no `ca_id` is ever reissued.
3. **Alias Rollback:** Because `config_id_aliases` never deletes source `vehicle_config` or `ca_issuance` rows, an erroneous alias is reverted non-destructively by setting `approval_status='rejected', auto_resolve=0` and re-activating the prior row via an owner-signed restoration record.
4. **Dual-Read Cutover Safety:** Existing `rosetta_cars.csv` and `carautopsy.db` remain backward-compatible during staging; BDP records remain preserved in `foreign_bdp_references` rather than deleted.

---

## 14. Deterministic Acceptance Tests

1. `test_ca_id_registry_includes_retired_and_blocks_decimal_overlap`: All `482` ROSETTA IDs + `283` legacy hashes + `69` shadow IDs are reserved; `ca.321542090461` is grandfathered; new `index_db.mint()` emits `ca.v2.*` with zero overlap.
2. `test_shadow_pack_uses_tmp_prefix_only`: `shadow_pack.py` emits only `ca.tmp.*` and fails if exported to ROSETTA master.
3. `test_ca_id_hash_collision_fails_closed`: Duplicate `ca_id` aborts `build_rows()` before CSV or SQLite writes.
4. `test_seven_segment_slug_allows_collisions`: Two trims with identical 7-segment `canonical_display_slug` keep separate `ca_id`s.
5. `test_alias_only_verifies_approved_exact_duplicates`: All 7 alias classes load cleanly; non-`VERIFIED_EXACT_DUPLICATE` aliases never auto-redirect lookups or scenarios; chains/cycles fail `trg_alias_no_cycle`.
6. `test_historical_scenario_replay_preserves_pinned_inputs`: Replaying a scenario against a consolidated/superseded `config_id` reproduces identical cent-exact outputs from pinned inputs.
7. `test_bdp_isolated_from_local_offers_and_strict_coverage`: Zero `foreign_bdp_references` appear in `local_oem_price_offers`, `not_offered_in_market`, or strict AT coverage denominators.
8. `test_bdp_provenance_preserved_after_user_ack`: `/estimate` with unchanged BDP + `acknowledged_uncertain_inputs=true` stamps `origin_class='foreign_reference_bdp_adopted'` across payload, `request_sha256`, PDF summary, and technical receipt.
9. `test_bdp_frontend_fails_closed_on_missing_source_market`: `bdp.ts` never defaults `null`/`undefined` `source_market` to `"German"`.
10. `test_model_year_does_not_populate_production_interval`: `MY2026` / `MY2027.75` populates `vehicle_model_year_applicability` while `production_interval` remains `unknown` unless factory dates are evidenced.
11. `test_discontinuous_model_years_and_no_tolerance_merge`: Discontinuous MY rows (`MY2024` + `MY2026`) stay separate; 2.9% battery/power differences are never auto-merged.
12. `test_commercial_versions_multi_trim_and_null_window`: `commercial_technical_links` rejects duplicate `NULL` `effective_from` rows; Renault 5 binds 5 `commercial_id`s to 2 technical `ca_id`s; smart #1 keeps `Pro` 49 kWh distinct from `Pro+` 66 kWh.
13. `test_zero_denominator_coverage_returns_null`: Verified current market coverage returns `null` (not `0%` or `100%`) when `confirmed_orderable == 0`.
14. `test_lifecycle_rules_no_false_upcoming_or_missing`: `MY2027` and `ab 11/26` do not yield `UPCOMING`; unknown market status + missing price returns `MARKET_UNKNOWN` rather than `CURRENT_PRICE_MISSING`.
15. `test_body_style_and_null_metadata_projection`: `body_style` projects across inventory -> CSV -> master SQLite (`83/476` BEVs); missing `generation` stores `NULL` rather than `"unknown"`.
16. `test_publication_firewall_blocks_restricted_data`: Public exporter rejects `restricted` / `LOCAL_ONLY` assertions, offers, and BDP estimates.

---

## 15. Owner Decision Register

| # | Decision Question | Options | Recommended Option | Consequence of Choice |
|---|---|---|---|---|
| **OD-1** | Permanent ID format for new ROSETTA configurations after grandfathering existing `482` `ca.<12-hex>` IDs | **A)** `ca.v2.<12-dec>` (`index_db.mint()`), **B)** Guarded `ca.<12-dec>` checking `ca_issuance` against decimal-only SHA prefixes (`ca.321542090461`), **C)** Keep SHA-256 hashing | **A) `ca.v2.<12-dec>`** (and `ca.tmp.<12-dec>` for shadow builds) | **A** guarantees mathematical disjointness (`0` future collision risk) while keeping all `482` existing IDs untouched. **C** breaks immutability on every `config_id` rename. |
| **OD-2** | Role of 7-segment slug (`make.model.generation.body_style.version.drivetrain.powertrain`) | **A)** Non-unique `canonical_display_slug` (search/display only), **B)** Unique canonical PK | **A) Non-unique display/search key** | **A** prevents P0 collisions across battery/power/homologation variants (`R-ID-001`). **B** blocks distinct trims sharing 7 tokens. |
| **OD-3** | Disposition of the `283` `merged_from` entries | **A)** Batch-approve ONLY the `76` `0`-conflict `.elektrizitaet -> .bev` exact duplicates (subject to spot-check), split the `1` Clio `.bev->.ice-petrol` defect, keep `206` others non-auto-resolving, **B)** Approve all `283`, **C)** Keep all `283` frozen | **A) Targeted approval of 76 exact-suffix duplicates + Clio split** | **A** avoids breaking historical scenarios or merging distinct trims (`Citroën`, `Renault`, `Tesla`) while resolving unambiguous powertrain-tag renames. |
| **OD-4** | BDP isolation & TCO receipt disclosure | **A)** Isolate into `foreign_bdp_references`, forbid `list_cash` / strict AT coverage / `not_offered_in_AT`, disclose DE/IT origin in PDF & receipt even after ack, **B)** Keep current `bdp` inside `market_offer` / `tco_readiness_matrix` | **A) Full 5-table isolation + receipt disclosure** | **A** eliminates Austrian VAT/market misrepresentation in TCO outputs while preserving BDP financial references cleanly. |
| **OD-5** | Automated 3% hardware tolerance merging (`merge_model_identity.py:38`) | **A)** Ban tolerance-based auto-merging; require affirmative equivalence evidence, **B)** Retain 3% auto-merge | **A) Ban tolerance-based auto-merging** | Prevents silently merging distinct facelifts/battery revisions whose specs lie within 3%. |
| **OD-6** | Commercial version separation for Škoda Enyaq (`58` vs `77 kWh` anomaly on `85x Selection`; `RWD` on `rs-suv`) & smart #1 `Pro`/`Pro+` | **A)** Fix 2 Enyaq technical rows + bind `commercial_versions` in Gate D, **B)** Defer commercial separation | **A) Fix technical anomalies + adopt `commercial_versions`** | Enables clean `Selection` vs `Sportline` and `Renault 5` pricing without duplicating hardware rows. |
| **OD-7** | Merge separate infrastructure fix PR #415 (`fix/deepseek-pr-audit-rest-sha`) | **A)** Review and merge PR #415 independently of PR #414 (`HOLD`), **B)** Leave DeepSeek workflow broken | **A) Review & merge PR #415** | Restores `deepseek-pr-audit.yml` metadata retrieval on `architekt-vm-01` without lifting `HOLD` on ROSETTA implementation. |
