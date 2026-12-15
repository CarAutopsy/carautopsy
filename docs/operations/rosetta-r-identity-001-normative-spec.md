# ROSETTA R-IDENTITY-001 — Complete Normative Engineering Specification (Proposed)

- **Document ID:** `ROSETTA-R-IDENTITY-001-SPEC` | **Status:** `PROPOSED / IMPLEMENTATION HOLD` (Round IV validated; awaits explicit owner approval & independent review)
- **Original Draft:** [`rosetta-r-identity-001-review.md`](rosetta-r-identity-001-review.md) (`c3212018ab3ef31013e0ffab62025174d1826610`, preserved verbatim) | **History:** Rounds I–IV in PR #414 comments
- **Authorization:** Documentation + isolated validation tests only; **no production schema migration, DB write, registry population, or code change authorized**

## 1. Document Control & Pinned Immutable Baseline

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
1. Pre-2025-only configs excluded from automatic new-car pricing unless owner approves exception.
2. Discontinued configs stay in ROSETTA (`lifecycle_status` / `market_lifecycle_status`; never deleted).
3. Historical OEM prices stay historical (`historical_oem_prices`), never current used valuations or current prefills.
4. Dealer stock / promo / financing-linked prices never become unconditional list prices.
5. `AT`/`DE`/`IT` prices stay independent; `foreign_bdp_references` isolated from local `list_cash` & strict AT coverage denominators.
6. Existing permanent IDs (`476` active + `6` retired `ca_id`s) never destructively regenerated or overwritten.
7. Publication firewall: zero `restricted` or `LOCAL_ONLY` data in public exports (`scripts/build_canonical_index.py:29-30`).
8. Zero autonomous merging: `merged_from` strings need per-record verification & individual owner approval.

## 2. Existing Schema Mapping

| Concept / Table | Existing Field(s) | Existing Table / File | Compat | Required Change (Gate B/C) | Risk |
|---|---|---|---|---|---|
| Permanent `ca_id` registry | `ca_id`, `seq`, `origin` | `ca_issuance` (`0002:9-23`), `<master>.issuance`, `rosetta_master_load.py:129-131` | Partial | Rebuild `ca_issuance` additively (`initial_config_id`, `ca.v2.*`, `grandfathered_sha256_prefix`). SQLite on single issuer host = sole authority; `<master>.issuance` = burn fence; `ca_id_registry.jsonl` = derived snapshot. | **HIGH** |
| Legacy aliases | `merged_from` / `merged_from_json` | `consolidated_vehicle_inventory.json`, `carautopsy.db` | Partial | Add `owner_approval_receipts`, `config_id_aliases`, `config_id_alias_events` with `INSERT`+`UPDATE` graph, retired-target, and per-record receipt triggers. | **MEDIUM** |
| Non-unique readable slug | `make_slug`, `model_slug`, `generation_slug`, `variant_slug` | `vehicle_config` (`0003:20-69`) | Partial | Rebuild preserving 38 v2.1 cols; relax nullable `generation`/`generation_slug`/`drivetrain`; add `technical_revision_code`, `homologation_version`, non-unique `canonical_display_slug`, `legacy_config_id`. | **LOW** |
| Body style projection | `body_style` | `configurations.body_style` (83/476 BEVs), `vehicle_config` | Yes (unprojected) | Normalize `body_style` CHECK enum on `vehicle_config`; project to CSV/SQLite (`NULL` when unknown). | **LOW** |
| Model-year applicability | `model_year`, `model_year_from/to` | `carautopsy.db`, `rosetta_cars.csv`; `vehicle_config.prod_from` | No | Add `vehicle_model_year_applicability` (`idx_vmy_unique_ca_my_market`, partial-date precision, artifact rights). | **MEDIUM** |
| Factory production span | `prod_from`, `prod_to`, `prod_span_status`, `local_only` | `production_interval` (`0002:86-120`, `0004`) | Yes (unused) | Add `artifact_ref` FK + `INSERT`/`UPDATE` rights triggers; never infer from `model_year`. | **MEDIUM** |
| Commercial trim identity | `commercial_id`, `family_key`, `name`, `trim_label` | `commercial_versions`, `commercial_aliases`, `commercial_technical_links` (`0002:123-151`) | Partial | Alter `commercial_versions` (`equipment_pack`, `oem_order_code`) & `commercial_technical_links` (`rights_status`, `local_only`, `artifact_ref`, `observed_at`); add `idx_ctl_unique_window`, `idx_ctl_composite_fk`, non-overlap triggers. | **MEDIUM** |
| Local OEM offers | `market_observations`, `market_offer` | `carautopsy.db`, `carautopsy_master.sqlite3` (`0002:307-324`) | No | Add `local_oem_price_offers` with composite FK `(link_id, commercial_id, ca_id, market)` to accepted `commercial_technical_links` in effective window + rights triggers. | **HIGH** |
| Foreign BDP reference | `price_basis='bdp'`, `source_market` | `market_observations`, `rosetta_cars.csv`, `shadow_gateway.py`, `bdp.ts` | No (leaks) | Isolate in `foreign_bdp_references` (composite FK when `commercial_id` set + rights/`local_only` containment from both `artifact_ref` & `source_offer_id`). | **HIGH** |
| Customer assumption | `confirmed_fields`, `inputs.gross_price_eur` | `shadow_gateway.py:335-385`, `apps/web/src/app/page.tsx:141-144` | Partial | Add `customer_price_assumptions` tracking `origin_class` (`foreign_reference_bdp_adopted` vs `modified` vs `manual`) through `/estimate`, hash, PDF, receipt. | **HIGH** |
| Per-market lifecycle | `market_status`, `section` | `carautopsy.db`, `rosetta_cars.csv`, `rosetta_master_load.py:207-209` | No | Replace `section_for()` with offering-level `market_lifecycle_status` (`ca_id, commercial_id, market`), composite FK for `ORDERABLE_NEW`, dated evidence. | **HIGH** |
| National identifiers | `identifier_observations`, `vehicle_identifiers` | `carautopsy.db` (0 rows), `vehicle_identifiers` (`0002:284-304`) | Yes | Preserve leading-zero strings; 50% peer verification before `mapping_status='accepted'`. | **LOW** |

## 3. Proposed Logical Model (10-Layer Separation & Cardinalities)

```
Manufacturer (1) ─< Model Family (1) ─< Generation (1) ─< Technical Revision ─< (1:N, body_style+homologation+hw)
  Technical Configuration [ca_id] (M) ◄── commercial_technical_links (AT/DE/IT/CH, window) ──► (N) Commercial Version [commercial_id]
   ├─ (1:N) vehicle_model_year_applicability (MY2025, MY2027.75, gaps)   ├─ (1:N) Equipment Trim / Order Code
   ├─ (1:N) production_interval (factory dates, discontinuous)         ├─ (1:N) commercial_aliases (locale)
   ├─ (M:N) vehicle_identifiers (WVTA/TVV, AT NatCode, DE HSN/TSN, CH) └─ (1:N) local_oem_price_offers ──(0..1)──> foreign_bdp_references
   └─ (1:N) source_assertions (statutory specs) + Individual Vehicle [ISO 3779 VIN lookup only]
```

- **7-Segment Slug (`canonical_display_slug`):** `make.model.generation.body_style.version.drivetrain.powertrain` (lowercase ASCII `[a-z0-9-]`, dot-separated). **Nullable & non-unique ONLY** — never PK, FK, merge key, or unique index (shared slugs can differ in battery kWh, 30-min power, order code, or TVV).

## 4. Permanent Identity Registry & Issuance Architecture (Task 2)

### 4.1 Recoverable Identifiers (`7c14354b` + Git History)
| Identity Pool | Count | Format / Location | Status |
|---|---|---|---|
| Active ROSETTA BEV `ca_id`s | `476` | `ca.<12-hex>` (`SHA-256(config_id)[:12]`) in `data/master/rosetta_cars.csv` | **Permanent (grandfathered)** |
| Dropped ROSETTA `ca_id`s (15 git commits) | `6` | `ca.499da7107400`, `ca.83c978e3b4bf`, `ca.945813c1971a`, `ca.cf2bde99a30c`, `ca.e4f0b9493216`, `ca.fa921c1d222a` | **Permanent (retired — never reuse)** |
| Unissued non-BEV inventory | `1,287` | `1,763 - 476` in `data/inventory/carautopsy.db` / JSON | **Unissued** |
| Legacy `merged_from` IDs | `283` | `243` BEV + `40` non-BEV across `226` inventory configs | **Legacy aliases (`config_id_aliases`)** |
| TCO scenario refs | `20` + `11` | `20` in `ev_tco_scenarios_expanded.json`; `10+1` in `build_r_int_009_artifacts.py:90-106` | **Pinned scenario keys** |
| Shadow temp IDs | `1..476` (`69` leaked) | Ephemeral `ca.000000000001..N` (`shadow_pack.py:159`); `1..69` in `docs/shadow/repair_queue.json` | **Ephemeral (`ca.tmp.*` required)** |
| Existing aliases | `283` + `12` | `0` rows in SQLite; `283` JSON `merged_from`; `12` in `first100_alias_reconciler.py` | **Unverified observations** |
| Committed `ca_issuance` rows | `0` | Master SQLite & `.issuance` git-ignored | **Requires `ca_id_registry.jsonl`** |

### 4.2 Namespace Overlap & Collision Analysis
1. `ca.{seq:012d}` (`^ca\.[0-9]{12}$`, `index_db.py:314`) is a **proper subset** of `^ca\.[0-9a-f]{12}$` (`rosetta_master_load.py:131`).
2. Among `1,763` + `283` = `2,046` hashes, **`3` have decimal-only `SHA-256[:12]`**: active BEV **`ca.321542090461`** (`xpeng.g6.oct-2026-facelift.awd-performance.bev`), non-BEVs `ca.271958559920` and `ca.925147824797`.
3. Zero pairwise collisions today among the `2,046` hashes or vs `ca.000000000001..476`, but unseparated namespaces risk future collisions.

### 4.3 Authoritative Issuance (`GPT-R3-06` Hardening)
1. **Ephemeral (`shadow_pack.py`):** `ca.tmp.{seq:012d}` (rejected by `CHECK` in `ca_issuance`, `vehicle_config`, exports).
2. **Single-Authority Hierarchy:** SQLite `ca_issuance` on the **single designated issuer host** (`ops` lock via `index_db._locked()`) is the sole authority; `<master>.issuance` (`os.fsync` before SQLite commit) is the monotonic burn fence; `data/master/ca_id_registry.jsonl` (atomic write `.tmp`->`fsync`->`os.replace`->dir `fsync` after commit) is a derived immutable snapshot for audit/cold-start only. Second hosts cannot mint.
3. **Permanent `ca.v2.<12-dec>`:** Grandfathers all `482` legacy IDs (`ca.321542090461` included) and reserves `283` legacy hashes + `69` leaked shadow IDs (`origin='reserved_legacy_do_not_reuse'`). New issuances emit `ca.v2.{seq:012d}` (`0` overlap).
4. **10 Crash & Divergence Rules (Fail-Closed):**
   - (1) Crash pre-reservation: no-op (`hwm+1`). (2) Crash post-sidecar `fsync` pre-commit: next mint calls `_burn_through()` (`origin='burned'`), issuing `hwm+1`. (3) Crash post-commit pre-JSONL replace: deterministic catch-up export restores parity. (4) Crash during JSONL `.tmp` write: unlink `.tmp`, catch up from SQLite. (5) Crash post-JSONL replace: idempotent. (6) Concurrent mints: 2nd host rejected; same-host processes serialize via `ops` lock; divergent claims abort. (7) Backup restore: `index_db.restore` burns `seq <= max(backup, sidecar, manifests, live)`. (8) Git divergence: conflicting `seq` tuple raises `MasterError`. (9) Missing sidecar: `mint()`/`migrate()` refuse until restored or recovered with `minimum_high_water`. (10) Registry/DB mismatch or `jsonl_hwm > db_hwm`: fail closed.

## 5. Complete Proposed SQLite Migration `0007_r_identity_001` (Normative Target Schema)

Prerequisites: `db/carautopsy_index_v2.sql` (`v2.0`) -> `0002`..`0006`. Existing tables migrate losslessly via additive `ALTER TABLE` + `-- carautopsy:rebuild` (`PRAGMA integrity_check` + `PRAGMA foreign_key_check` required).

```sql
-- BEGIN R-IDENTITY-001 MIGRATION 0007
-- carautopsy:rebuild  (prerequisite: v2.0 + migrations 0002..0006; runner sets foreign_keys=OFF outside tx)

-- 1. Drop views/triggers referencing ca_issuance or vehicle_config before table rebuilds
DROP VIEW v_selector;
DROP VIEW v_coverage_gaps;
DROP TRIGGER trg_vc_touch;
DROP TRIGGER trg_vc_replace;
DROP TRIGGER trg_vc_issued;
DROP TRIGGER trg_vc_delete;
DROP TRIGGER trg_vc_immutable;
DROP TRIGGER trg_vc_slug;
DROP TRIGGER trg_vc_lifecycle;
DROP TRIGGER trg_vc_born_active;
DROP TRIGGER trg_vc_months_i;
DROP TRIGGER trg_vc_months_u;
DROP TRIGGER trg_vc_conflict;
DROP TRIGGER trg_vc_conflict_i;
DROP TRIGGER trg_iss_replace;
DROP TRIGGER trg_iss_update;
DROP TRIGGER trg_iss_delete;

-- 2. Rebuild ca_issuance additively (preserve seq, ca_id, origin, issued_utc; add initial_config_id & ca.v2.*)
CREATE TABLE ca_issuance_new (
  seq INTEGER PRIMARY KEY CHECK (seq >= 1),
  ca_id TEXT NOT NULL UNIQUE CHECK (
    ca_id = lower(ca_id) AND ca_id NOT GLOB 'ca.tmp.*' AND (
      ca_id GLOB 'ca.[0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]'
      OR ca_id GLOB 'ca.v2.[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]'
      OR ca_id GLOB 'ca.[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9].*'
    )
  ),
  origin TEXT NOT NULL CHECK (origin IN (
    'minted','backfill','burned','grandfathered_sha256_prefix','retired_historical','reserved_legacy_do_not_reuse'
  )),
  initial_config_id TEXT,
  issued_utc TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);
INSERT INTO ca_issuance_new (seq, ca_id, origin, initial_config_id, issued_utc)
  SELECT seq, ca_id, origin, NULL, issued_utc FROM ca_issuance;
DROP TABLE ca_issuance;
ALTER TABLE ca_issuance_new RENAME TO ca_issuance;

CREATE TRIGGER trg_iss_replace BEFORE INSERT ON ca_issuance
WHEN EXISTS (SELECT 1 FROM ca_issuance WHERE seq = NEW.seq OR ca_id = NEW.ca_id)
BEGIN SELECT RAISE(ABORT, 'ca_issuance is append-only'); END;
CREATE TRIGGER trg_iss_update BEFORE UPDATE ON ca_issuance
BEGIN SELECT RAISE(ABORT, 'ca_issuance is append-only'); END;
CREATE TRIGGER trg_iss_delete BEFORE DELETE ON ca_issuance
BEGIN SELECT RAISE(ABORT, 'ca_issuance is append-only'); END;

-- 3. Rebuild vehicle_config compatibly (preserve all 38 v2.1 columns; append 4 R-IDENTITY-001 fields)
CREATE TABLE vehicle_config_new (
  ca_id TEXT PRIMARY KEY REFERENCES ca_issuance(ca_id) ON DELETE RESTRICT
    CHECK (ca_id GLOB 'ca.*' AND ca_id = lower(ca_id) AND ca_id NOT GLOB 'ca.tmp.*'),
  make TEXT NOT NULL CHECK (make <> ''),
  make_slug TEXT NOT NULL CHECK (make_slug <> ''),
  model TEXT NOT NULL CHECK (model <> ''),
  model_slug TEXT NOT NULL CHECK (model_slug <> ''),
  generation TEXT CHECK (generation IS NULL OR generation <> ''),
  generation_slug TEXT CHECK (generation_slug IS NULL OR generation_slug <> ''),
  variant_slug TEXT NOT NULL CHECK (variant_slug <> ''),
  trim_label TEXT NOT NULL,
  body_style TEXT CHECK (body_style IS NULL OR body_style IN (
    'hatchback','sedan','liftback','estate','suv','suv_coupe','crossover','coupe','cabriolet','mpv','van','pickup'
  )),
  vehicle_class TEXT NOT NULL DEFAULT 'M1' CHECK (vehicle_class IN ('M1','N1','L7e','unknown')),
  powertrain TEXT NOT NULL CHECK (powertrain IN ('bev','phev','hev','mhev','erev','ice_petrol','ice_diesel','fcev')),
  drivetrain TEXT CHECK (drivetrain IS NULL OR drivetrain IN ('RWD','FWD','AWD')),
  battery_chemistry TEXT CHECK (battery_chemistry IN ('LFP','NMC','NCA','OTHER')),
  battery_usable_wh INTEGER CHECK (battery_usable_wh > 0),
  battery_gross_wh INTEGER CHECK (battery_gross_wh > 0),
  motor_configuration TEXT,
  electric_motor_continuous_power_w INTEGER CHECK (electric_motor_continuous_power_w > 0),
  electric_motor_peak_power_w INTEGER CHECK (electric_motor_peak_power_w > 0),
  own_weight_kg INTEGER CHECK (own_weight_kg > 0),
  max_permissible_mass_kg INTEGER CHECK (max_permissible_mass_kg > 0),
  engine_displacement_cm3 INTEGER CHECK (engine_displacement_cm3 >= 0),
  ignition_type TEXT CHECK (ignition_type IN ('spark','compression')),
  co2_wltp_gpkm REAL CHECK (co2_wltp_gpkm >= 0),
  wltp_wh_km REAL CHECK (wltp_wh_km > 0),
  real_world_wh_km REAL CHECK (real_world_wh_km > 0),
  prod_from TEXT CHECK (prod_from IS NULL OR prod_from GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]'),
  prod_to TEXT CHECK (prod_to IS NULL OR prod_to GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]'),
  prod_span_status TEXT NOT NULL DEFAULT 'unknown' CHECK (prod_span_status IN ('verified','inferred','unknown')),
  record_status TEXT NOT NULL DEFAULT 'research' CHECK (record_status IN ('research','candidate','engine_accepted','published')),
  created_utc TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  updated_utc TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  lifecycle_status TEXT NOT NULL DEFAULT 'active' CHECK (lifecycle_status IN ('active','retired','superseded')),
  retired_utc TEXT,
  superseded_by TEXT REFERENCES vehicle_config(ca_id) ON DELETE RESTRICT,
  generation_id INTEGER REFERENCES generations(generation_id) ON DELETE RESTRICT,
  own_weight_basis TEXT CHECK (own_weight_basis IN ('at_eigengewicht','eu_mro','manufacturer_curb')),
  continuous_power_basis TEXT CHECK (continuous_power_basis IN ('homologated_30_min','manufacturer_continuous')),
  technical_revision_code TEXT,
  homologation_version TEXT,
  canonical_display_slug TEXT CHECK (canonical_display_slug IS NULL OR canonical_display_slug GLOB '*.*.*.*.*.*.*'),
  legacy_config_id TEXT,
  CHECK (prod_to IS NULL OR prod_to >= prod_from),
  CHECK (prod_from IS NOT NULL OR prod_span_status = 'unknown'),
  UNIQUE (make_slug, model_slug, generation_slug, variant_slug)
);

-- Copy exact 38 columns from 0003 + 4 NULL additive columns
INSERT INTO vehicle_config_new SELECT *, NULL, NULL, NULL, NULL FROM vehicle_config;
DROP TABLE vehicle_config;
ALTER TABLE vehicle_config_new RENAME TO vehicle_config;

CREATE INDEX idx_vc_lookup ON vehicle_config (make_slug, model_slug, generation_slug);
CREATE INDEX idx_vc_span ON vehicle_config (prod_from, prod_to);
CREATE INDEX idx_vc_display_slug ON vehicle_config (canonical_display_slug);
CREATE UNIQUE INDEX idx_vc_legacy_config_id ON vehicle_config (legacy_config_id) WHERE legacy_config_id IS NOT NULL;

CREATE VIEW v_selector AS
SELECT vc.ca_id, vc.make, vc.make_slug, vc.model, vc.model_slug,
       vc.generation, vc.trim_label, vc.drivetrain, vc.powertrain,
       vc.prod_from, vc.prod_to, vc.prod_span_status, vc.record_status,
       mo.market, mo.availability, mo.tco_ready
FROM vehicle_config vc
JOIN market_offer mo ON mo.ca_id = vc.ca_id
WHERE vc.record_status IN ('engine_accepted','published') AND mo.tco_ready = 1;

CREATE VIEW v_coverage_gaps AS
SELECT ca_id, record_status, prod_span_status,
  (electric_motor_continuous_power_w IS NULL) AS missing_cont_power,
  (own_weight_kg IS NULL) AS missing_own_weight,
  (max_permissible_mass_kg IS NULL) AS missing_gvw,
  (battery_usable_wh IS NULL) AS missing_battery,
  (wltp_wh_km IS NULL) AS missing_wltp,
  (SELECT COUNT(*) FROM market_offer m WHERE m.ca_id = vehicle_config.ca_id) AS offer_rows
FROM vehicle_config;

CREATE TRIGGER trg_vc_touch AFTER UPDATE ON vehicle_config
BEGIN UPDATE vehicle_config SET updated_utc = strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE ca_id = NEW.ca_id; END;
CREATE TRIGGER trg_vc_replace BEFORE INSERT ON vehicle_config
WHEN EXISTS (SELECT 1 FROM vehicle_config WHERE ca_id = NEW.ca_id
             OR (make_slug = NEW.make_slug AND model_slug = NEW.model_slug
                 AND generation_slug IS NEW.generation_slug AND variant_slug = NEW.variant_slug))
BEGIN SELECT RAISE(ABORT, 'configuration already exists'); END;
CREATE TRIGGER trg_vc_issued BEFORE INSERT ON vehicle_config
WHEN NOT EXISTS (SELECT 1 FROM ca_issuance WHERE ca_id = NEW.ca_id AND origin NOT IN ('burned','reserved_legacy_do_not_reuse'))
BEGIN SELECT RAISE(ABORT, 'ca_id was not issued or is burned/reserved'); END;
CREATE TRIGGER trg_vc_delete BEFORE DELETE ON vehicle_config
BEGIN SELECT RAISE(ABORT, 'configurations are never deleted; retire them'); END;
CREATE TRIGGER trg_vc_immutable BEFORE UPDATE OF ca_id, make_slug, model_slug, generation_slug, variant_slug ON vehicle_config
WHEN NEW.ca_id IS NOT OLD.ca_id OR NEW.make_slug IS NOT OLD.make_slug OR NEW.model_slug IS NOT OLD.model_slug
     OR NEW.generation_slug IS NOT OLD.generation_slug OR NEW.variant_slug IS NOT OLD.variant_slug
BEGIN SELECT RAISE(ABORT, 'ca_id and slugs are immutable'); END;
CREATE TRIGGER trg_vc_slug BEFORE INSERT ON vehicle_config
WHEN NEW.make_slug = '' OR NEW.make_slug GLOB '*[^a-z0-9.-]*'
  OR NEW.model_slug = '' OR NEW.model_slug GLOB '*[^a-z0-9.-]*'
  OR (NEW.generation_slug IS NOT NULL AND (NEW.generation_slug = '' OR NEW.generation_slug GLOB '*[^a-z0-9.-]*'))
  OR NEW.variant_slug = '' OR NEW.variant_slug GLOB '*[^a-z0-9.-]*'
BEGIN SELECT RAISE(ABORT, 'slug grammar: lowercase a-z, 0-9, dot, hyphen'); END;
CREATE TRIGGER trg_vc_lifecycle BEFORE UPDATE OF lifecycle_status, retired_utc, superseded_by ON vehicle_config
WHEN (OLD.lifecycle_status <> 'active' AND (NEW.lifecycle_status IS NOT OLD.lifecycle_status
        OR NEW.retired_utc IS NOT OLD.retired_utc OR NEW.superseded_by IS NOT OLD.superseded_by))
  OR (NEW.lifecycle_status = 'active' AND (NEW.retired_utc IS NOT NULL OR NEW.superseded_by IS NOT NULL))
  OR (NEW.lifecycle_status <> 'active' AND NEW.retired_utc IS NULL)
  OR (NEW.lifecycle_status = 'retired' AND NEW.superseded_by IS NOT NULL)
  OR (NEW.lifecycle_status = 'superseded' AND (NEW.superseded_by IS NULL OR NEW.superseded_by = NEW.ca_id
        OR NOT EXISTS (SELECT 1 FROM vehicle_config WHERE ca_id = NEW.superseded_by AND lifecycle_status = 'active')))
BEGIN SELECT RAISE(ABORT, 'invalid lifecycle transition'); END;
CREATE TRIGGER trg_vc_born_active BEFORE INSERT ON vehicle_config
WHEN NEW.lifecycle_status <> 'active' OR NEW.retired_utc IS NOT NULL OR NEW.superseded_by IS NOT NULL
BEGIN SELECT RAISE(ABORT, 'a configuration starts active'); END;
CREATE TRIGGER trg_vc_months_i BEFORE INSERT ON vehicle_config
WHEN (NEW.prod_from IS NOT NULL AND date(NEW.prod_from || '-01') IS NULL)
  OR (NEW.prod_to IS NOT NULL AND date(NEW.prod_to || '-01') IS NULL)
BEGIN SELECT RAISE(ABORT, 'invalid production month'); END;
CREATE TRIGGER trg_vc_months_u BEFORE UPDATE OF prod_from, prod_to ON vehicle_config
WHEN (NEW.prod_from IS NOT NULL AND date(NEW.prod_from || '-01') IS NULL)
  OR (NEW.prod_to IS NOT NULL AND date(NEW.prod_to || '-01') IS NULL)
BEGIN SELECT RAISE(ABORT, 'invalid production month'); END;
CREATE TRIGGER trg_vc_conflict BEFORE UPDATE OF record_status ON vehicle_config
WHEN NEW.record_status IN ('engine_accepted','published') AND EXISTS
     (SELECT 1 FROM snapshot_refs WHERE ca_id = NEW.ca_id AND conflict_open = 1 AND mapping_status = 'accepted')
BEGIN SELECT RAISE(ABORT, 'unresolved inventory conflict blocks promotion'); END;
CREATE TRIGGER trg_vc_conflict_i BEFORE INSERT ON vehicle_config
WHEN NEW.record_status IN ('engine_accepted','published') AND EXISTS
     (SELECT 1 FROM snapshot_refs WHERE ca_id = NEW.ca_id AND conflict_open = 1)
BEGIN SELECT RAISE(ABORT, 'unresolved inventory conflict blocks promotion'); END;

-- 4. Discontinuous Model-Year Applicability (GPT-R3-01: unique expression index, partial date, rights lineage)
CREATE TABLE vehicle_model_year_applicability (
  my_id INTEGER PRIMARY KEY,
  ca_id TEXT NOT NULL REFERENCES vehicle_config(ca_id) ON DELETE RESTRICT,
  model_year_code TEXT NOT NULL CHECK (model_year_code GLOB 'MY[0-9][0-9][0-9][0-9]' OR model_year_code GLOB 'MY[0-9][0-9][0-9][0-9].[0-9][0-9]'),
  model_year_num INTEGER NOT NULL CHECK (model_year_num BETWEEN 1990 AND 2099),
  fractional_tag TEXT CHECK (fractional_tag IS NULL OR fractional_tag GLOB '.[0-9][0-9]'),
  market TEXT CHECK (market IS NULL OR market IN ('AT','DE','IT','CH','EU')),
  source_date TEXT,
  source_date_precision TEXT NOT NULL DEFAULT 'unknown' CHECK (source_date_precision IN ('day','month','year','unknown')),
  retrieval_utc TEXT,
  evidence_ref TEXT NOT NULL CHECK (evidence_ref <> ''),
  artifact_ref TEXT REFERENCES evidence_artifacts(artifact_ref) ON DELETE RESTRICT,
  rights_status TEXT NOT NULL DEFAULT 'unknown' CHECK (rights_status IN ('open','attribution','research_only','restricted','unknown')),
  local_only INTEGER NOT NULL DEFAULT 1 CHECK (local_only IN (0,1)),
  CHECK (CAST(substr(model_year_code, 3, 4) AS INTEGER) = model_year_num),
  CHECK ((fractional_tag IS NULL AND length(model_year_code) = 6) OR (fractional_tag IS NOT NULL AND model_year_code = ('MY' || printf('%04d', model_year_num) || fractional_tag))),
  CHECK (CASE source_date_precision
    WHEN 'day' THEN source_date IS NOT NULL AND source_date GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]-[0-3][0-9]' AND date(source_date) IS source_date
    WHEN 'month' THEN source_date IS NOT NULL AND source_date GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]' AND date(source_date || '-01') IS (source_date || '-01')
    WHEN 'year' THEN source_date IS NOT NULL AND source_date GLOB '[0-9][0-9][0-9][0-9]'
    ELSE source_date IS NULL END),
  CHECK (rights_status NOT IN ('open','attribution') OR local_only = 1 OR artifact_ref IS NOT NULL)
);
CREATE UNIQUE INDEX idx_vmy_unique_ca_my_market ON vehicle_model_year_applicability (ca_id, model_year_code, COALESCE(market, 'ALL'));
CREATE TRIGGER trg_vmy_rights_i BEFORE INSERT ON vehicle_model_year_applicability
WHEN NEW.artifact_ref IS NOT NULL AND EXISTS (SELECT 1 FROM evidence_artifacts a WHERE a.artifact_ref = NEW.artifact_ref AND (instr('rest.unkn.rese.attr.open', substr(NEW.rights_status, 1, 4)) > instr('rest.unkn.rese.attr.open', substr(a.rights_status, 1, 4)) OR (a.local_only = 1 AND NEW.local_only = 0)))
BEGIN SELECT RAISE(ABORT, 'model-year rights exceed artifact rights'); END;
CREATE TRIGGER trg_vmy_rights_u BEFORE UPDATE ON vehicle_model_year_applicability
WHEN NEW.artifact_ref IS NOT NULL AND EXISTS (SELECT 1 FROM evidence_artifacts a WHERE a.artifact_ref = NEW.artifact_ref AND (instr('rest.unkn.rese.attr.open', substr(NEW.rights_status, 1, 4)) > instr('rest.unkn.rese.attr.open', substr(a.rights_status, 1, 4)) OR (a.local_only = 1 AND NEW.local_only = 0)))
BEGIN SELECT RAISE(ABORT, 'model-year rights exceed artifact rights'); END;

-- 5. Additive updates to existing production_interval (never populated from model_year)
ALTER TABLE production_interval ADD COLUMN artifact_ref TEXT REFERENCES evidence_artifacts(artifact_ref) ON DELETE RESTRICT;
CREATE TRIGGER trg_pi_rights_i BEFORE INSERT ON production_interval
WHEN (NEW.rights_status IN ('open','attribution') AND NEW.local_only = 0 AND NEW.artifact_ref IS NULL)
  OR (NEW.artifact_ref IS NOT NULL AND EXISTS (SELECT 1 FROM evidence_artifacts a WHERE a.artifact_ref = NEW.artifact_ref AND (instr('rest.unkn.rese.attr.open', substr(NEW.rights_status, 1, 4)) > instr('rest.unkn.rese.attr.open', substr(a.rights_status, 1, 4)) OR (a.local_only = 1 AND NEW.local_only = 0))))
BEGIN SELECT RAISE(ABORT, 'production_interval rights or artifact binding invalid'); END;
CREATE TRIGGER trg_pi_rights_u BEFORE UPDATE ON production_interval
WHEN (NEW.rights_status IN ('open','attribution') AND NEW.local_only = 0 AND NEW.artifact_ref IS NULL)
  OR (NEW.artifact_ref IS NOT NULL AND EXISTS (SELECT 1 FROM evidence_artifacts a WHERE a.artifact_ref = NEW.artifact_ref AND (instr('rest.unkn.rese.attr.open', substr(NEW.rights_status, 1, 4)) > instr('rest.unkn.rese.attr.open', substr(a.rights_status, 1, 4)) OR (a.local_only = 1 AND NEW.local_only = 0))))
BEGIN SELECT RAISE(ABORT, 'production_interval rights or artifact binding invalid'); END;

-- 6. Legacy Identifier & Alias Registry (GPT-R3-02: INSERT+UPDATE invariants, per-record owner receipt, immutable history)
CREATE TABLE owner_approval_receipts (
  receipt_ref TEXT PRIMARY KEY CHECK (trim(receipt_ref) <> ''),
  scope_type TEXT NOT NULL CHECK (scope_type IN ('alias_individual_approval','identity_restoration','policy_exception')),
  target_key TEXT NOT NULL CHECK (trim(target_key) <> ''),
  approved_by TEXT NOT NULL CHECK (approved_by GLOB 'owner:*' AND length(approved_by) > 6),
  approved_utc TEXT NOT NULL CHECK (approved_utc GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]-[0-3][0-9]T[0-2][0-9]:[0-5][0-9]:[0-5][0-9]Z'),
  rationale TEXT NOT NULL CHECK (trim(rationale) <> '')
);
CREATE TRIGGER trg_oar_no_update BEFORE UPDATE ON owner_approval_receipts BEGIN SELECT RAISE(ABORT, 'owner_approval_receipts are append-only'); END;
CREATE TRIGGER trg_oar_no_delete BEFORE DELETE ON owner_approval_receipts BEGIN SELECT RAISE(ABORT, 'owner_approval_receipts are append-only'); END;

CREATE TABLE config_id_aliases (
  legacy_config_id TEXT PRIMARY KEY CHECK (legacy_config_id <> ''),
  legacy_ca_id TEXT REFERENCES ca_issuance(ca_id) ON DELETE RESTRICT,
  surviving_ca_id TEXT REFERENCES vehicle_config(ca_id) ON DELETE RESTRICT,
  relationship TEXT NOT NULL CHECK (relationship IN ('VERIFIED_EXACT_DUPLICATE','SAME_TECHNICAL_CONFIGURATION','DISTINCT_COMMERCIAL_VERSION','HISTORICAL_PREDECESSOR','TECHNICAL_SUCCESSOR','INCORRECT_PRIOR_CONSOLIDATION','UNRESOLVED')),
  commercial_equivalence_verified INTEGER NOT NULL DEFAULT 0 CHECK (commercial_equivalence_verified IN (0,1)),
  auto_resolve INTEGER NOT NULL DEFAULT 0 CHECK (auto_resolve IN (0,1)),
  approval_status TEXT NOT NULL DEFAULT 'pending' CHECK (approval_status IN ('pending','approved','rejected','informational')),
  approved_by TEXT,
  approved_utc TEXT,
  approval_receipt_ref TEXT REFERENCES owner_approval_receipts(receipt_ref) ON DELETE RESTRICT,
  evidence_refs_json TEXT NOT NULL CHECK (evidence_refs_json <> '' AND json_valid(evidence_refs_json) = 1),
  artifact_ref TEXT REFERENCES evidence_artifacts(artifact_ref) ON DELETE RESTRICT,
  rights_status TEXT NOT NULL DEFAULT 'unknown' CHECK (rights_status IN ('open','attribution','research_only','restricted','unknown')),
  local_only INTEGER NOT NULL DEFAULT 1 CHECK (local_only IN (0,1)),
  reason TEXT NOT NULL CHECK (trim(reason) <> ''),
  CHECK (legacy_ca_id IS NULL OR surviving_ca_id IS NULL OR legacy_ca_id <> surviving_ca_id),
  CHECK (approval_status <> 'approved' OR (relationship = 'VERIFIED_EXACT_DUPLICATE' AND commercial_equivalence_verified = 1 AND surviving_ca_id IS NOT NULL AND approved_by IS NOT NULL AND approved_utc IS NOT NULL AND approval_receipt_ref IS NOT NULL)),
  CHECK (auto_resolve = 0 OR (relationship = 'VERIFIED_EXACT_DUPLICATE' AND commercial_equivalence_verified = 1 AND approval_status = 'approved' AND surviving_ca_id IS NOT NULL AND approved_by IS NOT NULL AND approved_utc IS NOT NULL AND approval_receipt_ref IS NOT NULL)),
  CHECK (rights_status NOT IN ('open','attribution') OR local_only = 1 OR artifact_ref IS NOT NULL)
);
CREATE UNIQUE INDEX idx_alias_single_auto_per_legacy_ca ON config_id_aliases (legacy_ca_id) WHERE legacy_ca_id IS NOT NULL AND auto_resolve = 1;

CREATE TABLE config_id_alias_events (
  event_id INTEGER PRIMARY KEY,
  legacy_config_id TEXT NOT NULL REFERENCES config_id_aliases(legacy_config_id) ON DELETE RESTRICT,
  action TEXT NOT NULL CHECK (action IN ('INSERT','UPDATE')),
  old_approval_status TEXT,
  new_approval_status TEXT NOT NULL,
  old_auto_resolve INTEGER,
  new_auto_resolve INTEGER NOT NULL,
  relationship TEXT NOT NULL,
  surviving_ca_id TEXT,
  approved_by TEXT,
  approved_utc TEXT,
  approval_receipt_ref TEXT,
  reason TEXT NOT NULL,
  recorded_utc TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);
CREATE TRIGGER trg_alias_events_no_update BEFORE UPDATE ON config_id_alias_events BEGIN SELECT RAISE(ABORT, 'config_id_alias_events are append-only'); END;
CREATE TRIGGER trg_alias_events_no_delete BEFORE DELETE ON config_id_alias_events BEGIN SELECT RAISE(ABORT, 'config_id_alias_events are append-only'); END;
CREATE TRIGGER trg_alias_no_delete BEFORE DELETE ON config_id_aliases BEGIN SELECT RAISE(ABORT, 'aliases are never deleted; set approval_status=rejected'); END;
CREATE TRIGGER trg_alias_immutable_id BEFORE UPDATE OF legacy_config_id ON config_id_aliases WHEN NEW.legacy_config_id IS NOT OLD.legacy_config_id BEGIN SELECT RAISE(ABORT, 'legacy_config_id is immutable'); END;

CREATE TRIGGER trg_alias_validate_i BEFORE INSERT ON config_id_aliases
WHEN (NEW.approval_status <> 'rejected' AND NEW.surviving_ca_id IS NOT NULL AND (
    EXISTS (SELECT 1 FROM config_id_aliases a WHERE a.approval_status <> 'rejected' AND a.legacy_ca_id = NEW.surviving_ca_id AND a.surviving_ca_id IS NOT NULL)
    OR (NEW.legacy_ca_id IS NOT NULL AND EXISTS (SELECT 1 FROM config_id_aliases a WHERE a.approval_status <> 'rejected' AND a.surviving_ca_id = NEW.legacy_ca_id))
    OR (NEW.legacy_ca_id IS NOT NULL AND EXISTS (SELECT 1 FROM config_id_aliases a WHERE a.approval_status <> 'rejected' AND a.legacy_ca_id = NEW.legacy_ca_id AND a.surviving_ca_id IS NOT NULL AND a.surviving_ca_id <> NEW.surviving_ca_id))
    OR NOT EXISTS (SELECT 1 FROM vehicle_config v WHERE v.ca_id = NEW.surviving_ca_id AND v.lifecycle_status = 'active')))
  OR (NEW.approval_status = 'approved' AND NOT EXISTS (SELECT 1 FROM owner_approval_receipts r WHERE r.receipt_ref = NEW.approval_receipt_ref AND r.scope_type = 'alias_individual_approval' AND r.target_key = NEW.legacy_config_id AND r.approved_by = NEW.approved_by AND r.approved_utc = NEW.approved_utc))
  OR (NEW.artifact_ref IS NOT NULL AND EXISTS (SELECT 1 FROM evidence_artifacts a WHERE a.artifact_ref = NEW.artifact_ref AND (instr('rest.unkn.rese.attr.open', substr(NEW.rights_status, 1, 4)) > instr('rest.unkn.rese.attr.open', substr(a.rights_status, 1, 4)) OR (a.local_only = 1 AND NEW.local_only = 0))))
BEGIN SELECT RAISE(ABORT, 'invalid alias graph, retired target, missing individual receipt, or rights violation'); END;

CREATE TRIGGER trg_alias_validate_u BEFORE UPDATE ON config_id_aliases
WHEN (NEW.approval_status <> 'rejected' AND NEW.surviving_ca_id IS NOT NULL AND (
    EXISTS (SELECT 1 FROM config_id_aliases a WHERE a.legacy_config_id <> OLD.legacy_config_id AND a.approval_status <> 'rejected' AND a.legacy_ca_id = NEW.surviving_ca_id AND a.surviving_ca_id IS NOT NULL)
    OR (NEW.legacy_ca_id IS NOT NULL AND EXISTS (SELECT 1 FROM config_id_aliases a WHERE a.legacy_config_id <> OLD.legacy_config_id AND a.approval_status <> 'rejected' AND a.surviving_ca_id = NEW.legacy_ca_id))
    OR (NEW.legacy_ca_id IS NOT NULL AND EXISTS (SELECT 1 FROM config_id_aliases a WHERE a.legacy_config_id <> OLD.legacy_config_id AND a.approval_status <> 'rejected' AND a.legacy_ca_id = NEW.legacy_ca_id AND a.surviving_ca_id IS NOT NULL AND a.surviving_ca_id <> NEW.surviving_ca_id))
    OR NOT EXISTS (SELECT 1 FROM vehicle_config v WHERE v.ca_id = NEW.surviving_ca_id AND v.lifecycle_status = 'active')))
  OR (NEW.approval_status = 'approved' AND NOT EXISTS (SELECT 1 FROM owner_approval_receipts r WHERE r.receipt_ref = NEW.approval_receipt_ref AND r.scope_type = 'alias_individual_approval' AND r.target_key = NEW.legacy_config_id AND r.approved_by = NEW.approved_by AND r.approved_utc = NEW.approved_utc))
  OR (NEW.artifact_ref IS NOT NULL AND EXISTS (SELECT 1 FROM evidence_artifacts a WHERE a.artifact_ref = NEW.artifact_ref AND (instr('rest.unkn.rese.attr.open', substr(NEW.rights_status, 1, 4)) > instr('rest.unkn.rese.attr.open', substr(a.rights_status, 1, 4)) OR (a.local_only = 1 AND NEW.local_only = 0))))
BEGIN SELECT RAISE(ABORT, 'invalid alias update: graph cycle/chain, multiple targets, retired target, missing receipt, or rights'); END;

CREATE TRIGGER trg_vc_no_retire_with_active_alias BEFORE UPDATE OF lifecycle_status ON vehicle_config
WHEN NEW.lifecycle_status <> 'active' AND EXISTS (SELECT 1 FROM config_id_aliases a WHERE a.surviving_ca_id = OLD.ca_id AND a.approval_status = 'approved' AND a.auto_resolve = 1)
BEGIN SELECT RAISE(ABORT, 'cannot retire/supersede vehicle_config with active auto-resolving aliases'); END;

CREATE TRIGGER trg_alias_audit_i AFTER INSERT ON config_id_aliases
BEGIN
  INSERT INTO config_id_alias_events (legacy_config_id, action, old_approval_status, new_approval_status, old_auto_resolve, new_auto_resolve, relationship, surviving_ca_id, approved_by, approved_utc, approval_receipt_ref, reason)
  VALUES (NEW.legacy_config_id, 'INSERT', NULL, NEW.approval_status, NULL, NEW.auto_resolve, NEW.relationship, NEW.surviving_ca_id, NEW.approved_by, NEW.approved_utc, NEW.approval_receipt_ref, NEW.reason);
END;
CREATE TRIGGER trg_alias_audit_u AFTER UPDATE ON config_id_aliases
BEGIN
  INSERT INTO config_id_alias_events (legacy_config_id, action, old_approval_status, new_approval_status, old_auto_resolve, new_auto_resolve, relationship, surviving_ca_id, approved_by, approved_utc, approval_receipt_ref, reason)
  VALUES (NEW.legacy_config_id, 'UPDATE', OLD.approval_status, NEW.approval_status, OLD.auto_resolve, NEW.auto_resolve, NEW.relationship, NEW.surviving_ca_id, NEW.approved_by, NEW.approved_utc, NEW.approval_receipt_ref, NEW.reason);
END;

-- 7. Additive updates to existing commercial_versions & commercial_technical_links (GPT-R3-03/04/08)
ALTER TABLE commercial_versions ADD COLUMN equipment_pack TEXT;
ALTER TABLE commercial_versions ADD COLUMN oem_order_code TEXT;
ALTER TABLE commercial_technical_links ADD COLUMN rights_status TEXT NOT NULL DEFAULT 'unknown' CHECK (rights_status IN ('open','attribution','research_only','restricted','unknown'));
ALTER TABLE commercial_technical_links ADD COLUMN local_only INTEGER NOT NULL DEFAULT 1 CHECK (local_only IN (0,1));
ALTER TABLE commercial_technical_links ADD COLUMN artifact_ref TEXT REFERENCES evidence_artifacts(artifact_ref) ON DELETE RESTRICT;
ALTER TABLE commercial_technical_links ADD COLUMN observed_at TEXT;
CREATE UNIQUE INDEX idx_ctl_unique_window ON commercial_technical_links (commercial_id, ca_id, market, COALESCE(effective_from, ''));
CREATE UNIQUE INDEX idx_ctl_composite_fk ON commercial_technical_links (link_id, commercial_id, ca_id, market);

CREATE TRIGGER trg_ctl_validate_i BEFORE INSERT ON commercial_technical_links
WHEN NEW.market NOT IN ('AT','DE','IT','CH')
  OR (NEW.rights_status IN ('open','attribution') AND NEW.local_only = 0 AND NEW.artifact_ref IS NULL)
  OR (NEW.artifact_ref IS NOT NULL AND EXISTS (SELECT 1 FROM evidence_artifacts a WHERE a.artifact_ref = NEW.artifact_ref AND (instr('rest.unkn.rese.attr.open', substr(NEW.rights_status, 1, 4)) > instr('rest.unkn.rese.attr.open', substr(a.rights_status, 1, 4)) OR (a.local_only = 1 AND NEW.local_only = 0))))
BEGIN SELECT RAISE(ABORT, 'commercial link market or rights binding invalid'); END;
CREATE TRIGGER trg_ctl_validate_u BEFORE UPDATE ON commercial_technical_links
WHEN NEW.market NOT IN ('AT','DE','IT','CH')
  OR (NEW.rights_status IN ('open','attribution') AND NEW.local_only = 0 AND NEW.artifact_ref IS NULL)
  OR (NEW.artifact_ref IS NOT NULL AND EXISTS (SELECT 1 FROM evidence_artifacts a WHERE a.artifact_ref = NEW.artifact_ref AND (instr('rest.unkn.rese.attr.open', substr(NEW.rights_status, 1, 4)) > instr('rest.unkn.rese.attr.open', substr(a.rights_status, 1, 4)) OR (a.local_only = 1 AND NEW.local_only = 0))))
BEGIN SELECT RAISE(ABORT, 'commercial link market or rights binding invalid'); END;

CREATE TRIGGER trg_ctl_no_overlap_i BEFORE INSERT ON commercial_technical_links
WHEN NEW.match_status = 'accepted' AND EXISTS (
  SELECT 1 FROM commercial_technical_links l
  WHERE l.commercial_id = NEW.commercial_id AND l.market = NEW.market AND l.match_status = 'accepted'
    AND COALESCE(l.effective_from, '0001-01-01') <= COALESCE(NEW.effective_to, '9999-12-31')
    AND COALESCE(NEW.effective_from, '0001-01-01') <= COALESCE(l.effective_to, '9999-12-31'))
BEGIN SELECT RAISE(ABORT, 'overlapping accepted commercial_technical_links window for (commercial_id, market)'); END;
CREATE TRIGGER trg_ctl_no_overlap_u BEFORE UPDATE ON commercial_technical_links
WHEN NEW.match_status = 'accepted' AND EXISTS (
  SELECT 1 FROM commercial_technical_links l
  WHERE l.link_id <> OLD.link_id AND l.commercial_id = NEW.commercial_id AND l.market = NEW.market AND l.match_status = 'accepted'
    AND COALESCE(l.effective_from, '0001-01-01') <= COALESCE(NEW.effective_to, '9999-12-31')
    AND COALESCE(NEW.effective_from, '0001-01-01') <= COALESCE(l.effective_to, '9999-12-31'))
BEGIN SELECT RAISE(ABORT, 'overlapping accepted commercial_technical_links window for (commercial_id, market)'); END;

-- 8. Per-Market Lifecycle at Commercial Offering Granularity (GPT-R3-04 & GPT-R3-05)
CREATE TABLE market_lifecycle_status (
  lifecycle_id INTEGER PRIMARY KEY,
  ca_id TEXT NOT NULL REFERENCES vehicle_config(ca_id) ON DELETE RESTRICT,
  commercial_id INTEGER REFERENCES commercial_versions(commercial_id) ON DELETE RESTRICT,
  link_id INTEGER REFERENCES commercial_technical_links(link_id) ON DELETE RESTRICT,
  market TEXT NOT NULL CHECK (market IN ('AT','DE','IT','CH')),
  lifecycle_state TEXT NOT NULL CHECK (lifecycle_state IN ('ORDERABLE_NEW','DEALER_STOCK_ONLY','DISCONTINUED','USED_MARKET_ONLY','ANNOUNCED_NOT_ORDERABLE','NOT_SOLD_IN_MARKET','UNKNOWN')),
  queue_disposition TEXT NOT NULL CHECK (queue_disposition IN ('OUT_OF_SCOPE','IDENTITY_UNRESOLVED','DUPLICATE_REVIEW','HISTORICAL_ONLY','DISCONTINUED','USED_ONLY','STOCK_ONLY','NOT_SOLD_IN_MARKET','UPCOMING','MARKET_UNKNOWN','PRICE_ON_REQUEST','CURRENT_PRICE_VERIFIED','CURRENT_PRICE_CONFLICTING','CURRENT_PRICE_UNVERIFIED','CURRENT_PRICE_MISSING')),
  secondary_blockers_json TEXT NOT NULL DEFAULT '[]' CHECK (json_valid(secondary_blockers_json) = 1),
  evidence_date TEXT,
  evidence_date_precision TEXT NOT NULL DEFAULT 'unknown' CHECK (evidence_date_precision IN ('day','month','year','unknown')),
  retrieval_utc TEXT,
  evidence_ref TEXT NOT NULL CHECK (evidence_ref <> ''),
  artifact_ref TEXT REFERENCES evidence_artifacts(artifact_ref) ON DELETE RESTRICT,
  rights_status TEXT NOT NULL DEFAULT 'unknown' CHECK (rights_status IN ('open','attribution','research_only','restricted','unknown')),
  local_only INTEGER NOT NULL DEFAULT 1 CHECK (local_only IN (0,1)),
  FOREIGN KEY (link_id, commercial_id, ca_id, market) REFERENCES commercial_technical_links (link_id, commercial_id, ca_id, market) ON DELETE RESTRICT,
  CHECK ((commercial_id IS NULL) = (link_id IS NULL)),
  CHECK (lifecycle_state <> 'ORDERABLE_NEW' OR (commercial_id IS NOT NULL AND link_id IS NOT NULL AND evidence_date_precision = 'day' AND evidence_date IS NOT NULL)),
  CHECK (lifecycle_state = 'UNKNOWN' OR evidence_date_precision <> 'unknown'),
  CHECK (CASE evidence_date_precision
    WHEN 'day' THEN evidence_date IS NOT NULL AND evidence_date GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]-[0-3][0-9]' AND date(evidence_date) IS evidence_date
    WHEN 'month' THEN evidence_date IS NOT NULL AND evidence_date GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]' AND date(evidence_date || '-01') IS (evidence_date || '-01')
    WHEN 'year' THEN evidence_date IS NOT NULL AND evidence_date GLOB '[0-9][0-9][0-9][0-9]'
    ELSE evidence_date IS NULL END),
  CHECK (rights_status NOT IN ('open','attribution') OR local_only = 1 OR artifact_ref IS NOT NULL)
);
CREATE UNIQUE INDEX idx_mls_offering ON market_lifecycle_status (ca_id, COALESCE(commercial_id, -1), market);
CREATE TRIGGER trg_mls_validate_i BEFORE INSERT ON market_lifecycle_status
WHEN (NEW.lifecycle_state = 'ORDERABLE_NEW' AND NOT EXISTS (SELECT 1 FROM commercial_technical_links l WHERE l.link_id = NEW.link_id AND l.match_status = 'accepted'))
  OR (NEW.artifact_ref IS NOT NULL AND EXISTS (SELECT 1 FROM evidence_artifacts a WHERE a.artifact_ref = NEW.artifact_ref AND (instr('rest.unkn.rese.attr.open', substr(NEW.rights_status, 1, 4)) > instr('rest.unkn.rese.attr.open', substr(a.rights_status, 1, 4)) OR (a.local_only = 1 AND NEW.local_only = 0))))
BEGIN SELECT RAISE(ABORT, 'market_lifecycle_status requires accepted link for ORDERABLE_NEW and valid rights'); END;
CREATE TRIGGER trg_mls_validate_u BEFORE UPDATE ON market_lifecycle_status
WHEN (NEW.lifecycle_state = 'ORDERABLE_NEW' AND NOT EXISTS (SELECT 1 FROM commercial_technical_links l WHERE l.link_id = NEW.link_id AND l.match_status = 'accepted'))
  OR (NEW.artifact_ref IS NOT NULL AND EXISTS (SELECT 1 FROM evidence_artifacts a WHERE a.artifact_ref = NEW.artifact_ref AND (instr('rest.unkn.rese.attr.open', substr(NEW.rights_status, 1, 4)) > instr('rest.unkn.rese.attr.open', substr(a.rights_status, 1, 4)) OR (a.local_only = 1 AND NEW.local_only = 0))))
BEGIN SELECT RAISE(ABORT, 'market_lifecycle_status update violates accepted link or rights'); END;
CREATE TRIGGER trg_ctl_guard_orderable_u BEFORE UPDATE ON commercial_technical_links
WHEN NEW.match_status <> 'accepted' AND EXISTS (SELECT 1 FROM market_lifecycle_status m WHERE m.link_id = OLD.link_id AND m.lifecycle_state = 'ORDERABLE_NEW')
BEGIN SELECT RAISE(ABORT, 'cannot unaccept link referenced by ORDERABLE_NEW lifecycle row'); END;

-- 9A. Price Structure 1: Local OEM List & Starting-From Offers (GPT-R3-03/04/05)
CREATE TABLE local_oem_price_offers (
  offer_id INTEGER PRIMARY KEY,
  ca_id TEXT NOT NULL REFERENCES vehicle_config(ca_id) ON DELETE RESTRICT,
  commercial_id INTEGER NOT NULL REFERENCES commercial_versions(commercial_id) ON DELETE RESTRICT,
  link_id INTEGER NOT NULL REFERENCES commercial_technical_links(link_id) ON DELETE RESTRICT,
  market TEXT NOT NULL CHECK (market IN ('AT','DE','IT','CH')),
  price_kind TEXT NOT NULL CHECK (price_kind IN ('exact_trim_list','starting_from_ab','model_starting_ab_model')),
  currency TEXT NOT NULL CHECK (currency = 'EUR'),
  gross_amount_minor INTEGER NOT NULL CHECK (gross_amount_minor > 0),
  net_amount_minor INTEGER CHECK (net_amount_minor IS NULL OR net_amount_minor > 0),
  tax_basis TEXT NOT NULL CHECK (tax_basis IN ('incl_vat_and_nova','incl_vat','unknown')),
  price_date TEXT NOT NULL,
  price_date_precision TEXT NOT NULL DEFAULT 'day' CHECK (price_date_precision IN ('day','month','year')),
  valid_to TEXT CHECK (valid_to IS NULL OR date(valid_to) IS valid_to),
  verification_status TEXT NOT NULL CHECK (verification_status IN ('verified_primary','unverified_candidate','conflicting')),
  source_url TEXT NOT NULL CHECK (source_url <> ''),
  source_sha256 TEXT CHECK (source_sha256 IS NULL OR length(source_sha256) = 64),
  retrieval_utc TEXT NOT NULL CHECK (retrieval_utc <> ''),
  quote_excerpt TEXT NOT NULL CHECK (quote_excerpt <> ''),
  evidence_ref TEXT NOT NULL CHECK (evidence_ref <> ''),
  artifact_ref TEXT REFERENCES evidence_artifacts(artifact_ref) ON DELETE RESTRICT,
  rights_status TEXT NOT NULL CHECK (rights_status IN ('open','attribution','research_only','restricted','unknown')),
  local_only INTEGER NOT NULL DEFAULT 1 CHECK (local_only IN (0,1)),
  is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0,1)),
  superseded_by_offer_id INTEGER REFERENCES local_oem_price_offers(offer_id) ON DELETE RESTRICT,
  FOREIGN KEY (link_id, commercial_id, ca_id, market) REFERENCES commercial_technical_links (link_id, commercial_id, ca_id, market) ON DELETE RESTRICT,
  CHECK (CASE price_date_precision
    WHEN 'day' THEN price_date GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]-[0-3][0-9]' AND date(price_date) IS price_date
    WHEN 'month' THEN price_date GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]' AND date(price_date || '-01') IS (price_date || '-01')
    ELSE price_date GLOB '[0-9][0-9][0-9][0-9]' END),
  CHECK (rights_status NOT IN ('open','attribution') OR local_only = 1 OR artifact_ref IS NOT NULL)
);

CREATE TRIGGER trg_lopo_validate_i BEFORE INSERT ON local_oem_price_offers
WHEN NOT EXISTS (
    SELECT 1 FROM commercial_technical_links l
    WHERE l.link_id = NEW.link_id AND l.commercial_id = NEW.commercial_id
      AND l.ca_id = NEW.ca_id AND l.market = NEW.market AND l.match_status = 'accepted'
      AND (l.effective_from IS NULL OR (CASE NEW.price_date_precision WHEN 'day' THEN NEW.price_date WHEN 'month' THEN date(NEW.price_date || '-01', '+1 month', '-1 day') ELSE NEW.price_date || '-12-31' END) >= l.effective_from)
      AND (l.effective_to IS NULL OR (CASE NEW.price_date_precision WHEN 'day' THEN NEW.price_date WHEN 'month' THEN NEW.price_date || '-01' ELSE NEW.price_date || '-01-01' END) <= l.effective_to))
  OR (NEW.artifact_ref IS NOT NULL AND EXISTS (SELECT 1 FROM evidence_artifacts a WHERE a.artifact_ref = NEW.artifact_ref AND (instr('rest.unkn.rese.attr.open', substr(NEW.rights_status, 1, 4)) > instr('rest.unkn.rese.attr.open', substr(a.rights_status, 1, 4)) OR (a.local_only = 1 AND NEW.local_only = 0) OR (NEW.source_sha256 IS NOT NULL AND a.sha256 <> NEW.source_sha256))))
BEGIN SELECT RAISE(ABORT, 'offer rejected: invalid/out-of-window commercial_technical_links or rights/hash violation'); END;

CREATE TRIGGER trg_lopo_validate_u BEFORE UPDATE ON local_oem_price_offers
WHEN NOT EXISTS (
    SELECT 1 FROM commercial_technical_links l
    WHERE l.link_id = NEW.link_id AND l.commercial_id = NEW.commercial_id
      AND l.ca_id = NEW.ca_id AND l.market = NEW.market AND l.match_status = 'accepted'
      AND (l.effective_from IS NULL OR (CASE NEW.price_date_precision WHEN 'day' THEN NEW.price_date WHEN 'month' THEN date(NEW.price_date || '-01', '+1 month', '-1 day') ELSE NEW.price_date || '-12-31' END) >= l.effective_from)
      AND (l.effective_to IS NULL OR (CASE NEW.price_date_precision WHEN 'day' THEN NEW.price_date WHEN 'month' THEN NEW.price_date || '-01' ELSE NEW.price_date || '-01-01' END) <= l.effective_to))
  OR (NEW.artifact_ref IS NOT NULL AND EXISTS (SELECT 1 FROM evidence_artifacts a WHERE a.artifact_ref = NEW.artifact_ref AND (instr('rest.unkn.rese.attr.open', substr(NEW.rights_status, 1, 4)) > instr('rest.unkn.rese.attr.open', substr(a.rights_status, 1, 4)) OR (a.local_only = 1 AND NEW.local_only = 0) OR (NEW.source_sha256 IS NOT NULL AND a.sha256 <> NEW.source_sha256))))
BEGIN SELECT RAISE(ABORT, 'offer update rejected: invalid/out-of-window commercial link or rights/hash violation'); END;

CREATE TRIGGER trg_ctl_guard_active_offers_u BEFORE UPDATE ON commercial_technical_links
WHEN EXISTS (
  SELECT 1 FROM local_oem_price_offers o WHERE o.link_id = OLD.link_id AND o.is_active = 1 AND (
    NEW.link_id <> OLD.link_id OR NEW.match_status <> 'accepted'
    OR NEW.commercial_id <> OLD.commercial_id OR NEW.ca_id <> OLD.ca_id OR NEW.market <> OLD.market
    OR (NEW.effective_from IS NOT NULL AND (CASE o.price_date_precision WHEN 'day' THEN o.price_date WHEN 'month' THEN date(o.price_date || '-01', '+1 month', '-1 day') ELSE o.price_date || '-12-31' END) < NEW.effective_from)
    OR (NEW.effective_to IS NOT NULL AND (CASE o.price_date_precision WHEN 'day' THEN o.price_date WHEN 'month' THEN o.price_date || '-01' ELSE o.price_date || '-01-01' END) > NEW.effective_to)))
BEGIN SELECT RAISE(ABORT, 'cannot invalidate or narrow commercial_technical_links with active offers'); END;

-- 9B. Price Structure 2: Isolated Foreign BDP References (no rights/local_only leakage from source offer or artifact)
CREATE TABLE foreign_bdp_references (
  bdp_id INTEGER PRIMARY KEY,
  ca_id TEXT NOT NULL REFERENCES vehicle_config(ca_id) ON DELETE RESTRICT,
  commercial_id INTEGER REFERENCES commercial_versions(commercial_id) ON DELETE RESTRICT,
  link_id INTEGER REFERENCES commercial_technical_links(link_id) ON DELETE RESTRICT,
  source_country TEXT NOT NULL CHECK (source_country IN ('DE','IT')),
  target_country TEXT NOT NULL CHECK (target_country IN ('AT','DE','IT')),
  original_amount_minor INTEGER NOT NULL CHECK (original_amount_minor > 0),
  original_currency TEXT NOT NULL CHECK (original_currency GLOB '[A-Z][A-Z][A-Z]'),
  original_tax_basis TEXT NOT NULL CHECK (original_tax_basis IN ('incl_19pct_de_vat','incl_22pct_it_vat','incl_vat','excl_vat','unknown')),
  price_date TEXT NOT NULL,
  price_date_precision TEXT NOT NULL DEFAULT 'day' CHECK (price_date_precision IN ('day','month','year')),
  retrieval_utc TEXT NOT NULL CHECK (retrieval_utc <> ''),
  source_offer_id INTEGER REFERENCES local_oem_price_offers(offer_id) ON DELETE RESTRICT,
  source_evidence_ref TEXT NOT NULL CHECK (source_evidence_ref <> ''),
  artifact_ref TEXT REFERENCES evidence_artifacts(artifact_ref) ON DELETE RESTRICT,
  rights_status TEXT NOT NULL DEFAULT 'unknown' CHECK (rights_status IN ('open','attribution','research_only','restricted','unknown')),
  local_only INTEGER NOT NULL DEFAULT 1 CHECK (local_only IN (0,1)),
  derivation_method TEXT NOT NULL CHECK (derivation_method IN ('de_else_it_list_fallback_v1')),
  verification_status TEXT NOT NULL CHECK (verification_status IN ('unverified_foreign_reference','verified_source_foreign_reference')),
  FOREIGN KEY (link_id, commercial_id, ca_id, source_country) REFERENCES commercial_technical_links (link_id, commercial_id, ca_id, market) ON DELETE RESTRICT,
  CHECK (source_country <> target_country),
  CHECK ((commercial_id IS NULL) = (link_id IS NULL)),
  CHECK (CASE price_date_precision
    WHEN 'day' THEN price_date GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]-[0-3][0-9]' AND date(price_date) IS price_date
    WHEN 'month' THEN price_date GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]' AND date(price_date || '-01') IS (price_date || '-01')
    ELSE price_date GLOB '[0-9][0-9][0-9][0-9]' END),
  CHECK (rights_status NOT IN ('open','attribution') OR local_only = 1 OR artifact_ref IS NOT NULL)
);

CREATE TRIGGER trg_bdp_validate_i BEFORE INSERT ON foreign_bdp_references
WHEN (NEW.link_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM commercial_technical_links l WHERE l.link_id = NEW.link_id AND l.match_status = 'accepted'))
  OR (NEW.artifact_ref IS NOT NULL AND EXISTS (SELECT 1 FROM evidence_artifacts a WHERE a.artifact_ref = NEW.artifact_ref AND (instr('rest.unkn.rese.attr.open', substr(NEW.rights_status, 1, 4)) > instr('rest.unkn.rese.attr.open', substr(a.rights_status, 1, 4)) OR (a.local_only = 1 AND NEW.local_only = 0))))
  OR (NEW.source_offer_id IS NOT NULL AND EXISTS (SELECT 1 FROM local_oem_price_offers o WHERE o.offer_id = NEW.source_offer_id AND (o.ca_id <> NEW.ca_id OR o.market <> NEW.source_country OR (NEW.commercial_id IS NOT NULL AND o.commercial_id <> NEW.commercial_id) OR instr('rest.unkn.rese.attr.open', substr(NEW.rights_status, 1, 4)) > instr('rest.unkn.rese.attr.open', substr(o.rights_status, 1, 4)) OR (o.local_only = 1 AND NEW.local_only = 0))))
BEGIN SELECT RAISE(ABORT, 'foreign_bdp_references violates link, rights, or source offer containment'); END;

CREATE TRIGGER trg_bdp_validate_u BEFORE UPDATE ON foreign_bdp_references
WHEN (NEW.link_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM commercial_technical_links l WHERE l.link_id = NEW.link_id AND l.match_status = 'accepted'))
  OR (NEW.artifact_ref IS NOT NULL AND EXISTS (SELECT 1 FROM evidence_artifacts a WHERE a.artifact_ref = NEW.artifact_ref AND (instr('rest.unkn.rese.attr.open', substr(NEW.rights_status, 1, 4)) > instr('rest.unkn.rese.attr.open', substr(a.rights_status, 1, 4)) OR (a.local_only = 1 AND NEW.local_only = 0))))
  OR (NEW.source_offer_id IS NOT NULL AND EXISTS (SELECT 1 FROM local_oem_price_offers o WHERE o.offer_id = NEW.source_offer_id AND (o.ca_id <> NEW.ca_id OR o.market <> NEW.source_country OR (NEW.commercial_id IS NOT NULL AND o.commercial_id <> NEW.commercial_id) OR instr('rest.unkn.rese.attr.open', substr(NEW.rights_status, 1, 4)) > instr('rest.unkn.rese.attr.open', substr(o.rights_status, 1, 4)) OR (o.local_only = 1 AND NEW.local_only = 0))))
BEGIN SELECT RAISE(ABORT, 'foreign_bdp_references update violates link, rights, or source offer containment'); END;

CREATE TRIGGER trg_lopo_guard_bdp_rights_u BEFORE UPDATE OF rights_status, local_only ON local_oem_price_offers
WHEN EXISTS (
  SELECT 1 FROM foreign_bdp_references b WHERE b.source_offer_id = OLD.offer_id AND (
    instr('rest.unkn.rese.attr.open', substr(b.rights_status, 1, 4)) > instr('rest.unkn.rese.attr.open', substr(NEW.rights_status, 1, 4))
    OR (NEW.local_only = 1 AND b.local_only = 0)))
BEGIN SELECT RAISE(ABORT, 'cannot restrict offer referenced by wider foreign_bdp_references'); END;

-- 9C. Price Structure 3: Historical OEM Prices (supports partial & undated observations; never promoted to prefill)
CREATE TABLE historical_oem_prices (
  hist_price_id INTEGER PRIMARY KEY,
  ca_id TEXT NOT NULL REFERENCES vehicle_config(ca_id) ON DELETE RESTRICT,
  commercial_id INTEGER REFERENCES commercial_versions(commercial_id) ON DELETE RESTRICT,
  market TEXT NOT NULL CHECK (market GLOB '[A-Z][A-Z]'),
  currency TEXT NOT NULL CHECK (currency GLOB '[A-Z][A-Z][A-Z]'),
  gross_amount_minor INTEGER NOT NULL CHECK (gross_amount_minor > 0),
  tax_basis TEXT NOT NULL,
  price_date TEXT,
  price_date_precision TEXT NOT NULL DEFAULT 'unknown' CHECK (price_date_precision IN ('day','month','year','unknown')),
  retrieval_utc TEXT,
  source_evidence_ref TEXT NOT NULL CHECK (source_evidence_ref <> ''),
  artifact_ref TEXT REFERENCES evidence_artifacts(artifact_ref) ON DELETE RESTRICT,
  rights_status TEXT NOT NULL DEFAULT 'unknown' CHECK (rights_status IN ('open','attribution','research_only','restricted','unknown')),
  local_only INTEGER NOT NULL DEFAULT 1 CHECK (local_only IN (0,1)),
  CHECK (CASE price_date_precision
    WHEN 'day' THEN price_date IS NOT NULL AND price_date GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]-[0-3][0-9]' AND date(price_date) IS price_date
    WHEN 'month' THEN price_date IS NOT NULL AND price_date GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]' AND date(price_date || '-01') IS (price_date || '-01')
    WHEN 'year' THEN price_date IS NOT NULL AND price_date GLOB '[0-9][0-9][0-9][0-9]'
    ELSE price_date IS NULL END),
  CHECK (rights_status NOT IN ('open','attribution') OR local_only = 1 OR artifact_ref IS NOT NULL)
);
CREATE TRIGGER trg_hist_rights_i BEFORE INSERT ON historical_oem_prices
WHEN NEW.artifact_ref IS NOT NULL AND EXISTS (SELECT 1 FROM evidence_artifacts a WHERE a.artifact_ref = NEW.artifact_ref AND (instr('rest.unkn.rese.attr.open', substr(NEW.rights_status, 1, 4)) > instr('rest.unkn.rese.attr.open', substr(a.rights_status, 1, 4)) OR (a.local_only = 1 AND NEW.local_only = 0)))
BEGIN SELECT RAISE(ABORT, 'historical price rights exceed artifact rights'); END;
CREATE TRIGGER trg_hist_rights_u BEFORE UPDATE ON historical_oem_prices
WHEN NEW.artifact_ref IS NOT NULL AND EXISTS (SELECT 1 FROM evidence_artifacts a WHERE a.artifact_ref = NEW.artifact_ref AND (instr('rest.unkn.rese.attr.open', substr(NEW.rights_status, 1, 4)) > instr('rest.unkn.rese.attr.open', substr(a.rights_status, 1, 4)) OR (a.local_only = 1 AND NEW.local_only = 0)))
BEGIN SELECT RAISE(ABORT, 'historical price rights exceed artifact rights'); END;

-- 9D. Price Structure 4: Dealer, Stock & Promotional Observations (supports partial/undated; never OEM list)
CREATE TABLE dealer_and_promotional_observations (
  obs_id INTEGER PRIMARY KEY,
  ca_id TEXT NOT NULL REFERENCES vehicle_config(ca_id) ON DELETE RESTRICT,
  commercial_id INTEGER REFERENCES commercial_versions(commercial_id) ON DELETE RESTRICT,
  market TEXT NOT NULL CHECK (market IN ('AT','DE','IT','CH')),
  obs_kind TEXT NOT NULL CHECK (obs_kind IN ('promo_cash','financing_linked','dealer_stock','observed_gross','leasing_headline')),
  currency TEXT NOT NULL CHECK (currency = 'EUR'),
  amount_minor INTEGER NOT NULL CHECK (amount_minor > 0),
  conditions_text TEXT,
  observed_date TEXT,
  observed_date_precision TEXT NOT NULL DEFAULT 'unknown' CHECK (observed_date_precision IN ('day','month','year','unknown')),
  retrieval_utc TEXT,
  source_url TEXT NOT NULL CHECK (source_url <> ''),
  evidence_ref TEXT NOT NULL CHECK (evidence_ref <> ''),
  artifact_ref TEXT REFERENCES evidence_artifacts(artifact_ref) ON DELETE RESTRICT,
  rights_status TEXT NOT NULL DEFAULT 'unknown' CHECK (rights_status IN ('open','attribution','research_only','restricted','unknown')),
  local_only INTEGER NOT NULL DEFAULT 1 CHECK (local_only IN (0,1)),
  CHECK (CASE observed_date_precision
    WHEN 'day' THEN observed_date IS NOT NULL AND observed_date GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]-[0-3][0-9]' AND date(observed_date) IS observed_date
    WHEN 'month' THEN observed_date IS NOT NULL AND observed_date GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]' AND date(observed_date || '-01') IS (observed_date || '-01')
    WHEN 'year' THEN observed_date IS NOT NULL AND observed_date GLOB '[0-9][0-9][0-9][0-9]'
    ELSE observed_date IS NULL END),
  CHECK (rights_status NOT IN ('open','attribution') OR local_only = 1 OR artifact_ref IS NOT NULL)
);
CREATE TRIGGER trg_dpo_rights_i BEFORE INSERT ON dealer_and_promotional_observations
WHEN NEW.artifact_ref IS NOT NULL AND EXISTS (SELECT 1 FROM evidence_artifacts a WHERE a.artifact_ref = NEW.artifact_ref AND (instr('rest.unkn.rese.attr.open', substr(NEW.rights_status, 1, 4)) > instr('rest.unkn.rese.attr.open', substr(a.rights_status, 1, 4)) OR (a.local_only = 1 AND NEW.local_only = 0)))
BEGIN SELECT RAISE(ABORT, 'promotional observation rights exceed artifact rights'); END;
CREATE TRIGGER trg_dpo_rights_u BEFORE UPDATE ON dealer_and_promotional_observations
WHEN NEW.artifact_ref IS NOT NULL AND EXISTS (SELECT 1 FROM evidence_artifacts a WHERE a.artifact_ref = NEW.artifact_ref AND (instr('rest.unkn.rese.attr.open', substr(NEW.rights_status, 1, 4)) > instr('rest.unkn.rese.attr.open', substr(a.rights_status, 1, 4)) OR (a.local_only = 1 AND NEW.local_only = 0)))
BEGIN SELECT RAISE(ABORT, 'promotional observation rights exceed artifact rights'); END;

-- 9E. Price Structure 5: Customer-Entered Assumptions (scenario calculation audit log)
CREATE TABLE customer_price_assumptions (
  assumption_id INTEGER PRIMARY KEY,
  scenario_receipt_sha256 TEXT NOT NULL UNIQUE CHECK (length(scenario_receipt_sha256) = 64),
  ca_id TEXT NOT NULL REFERENCES vehicle_config(ca_id) ON DELETE RESTRICT,
  target_country TEXT NOT NULL CHECK (target_country IN ('AT','DE','IT')),
  entered_amount_minor INTEGER NOT NULL CHECK (entered_amount_minor > 0),
  entered_currency TEXT NOT NULL CHECK (entered_currency = 'EUR'),
  origin_class TEXT NOT NULL CHECK (origin_class IN ('local_oem_prefill_adopted','foreign_reference_bdp_adopted','foreign_reference_bdp_modified','customer_manual_entry')),
  bdp_id INTEGER REFERENCES foreign_bdp_references(bdp_id) ON DELETE RESTRICT,
  created_utc TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  CHECK (origin_class NOT IN ('foreign_reference_bdp_adopted','foreign_reference_bdp_modified') OR bdp_id IS NOT NULL)
);

-- 10. Normative Public Prefill & Alias Resolution Views (publication firewall enforced)
CREATE VIEW v_eligible_current_price_prefills AS
SELECT o.offer_id, o.ca_id, o.commercial_id, o.link_id, o.market, o.price_kind,
       o.currency, o.gross_amount_minor, o.tax_basis, o.price_date, o.valid_to,
       o.evidence_ref, o.artifact_ref, o.rights_status
FROM local_oem_price_offers o
JOIN vehicle_config vc ON vc.ca_id = o.ca_id
JOIN commercial_technical_links l ON l.link_id = o.link_id
JOIN market_lifecycle_status mls ON mls.ca_id = o.ca_id AND mls.commercial_id = o.commercial_id AND mls.link_id = o.link_id AND mls.market = o.market
WHERE vc.lifecycle_status = 'active' AND o.is_active = 1 AND o.price_kind = 'exact_trim_list'
  AND o.verification_status = 'verified_primary' AND o.price_date_precision = 'day'
  AND o.rights_status IN ('open','attribution') AND o.local_only = 0
  AND l.match_status = 'accepted' AND l.rights_status IN ('open','attribution') AND l.local_only = 0
  AND (l.effective_from IS NULL OR o.price_date >= l.effective_from)
  AND (l.effective_to IS NULL OR o.price_date <= l.effective_to)
  AND mls.lifecycle_state = 'ORDERABLE_NEW'
  AND mls.rights_status IN ('open','attribution') AND mls.local_only = 0;

CREATE VIEW v_public_config_id_aliases AS
SELECT legacy_config_id, legacy_ca_id, surviving_ca_id, relationship, approval_receipt_ref,
       approved_by, approved_utc, evidence_refs_json, artifact_ref, rights_status
FROM config_id_aliases
WHERE relationship = 'VERIFIED_EXACT_DUPLICATE' AND commercial_equivalence_verified = 1
  AND approval_status = 'approved' AND auto_resolve = 1
  AND rights_status IN ('open','attribution') AND local_only = 0;

UPDATE schema_meta SET value = '2.2.0-r-identity-001-proposed' WHERE key = 'schema_version';
-- END R-IDENTITY-001 MIGRATION 0007
```

## 6. Controlled Vocabularies

- **`body_style`:** `hatchback`, `sedan`, `liftback`, `estate`, `suv`, `suv_coupe`, `crossover`, `coupe`, `cabriolet`, `mpv`, `van`, `pickup`, `null`. *(Normalizes `SUV`/`suv`->`suv`, `SUV-coupe`->`suv_coupe`, `Crossover SUV`->`crossover`, `Hatchback`/`hatchback`->`hatchback`, `Estate / Station Wagon`->`estate`.)*
- **`drivetrain`:** `RWD`, `FWD`, `AWD`, `null`. | **`powertrain`:** `bev`, `phev`, `hev`, `mhev`, `erev`, `ice_petrol`, `ice_diesel`, `fcev`.
- **`date_precision`:** `day` (`YYYY-MM-DD`), `month` (`YYYY-MM`), `year` (`YYYY`), `unknown` (`NULL`; never fabricated).
- **`rights_status`:** `open` (4) > `attribution` (3) > `research_only` (2) > `unknown` (1) > `restricted` (0), paired with monotonic `local_only IN (0,1)`.
- **`alias_relationship`:** `VERIFIED_EXACT_DUPLICATE`, `SAME_TECHNICAL_CONFIGURATION`, `DISTINCT_COMMERCIAL_VERSION`, `HISTORICAL_PREDECESSOR`, `TECHNICAL_SUCCESSOR`, `INCORRECT_PRIOR_CONSOLIDATION`, `UNRESOLVED`.
- **`market_lifecycle`:** `ORDERABLE_NEW`, `DEALER_STOCK_ONLY`, `DISCONTINUED`, `USED_MARKET_ONLY`, `ANNOUNCED_NOT_ORDERABLE`, `NOT_SOLD_IN_MARKET`, `UNKNOWN`.
- **`queue_disposition`:** `OUT_OF_SCOPE`, `IDENTITY_UNRESOLVED`, `DUPLICATE_REVIEW`, `HISTORICAL_ONLY`, `DISCONTINUED`, `USED_ONLY`, `STOCK_ONLY`, `NOT_SOLD_IN_MARKET`, `UPCOMING`, `MARKET_UNKNOWN`, `PRICE_ON_REQUEST`, `CURRENT_PRICE_VERIFIED`, `CURRENT_PRICE_CONFLICTING`, `CURRENT_PRICE_UNVERIFIED`, `CURRENT_PRICE_MISSING`.
- **`price_table` / `price_kind`:** `local_oem_price_offers` (`exact_trim_list`, `starting_from_ab`, `model_starting_ab_model`), `foreign_bdp_references` (`de_else_it_list_fallback_v1`), `historical_oem_prices`, `dealer_and_promotional_observations` (`promo_cash`, `financing_linked`, `dealer_stock`, `observed_gross`, `leasing_headline`), `customer_price_assumptions`.

## 7. Commercial Identity Architecture & Worked Live Examples (Task 8 & `GPT-R3-03/04`)

1. Technical Config (`vehicle_config.ca_id`) = homologation/hardware; Commercial Version (`commercial_versions.commercial_id`) = trim/pack/order code within `generation_id`.
2. `commercial_technical_links` resolves the `M:N` link per market & window (`effective_from..effective_to`), forbidding overlapping `accepted` windows per `(commercial_id, market)`.
3. **Composite Price Binding (`GPT-R3-03`):** `local_oem_price_offers` binds `(link_id, commercial_id, ca_id, market)` to an `accepted` link covering `price_date`.
4. **Offering-Level Lifecycle (`GPT-R3-04`):** `market_lifecycle_status` is keyed by `(ca_id, COALESCE(commercial_id,-1), market)` so `Selection` `ORDERABLE_NEW` never authorizes `Sportline` (`DISCONTINUED`).

| Family | Technical `ca_id`s | Linked `commercial_versions` | Market Binding & Defects Resolved |
|---|---|---|---|
| **Tesla Model 3** | **6 hardware rows:** 3 `Pre-Highland` (MY2021–2023) + `Highland` (`60 kWh` RWD, `79 kWh` LR RWD, `79 kWh` LR AWD, Perf AWD) | 1:1 per trim within each generation | Separates `Pre-Highland` (`historical_oem_prices`) from `Highland` (`local_oem_price_offers`), keeping `ca_id`s intact |
| **Škoda Enyaq Selection & Sportline** | `85 RWD (77 kWh)` & `85x AWD (77 kWh)` *(Ledger bugs: `85x-selection-suv`=58 kWh; `rs-suv`=RWD)* | `85 Selection` vs `Sportline`; `85x Selection` vs `Sportline` share one `ca_id` | `85x Selection` `ORDERABLE_NEW` cannot prefill `85x Sportline` (`DISCONTINUED`) via `v_eligible_current_price_prefills` |
| **smart #1 Pro & Pro+** | **2 tech configs:** `Pro` (49 kWh LFP) vs `Pro+` (66 kWh NMC) *(Bug: `smart.1.pro` trim=`Pro+`)* | `Pure`(49), `Pro`(49), `Pro+`(66), `Premium`(66), `Brabus`(66 AWD) | Blocks cross-trim `Pro`/`Pro+` pricing (`IDENTITY_UNRESOLVED`) |
| **Renault 5 E-Tech** | **2 tech configs:** `40 kWh` & `52 kWh` FWD *(5 rows post-R-INT-031)* | `Evolution 120`, `Techno 120`->40; `Techno/Iconic Five/Roland Garros 150`->52 | All 5 AT prices bind `(link_id, commercial_id, ca_id, market)` without cloning hardware |

## 8. Legacy Alias Verification Census (283 Mappings) & Resolution (`Task 3`, `GPT-R3-02`)

| Classification | Count | Auto-Resolve | Policy & Required Action |
|---|---|---|---|
| `VERIFIED_EXACT_DUPLICATE` (cand.) | `76` | Pending individual verification | `.elektrizitaet -> .bev` on identical stem (`0` conflicts); **no batch approval** — each needs its own `owner_approval_receipts` (`target_key=legacy_config_id`). |
| `SAME_TECHNICAL_CONFIGURATION` | `51` | No | MY/drivetrain suffix folds (`0` conflicts); requires hardware check. |
| `DISTINCT_COMMERCIAL_VERSION` | `7` | No (split) | Trimless/`standard` folded into named trims; separate via `commercial_versions`. |
| `HISTORICAL_PREDECESSOR` | `15` | No (informational) | `8` pre-2025 Tesla + `7` Renault `seit-2024`; never redirect scenarios. |
| `TECHNICAL_SUCCESSOR` | `0` | No (informational) | Newer revision superseding closed config. |
| `INCORRECT_PRIOR_CONSOLIDATION` | `1` | Blocked — split | `renault.clio.evolution-tce-115-my26-84-kw-115-ps-6-speed-manual-petrol.bev` into `.ice-petrol`. |
| `UNRESOLVED` | `133` | No — manual audit | Multi-token rewrites or `conflicts > 0`. |
| **Total** | **`283`** | **`0` auto-resolved** | — |

- **Invariants (`trg_alias_validate_i/_u`, `trg_vc_no_retire_with_active_alias`):** On `INSERT` & `UPDATE`: zero cycles/chains (`len >= 2`), <=1 surviving target per `legacy_ca_id`, active targets only, non-retirable active targets, per-record `owner_approval_receipts` match for `approved`, immutable `config_id_alias_events` log. Only `v_public_config_id_aliases` redirects lookups; others return `409 / READ_ONLY_ALIAS_NOTICE`; scenario replay uses pinned statutory inputs. Rollback sets `approval_status='rejected', auto_resolve=0`.

## 9. Price Eligibility, BDP Isolation & Dual Coverage Metrics (Tasks 4 & 6)

### 9.1 BDP Provenance & Rights Containment (`GPT-R3-05`)
- `foreign_bdp_references` mandates `source_country`, `target_country`, `original_amount_minor`, `original_currency`, `original_tax_basis`, `price_date`+precision, `ca_id`, `commercial_id`, `link_id`, `source_evidence_ref`, `retrieval_utc`, `artifact_ref`, `rights_status`, `local_only`, `derivation_method`, `verification_status`.
- `trg_bdp_validate_i/_u` + `trg_lopo_guard_bdp_rights_u` enforce monotonic rights/`local_only` from both `artifact_ref` AND `source_offer_id` (zero indirect leakage or `local_oem_price_offers` mixing).
- UI `acknowledged_uncertain_inputs` when `gross_price_eur == bdp` persists `origin_class='foreign_reference_bdp_adopted'` in `customer_price_assumptions`, `/estimate`, `request_sha256`, PDF, and technical receipt.

### 9.2 Dual Price Coverage (`7c14354b`: `476` BEVs / `430` `section='new'` BEVs)
> Exact trim list prices (`217`) and starting-from (`125`) prices are never merged into one headline number.

| Price Classification | AT (`476` / `430` new) | DE (`476` / `430` new) | IT (`476` / `430` new) |
|---|---|---|---|
| **Confirmed orderable** (`index_db.confirmed_orderable`) | **`0` (`0.0%`)** / **`0` (`0.0%`)** | **`0` (`0.0%`)** / **`0` (`0.0%`)** | **`0` (`0.0%`)** / **`0` (`0.0%`)** |
| **Verified current local OEM list** (CHRONOS) | **`0` (`null` on 0 denom.)** | **`0` (`null`)** | **`0` (`null`)** |
| **Exact local OEM list observations** (`!bdp`, `!ab/from`, live) | **`217` (`45.6%`)** / **`216` (`50.2%`)** | **`169` (`35.5%`)** / **`157` (`36.5%`)** | **`0` (`0.0%`)** / **`0` (`0.0%`)** |
| **OEM starting-from (`ab` / `from`)** (excl. `ab_model`) | **`125` (`26.3%`)** / **`125` (`29.1%`)** | **`38` (`8.0%`)** / **`37` (`8.6%`)** | **`0` (`0.0%`)** / **`0` (`0.0%`)** |
| **Foreign BDP references** (from DE; isolated) | `26` (`5.5%`) / `26` (`6.0%`) | `0` | `0` |
| **Model starting-from (`ab_model`)** / **Promo** / **Dealer** | `7` / `3` / `8` (new: `7`/`3`/`4`) | `0` / `0` / `1` | `0` / `0` / `0` |
| **Historical-only** / **Superseded-only** | `4` (`0` new) / `8` (`8` new) | `13` (`1` new) / `2` (`2` new) | `0` / `0` |
| **Unverified candidates (not ingested)** | `2` (Kia EV3) + `5` (Mercedes) | `0` | `2` (Lancia Ypsilon indicative) |
| **Missing (0 local EUR observations)** | `78` / `41` | `253` / `232` | `476` / `430` |

- **Catalogue Exact List Coverage:** AT `217/476` (`45.6%`), DE `169/476` (`35.5%`), IT `0/476` (`0.0%`). **Verified Current Coverage (`0` denom.):** `null`.

## 10. Market Lifecycle & Queue Disposition (`GPT-R3-07` Strict Orderability)

1. `MY2027` does NOT imply `UPCOMING`; `2026-11` effective dates are already past relative to `2026-12-15`.
2. `CN-spec` / single-list absence does NOT prove `NOT_SOLD_IN_MARKET` or `DISCONTINUED`; unknown market status stays `UNKNOWN`.
3. **Strict Orderability (`GPT-R3-07`):** Promo ads (`promo_cash`) and indicative configurator captures (`"puramente indicative"`, starting-from banners) never establish confirmed orderability (`valid_from_basis='stated'`, `availability='orderable'`, closed `valid_to`); disposition MUST be `MARKET_UNKNOWN` with secondary blockers preserved.

- **Reclassified 59-Record Price Gap Register (`7c14354b`):**
  - **Identity & Scope (`16`):** `1` `OUT_OF_SCOPE` (`seat.ibiza-entry` ICE), `10` `IDENTITY_UNRESOLVED`, `5` `DUPLICATE_REVIEW`.
  - **Non-Current (`19`):** `4` `DISCONTINUED`, `9` `HISTORICAL_ONLY`, `6` `USED_ONLY`.
  - **Market Unknown (`24` in AT, DE, IT):** `20` cross-market `MARKET_UNKNOWN_ALL` + `2` AT promo-only (`leapmotor.b05.life.rwd.my2026.bev`, `mg.mgs5-ev.comfort-standard-range.bev`) + `2` IT Lancia indicative configurator candidates (`lancia.ypsilon.elettrica-156pk...`, `lancia.ypsilon.hf-elettrica-hf-280pk...`), all classified **`MARKET_UNKNOWN`** with secondary leads preserved.
  - **Actionable Confirmed-Orderable Gaps:** `CONFIRMED_ORDERABLE_CONFIGURATIONS = 0` -> `ACTIONABLE_AT_PRICE_GAPS = 0`, `ACTIONABLE_DE_PRICE_GAPS = 0`, `ACTIONABLE_IT_PRICE_GAPS = 0`.

## 11. Temporal & Model-Year Semantics (Task 7)

- `vehicle_model_year_applicability` (`MY2025`, `MY2027.75`, gaps via `idx_vmy_unique_ca_my_market`) and `production_interval` (factory dates + `artifact_ref`; **never** populated from `model_year`) stay separate from `commercial_technical_links.effective_from/to`.
- `month`/`year`/`unknown` (`NULL`) dates persist without day fabrication (`v_eligible_current_price_prefills` requires `day`).
- Tolerance-based hardware merging (`merge_model_identity.py:38`, `HARDWARE_TOLERANCE = 0.03`) is banned.

## 12. Migration Dry-Run Plan (Gates A–G) & 13. Rollback Plan

- **Gates:** **A** Read-only census (done) -> **B** Stage `ca_id_registry.jsonl` & `config_id_aliases.jsonl` in `shadow-*` -> **C** Owner signs Sec 15 + per-record `owner_approval_receipts` -> **D** `index_db.backup()` + disposable `0007` rebuild (`integrity_check='ok'`, `foreign_key_check=[]`) -> **E** Verify `0` BDP leaks & offering isolation -> **F** Gateway/PDF/receipt parity -> **G** Consolidated exact-head review.
- **Rollback:** Pre-migration `index_db.backup()`; restore via `index_db.restore` burning post-backup sequences (`minimum_high_water`, no down-migrations); aliases revert via `approved -> rejected` (`config_id_alias_events`); `foreign_bdp_references` preserved intact.

## 14. Deterministic Acceptance Tests & Round IV Validation Harness

Executable against disposable temporary DBs in [`tests/test_r_identity_001_spec_validation.py`](../../tests/test_r_identity_001_spec_validation.py) (zero writes to `data/` or production code):
1. `DDLAndMigrationDryRunTests`: Executes verbatim Sec 5 `0007` DDL atop `v2.0 + 0002..0006` (hex + decimal + seq `ca_id`s, `source_assertions`, `vehicle_identifiers`, `market_offer`); checks `integrity_check`, `foreign_key_check`, lossless rows, `idx_vmy_unique_ca_my_market`, deterministic rebuild, and `backup`/`restore` burn fence.
2. `AliasAdversarialTests` (`GPT-R3-02`): Rejects cycles, chains, multi-target `legacy_ca_id`, retired targets, retiring active targets, batch/unreceipted/non-equivalent `approved` transitions on `INSERT` & `UPDATE`; checks `config_id_alias_events` immutability & rollback.
3. `CommercialBindingAndGranularityTests` (`GPT-R3-03`/`04`): Rejects cross-vehicle/trim/market prices, unaccepted links, out-of-window dates on `INSERT`/`UPDATE`/link contraction, overlapping `(commercial_id, market)` windows, trimless `ORDERABLE_NEW`; isolates `Enyaq 85x Selection` vs `Sportline`.
4. `PublicationRightsAndDatesTests` (`GPT-R3-05`): Enforces artifact rights & `local_only` across all 8 schema tables + promo on `INSERT` & `UPDATE`, blocks indirect `source_offer_id` BDP leakage, validates partial/undated observations.
5. `RegistryCrashRecoveryTests` (`GPT-R3-06`): Tests single-authority `ca_issuance` + `<master>.issuance` + `ca_id_registry.jsonl` across all 10 crash, backup-restore, concurrent-host, same-host lock serialization, git-divergence, missing-sidecar, and disagreement cases.

## 15. Owner Decision Register

| # | Decision Question | Options | Recommended | Consequence |
|---|---|---|---|---|
| **OD-1** | Permanent ID format after grandfathering `482` `ca.<12-hex>` IDs | **A)** `ca.v2.<12-dec>`, **B)** Guarded `ca.<12-dec>`, **C)** SHA-256 | **A) `ca.v2.<12-dec>`** (`ca.tmp.*` shadow) | Disjoint namespace (`0` collisions), keeps `482` legacy IDs intact |
| **OD-2** | Role of 7-segment slug (`make.model...`) | **A)** Non-unique `canonical_display_slug`, **B)** Unique PK | **A) Non-unique display/search key** | Prevents P0 collisions across battery/power/TVV variants |
| **OD-3** | Disposition of `283` `merged_from` entries | **A)** Individual `owner_approval_receipts` (`target_key=legacy_config_id`) for verified `.elektrizitaet->.bev` + split Clio, **B)** Batch all, **C)** Freeze all | **A) Individual per-record verification + Clio split** | No batch sign-off; full `config_id_alias_events` traceability |
| **OD-4** | BDP isolation & TCO receipt disclosure | **A)** 5-table isolation + rights containment + receipt origin class, **B)** Keep in `market_offer` | **A) Full 5-table isolation & disclosure** | Eliminates AT/DE tax mixing & indirect restricted leakage |
| **OD-5** | 3% hardware tolerance auto-merge (`merge_model_identity.py:38`) | **A)** Ban tolerance auto-merging, **B)** Retain `0.03` | **A) Ban tolerance auto-merging** | Prevents merging distinct facelifts/batteries within 3% |
| **OD-6** | Škoda Enyaq (`58` vs `77 kWh`; `rs-suv` `RWD`) & smart #1 `Pro`/`Pro+` | **A)** Fix 2 Enyaq rows + bind offering-level `commercial_versions`, **B)** Defer | **A) Fix anomalies + offering-level binding** | Enables Selection/Sportline & Renault 5 pricing without leaks |
| **OD-7** | Separate infra PR #415 (`fix/deepseek-pr-audit-rest-sha`) | **A)** Review & merge PR #415 independently of `HOLD` PR #414, **B)** Leave unpatched | **A) Review & merge PR #415** | Restores Python, REST SHA, pinned fetch & diff on `architekt-vm-01` |

