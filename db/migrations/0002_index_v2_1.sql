-- 0002_index_v2_1.sql: additive v2.1 on top of the frozen v2.0 schema (#357).
-- Applied by scripts/index_db.py inside one IMMEDIATE transaction. No PRAGMAs,
-- no BEGIN/COMMIT. Nothing here alters or drops a v2.0 table or column.
--
-- BEFORE INSERT guards exist because INSERT OR REPLACE deletes the old row
-- without firing delete triggers on a connection lacking recursive_triggers.

------------------------------------------------------------------ identity
CREATE TABLE ca_issuance (
  seq        INTEGER PRIMARY KEY CHECK (seq > 0),
  ca_id      TEXT NOT NULL UNIQUE CHECK (ca_id GLOB 'ca.*' AND ca_id = lower(ca_id)),
  origin     TEXT NOT NULL CHECK (origin IN ('minted','backfill','burned')),
  issued_utc TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);
INSERT INTO ca_issuance (seq, ca_id, origin)
  SELECT row_number() OVER (ORDER BY ca_id), ca_id, 'backfill' FROM vehicle_config;
CREATE TRIGGER trg_iss_replace BEFORE INSERT ON ca_issuance
WHEN EXISTS (SELECT 1 FROM ca_issuance WHERE seq = NEW.seq OR ca_id = NEW.ca_id)
BEGIN SELECT RAISE(ABORT, 'ca_issuance is append-only'); END;
CREATE TRIGGER trg_iss_update BEFORE UPDATE ON ca_issuance
BEGIN SELECT RAISE(ABORT, 'ca_issuance is append-only'); END;
CREATE TRIGGER trg_iss_delete BEFORE DELETE ON ca_issuance
BEGIN SELECT RAISE(ABORT, 'ca_issuance is append-only'); END;

CREATE TABLE generations (
  generation_id   INTEGER PRIMARY KEY,
  make_slug       TEXT NOT NULL,
  model_slug      TEXT NOT NULL,
  generation_slug TEXT NOT NULL,
  name            TEXT NOT NULL,
  region_scope    TEXT NOT NULL DEFAULT 'global',
  UNIQUE (make_slug, model_slug, generation_slug, region_scope)
);

ALTER TABLE vehicle_config ADD COLUMN lifecycle_status TEXT NOT NULL DEFAULT 'active'
  CHECK (lifecycle_status IN ('active','retired','superseded'));
ALTER TABLE vehicle_config ADD COLUMN retired_utc TEXT;
ALTER TABLE vehicle_config ADD COLUMN superseded_by TEXT REFERENCES vehicle_config(ca_id) ON DELETE RESTRICT;
ALTER TABLE vehicle_config ADD COLUMN generation_id INTEGER REFERENCES generations(generation_id) ON DELETE RESTRICT;
ALTER TABLE vehicle_config ADD COLUMN own_weight_basis TEXT
  CHECK (own_weight_basis IN ('at_eigengewicht','eu_mro','manufacturer_curb'));
ALTER TABLE vehicle_config ADD COLUMN continuous_power_basis TEXT
  CHECK (continuous_power_basis IN ('homologated_30_min','manufacturer_continuous'));

CREATE TRIGGER trg_vc_replace BEFORE INSERT ON vehicle_config
WHEN EXISTS (SELECT 1 FROM vehicle_config WHERE ca_id = NEW.ca_id
             OR (make_slug = NEW.make_slug AND model_slug = NEW.model_slug
                 AND generation_slug = NEW.generation_slug AND variant_slug = NEW.variant_slug))
BEGIN SELECT RAISE(ABORT, 'configuration already exists'); END;
CREATE TRIGGER trg_vc_issued BEFORE INSERT ON vehicle_config
WHEN NOT EXISTS (SELECT 1 FROM ca_issuance WHERE ca_id = NEW.ca_id AND origin <> 'burned')
BEGIN SELECT RAISE(ABORT, 'ca_id was not issued or is burned'); END;
CREATE TRIGGER trg_vc_delete BEFORE DELETE ON vehicle_config
BEGIN SELECT RAISE(ABORT, 'configurations are never deleted; retire them'); END;
CREATE TRIGGER trg_vc_immutable BEFORE UPDATE OF ca_id, make_slug, model_slug, generation_slug, variant_slug ON vehicle_config
WHEN NEW.ca_id IS NOT OLD.ca_id OR NEW.make_slug IS NOT OLD.make_slug OR NEW.model_slug IS NOT OLD.model_slug
     OR NEW.generation_slug IS NOT OLD.generation_slug OR NEW.variant_slug IS NOT OLD.variant_slug
BEGIN SELECT RAISE(ABORT, 'ca_id and slugs are immutable'); END;
CREATE TRIGGER trg_vc_slug BEFORE INSERT ON vehicle_config
WHEN NEW.make_slug = '' OR NEW.make_slug GLOB '*[^a-z0-9.-]*' OR NEW.model_slug = '' OR NEW.model_slug GLOB '*[^a-z0-9.-]*'
     OR NEW.generation_slug = '' OR NEW.generation_slug GLOB '*[^a-z0-9.-]*'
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
WHEN date(NEW.prod_from || '-01') IS NULL OR (NEW.prod_to IS NOT NULL AND date(NEW.prod_to || '-01') IS NULL)
BEGIN SELECT RAISE(ABORT, 'invalid production month'); END;
CREATE TRIGGER trg_vc_months_u BEFORE UPDATE OF prod_from, prod_to ON vehicle_config
WHEN date(NEW.prod_from || '-01') IS NULL OR (NEW.prod_to IS NOT NULL AND date(NEW.prod_to || '-01') IS NULL)
BEGIN SELECT RAISE(ABORT, 'invalid production month'); END;

------------------------------------------------------------------ temporal
-- Authoritative for applicability; the v2.0 prod_* columns are never read by
-- v2.1 projections.
CREATE TABLE production_interval (
  interval_id    INTEGER PRIMARY KEY,
  ca_id          TEXT REFERENCES vehicle_config(ca_id) ON DELETE RESTRICT,
  generation_id  INTEGER REFERENCES generations(generation_id) ON DELETE RESTRICT,
  from_state     TEXT NOT NULL CHECK (from_state IN ('closed','unknown')),
  from_value     TEXT,
  from_precision TEXT CHECK (from_precision IN ('day','month','year')),
  to_state       TEXT NOT NULL CHECK (to_state IN ('closed','open_confirmed','unknown')),
  to_value       TEXT,
  to_precision   TEXT CHECK (to_precision IN ('day','month','year')),
  observed_at    TEXT CHECK (observed_at IS NULL OR date(observed_at) IS observed_at),
  freshness_policy_version TEXT,
  evidence_ref   TEXT NOT NULL CHECK (evidence_ref <> ''),
  rights_status  TEXT NOT NULL DEFAULT 'unknown'
                 CHECK (rights_status IN ('open','attribution','research_only','restricted','unknown')),
  source_licence TEXT,
  source_url     TEXT,
  CHECK ((ca_id IS NULL) <> (generation_id IS NULL)),
  CHECK ((from_state = 'closed') = (from_value IS NOT NULL)),
  CHECK ((from_value IS NULL) = (from_precision IS NULL)),
  CHECK ((to_state = 'closed') = (to_value IS NOT NULL)),
  CHECK ((to_value IS NULL) = (to_precision IS NULL)),
  CHECK (to_state <> 'open_confirmed' OR (observed_at IS NOT NULL AND freshness_policy_version IS NOT NULL)),
  CHECK (from_value IS NULL OR CASE from_precision
           WHEN 'day' THEN date(from_value) IS from_value
           WHEN 'month' THEN date(from_value || '-01') IS (from_value || '-01')
           ELSE from_value GLOB '[0-9][0-9][0-9][0-9]' END),
  CHECK (to_value IS NULL OR CASE to_precision
           WHEN 'day' THEN date(to_value) IS to_value
           WHEN 'month' THEN date(to_value || '-01') IS (to_value || '-01')
           ELSE to_value GLOB '[0-9][0-9][0-9][0-9]' END),
  CHECK (from_value IS NULL OR to_value IS NULL
         OR substr(to_value, 1, min(length(from_value), length(to_value)))
            >= substr(from_value, 1, min(length(from_value), length(to_value))))
);

------------------------------------------------------------------ commercial
CREATE TABLE commercial_versions (
  commercial_id INTEGER PRIMARY KEY,
  generation_id INTEGER NOT NULL REFERENCES generations(generation_id) ON DELETE RESTRICT,
  family_key    TEXT NOT NULL,
  name          TEXT NOT NULL,
  trim_label    TEXT,
  body_style    TEXT,
  drivetrain    TEXT CHECK (drivetrain IN ('RWD','FWD','AWD')),
  UNIQUE (generation_id, family_key)
);
CREATE TABLE commercial_aliases (
  commercial_id INTEGER NOT NULL REFERENCES commercial_versions(commercial_id) ON DELETE RESTRICT,
  market        TEXT NOT NULL,
  locale        TEXT NOT NULL,
  alias         TEXT NOT NULL,
  UNIQUE (commercial_id, market, locale, alias)
);
CREATE TABLE commercial_technical_links (
  link_id       INTEGER PRIMARY KEY,
  commercial_id INTEGER NOT NULL REFERENCES commercial_versions(commercial_id) ON DELETE RESTRICT,
  ca_id         TEXT NOT NULL REFERENCES vehicle_config(ca_id) ON DELETE RESTRICT,
  market        TEXT NOT NULL,
  effective_from TEXT CHECK (effective_from IS NULL OR date(effective_from) IS effective_from),
  effective_to   TEXT CHECK (effective_to IS NULL OR date(effective_to) IS effective_to),
  match_status  TEXT NOT NULL CHECK (match_status IN ('accepted','ambiguous','rejected','superseded')),
  evidence_ref  TEXT NOT NULL CHECK (evidence_ref <> ''),
  CHECK (effective_from IS NULL OR effective_to IS NULL OR effective_to >= effective_from),
  UNIQUE (commercial_id, ca_id, market, effective_from)
);

------------------------------------------------------------------ snapshots
CREATE TABLE research_snapshots (
  snapshot_sha256 TEXT PRIMARY KEY CHECK (length(snapshot_sha256) = 64 AND snapshot_sha256 NOT GLOB '*[^0-9a-f]*'),
  label           TEXT NOT NULL,
  reviewed_by     TEXT NOT NULL CHECK (reviewed_by <> ''),
  registered_utc  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);
CREATE TABLE snapshot_refs (
  snapshot_sha256 TEXT NOT NULL REFERENCES research_snapshots(snapshot_sha256) ON DELETE RESTRICT,
  config_id       TEXT NOT NULL,
  row_sha256      TEXT NOT NULL CHECK (length(row_sha256) = 64),
  mapping_status  TEXT NOT NULL CHECK (mapping_status IN ('accepted','ambiguous','unresolved','rejected','superseded')),
  ca_id           TEXT REFERENCES vehicle_config(ca_id) ON DELETE RESTRICT,
  conflict_open   INTEGER NOT NULL DEFAULT 0 CHECK (conflict_open IN (0,1)),
  rights_status   TEXT NOT NULL DEFAULT 'unknown'
                  CHECK (rights_status IN ('open','attribution','research_only','restricted','unknown')),
  PRIMARY KEY (snapshot_sha256, config_id),
  CHECK (mapping_status = 'superseded' OR (mapping_status = 'accepted') = (ca_id IS NOT NULL))
);
CREATE TRIGGER trg_snap_replace BEFORE INSERT ON research_snapshots
WHEN EXISTS (SELECT 1 FROM research_snapshots WHERE snapshot_sha256 = NEW.snapshot_sha256)
BEGIN SELECT RAISE(ABORT, 'snapshot references are immutable'); END;
CREATE TRIGGER trg_snap_update BEFORE UPDATE ON research_snapshots
BEGIN SELECT RAISE(ABORT, 'snapshot references are immutable'); END;
CREATE TRIGGER trg_snap_delete BEFORE DELETE ON research_snapshots
BEGIN SELECT RAISE(ABORT, 'snapshot references are immutable'); END;
CREATE TRIGGER trg_ref_replace BEFORE INSERT ON snapshot_refs
WHEN EXISTS (SELECT 1 FROM snapshot_refs WHERE snapshot_sha256 = NEW.snapshot_sha256 AND config_id = NEW.config_id)
BEGIN SELECT RAISE(ABORT, 'snapshot references are immutable'); END;
-- Only supersession may change after recording. A resolved conflict arrives as a
-- reference to a newer reviewed snapshot, with the old reference superseded.
CREATE TRIGGER trg_ref_update BEFORE UPDATE ON snapshot_refs
WHEN NEW.snapshot_sha256 IS NOT OLD.snapshot_sha256 OR NEW.config_id IS NOT OLD.config_id
     OR NEW.row_sha256 IS NOT OLD.row_sha256 OR NEW.ca_id IS NOT OLD.ca_id OR NEW.rights_status IS NOT OLD.rights_status
     OR NEW.conflict_open IS NOT OLD.conflict_open
     OR (NEW.mapping_status IS NOT OLD.mapping_status AND NEW.mapping_status <> 'superseded')
BEGIN SELECT RAISE(ABORT, 'snapshot references are immutable'); END;
CREATE TRIGGER trg_ref_delete BEFORE DELETE ON snapshot_refs
BEGIN SELECT RAISE(ABORT, 'snapshot references are immutable'); END;

------------------------------------------------------------------ provenance
-- Every observation is kept; field names are engine paths (dimensions.own_weight_kg).
-- The binding columns carry the names used by the CHRONOS field provenance gate.
CREATE TABLE source_assertions (
  assertion_id    INTEGER PRIMARY KEY,
  ca_id           TEXT NOT NULL REFERENCES vehicle_config(ca_id) ON DELETE RESTRICT,
  field_name      TEXT NOT NULL,
  value_text      TEXT,
  unit            TEXT,
  market          TEXT,
  status          TEXT NOT NULL CHECK (status IN ('verified','approximate','conflict','unknown')),
  confidence      TEXT NOT NULL CHECK (confidence IN ('official_authority','official_manufacturer',
                                                      'club_test','dealer_document','estimated')),
  source_url      TEXT,
  source_sha256   TEXT,
  source_date     TEXT,
  limitation      TEXT,
  rights_status   TEXT NOT NULL DEFAULT 'unknown'
                  CHECK (rights_status IN ('open','attribution','research_only','restricted','unknown')),
  source_licence  TEXT,
  local_only      INTEGER NOT NULL DEFAULT 0 CHECK (local_only IN (0,1)),
  snapshot_sha256 TEXT,
  config_id       TEXT,
  artifact_ref TEXT, artifact_sha256 TEXT, edition TEXT, locator TEXT,
  identity_sha256 TEXT, measurement_basis TEXT, acceptance_receipt TEXT,
  is_selected     INTEGER NOT NULL DEFAULT 0 CHECK (is_selected IN (0,1)),
  FOREIGN KEY (snapshot_sha256, config_id) REFERENCES snapshot_refs(snapshot_sha256, config_id) ON DELETE RESTRICT,
  CHECK ((snapshot_sha256 IS NULL) = (config_id IS NULL))
);
-- One selection per field and market. NULL market means "every market" and
-- excludes any market-specific selection of the same field.
CREATE UNIQUE INDEX idx_sa_selected ON source_assertions (ca_id, field_name, ifnull(market, ''))
  WHERE is_selected = 1;
CREATE INDEX idx_sa_field ON source_assertions (ca_id, field_name);
INSERT INTO source_assertions (ca_id, field_name, value_text, market, status, confidence,
                               source_url, source_sha256, source_date, limitation)
  SELECT ca_id, field_name, value_text, market, status, confidence, source_url, source_sha256, source_date, limitation
  FROM field_provenance ORDER BY provenance_id;
CREATE TRIGGER trg_sa_replace BEFORE INSERT ON source_assertions
WHEN EXISTS (SELECT 1 FROM source_assertions WHERE assertion_id = NEW.assertion_id)
     OR (NEW.is_selected = 1 AND EXISTS (SELECT 1 FROM source_assertions
         WHERE ca_id = NEW.ca_id AND field_name = NEW.field_name AND is_selected = 1
           AND (market IS NEW.market OR market IS NULL OR NEW.market IS NULL)))
BEGIN SELECT RAISE(ABORT, 'assertion exists or field already has a selection'); END;
CREATE TRIGGER trg_sa_update BEFORE UPDATE OF ca_id, field_name, value_text, unit, market, status, confidence,
  source_url, source_sha256, source_date, limitation, rights_status, source_licence, local_only, snapshot_sha256,
  config_id, artifact_ref, artifact_sha256, edition, locator, identity_sha256, measurement_basis,
  acceptance_receipt, assertion_id ON source_assertions
BEGIN SELECT RAISE(ABORT, 'source assertions are immutable; only the selection may change'); END;
CREATE TRIGGER trg_sa_select BEFORE UPDATE OF is_selected ON source_assertions
WHEN NEW.is_selected = 1 AND EXISTS (SELECT 1 FROM source_assertions
     WHERE ca_id = NEW.ca_id AND field_name = NEW.field_name AND is_selected = 1
           AND (market IS NEW.market OR market IS NULL OR NEW.market IS NULL) AND assertion_id <> NEW.assertion_id)
BEGIN SELECT RAISE(ABORT, 'field already has a selection'); END;
CREATE TRIGGER trg_sa_delete BEFORE DELETE ON source_assertions
BEGIN SELECT RAISE(ABORT, 'source assertions are immutable'); END;
-- Evidence may cite a snapshot row only while that row is accepted for this ca_id.
CREATE TRIGGER trg_sa_owner BEFORE INSERT ON source_assertions
WHEN NEW.snapshot_sha256 IS NOT NULL AND NOT EXISTS (SELECT 1 FROM snapshot_refs
     WHERE snapshot_sha256 = NEW.snapshot_sha256 AND config_id = NEW.config_id
       AND mapping_status = 'accepted' AND ca_id = NEW.ca_id)
BEGIN SELECT RAISE(ABORT, 'snapshot reference is not accepted for this ca_id'); END;
CREATE TRIGGER trg_sa_reselect BEFORE UPDATE OF is_selected ON source_assertions
WHEN NEW.is_selected = 1 AND NEW.snapshot_sha256 IS NOT NULL AND NOT EXISTS (SELECT 1 FROM snapshot_refs
     WHERE snapshot_sha256 = NEW.snapshot_sha256 AND config_id = NEW.config_id
       AND mapping_status = 'accepted' AND ca_id = NEW.ca_id)
BEGIN SELECT RAISE(ABORT, 'snapshot reference is no longer accepted'); END;
CREATE TRIGGER trg_ref_superseded AFTER UPDATE OF mapping_status ON snapshot_refs
WHEN NEW.mapping_status = 'superseded'
BEGIN
  UPDATE source_assertions SET is_selected = 0
   WHERE snapshot_sha256 = NEW.snapshot_sha256 AND config_id = NEW.config_id AND is_selected = 1;
END;
-- Rights never widen relative to the referenced observation.
CREATE TRIGGER trg_sa_rights BEFORE INSERT ON source_assertions
WHEN NEW.snapshot_sha256 IS NOT NULL AND
  (CASE NEW.rights_status WHEN 'open' THEN 4 WHEN 'attribution' THEN 3 WHEN 'research_only' THEN 2 WHEN 'unknown' THEN 1 ELSE 0 END) >
  (SELECT CASE rights_status WHEN 'open' THEN 4 WHEN 'attribution' THEN 3 WHEN 'research_only' THEN 2 WHEN 'unknown' THEN 1 ELSE 0 END
   FROM snapshot_refs WHERE snapshot_sha256 = NEW.snapshot_sha256 AND config_id = NEW.config_id)
BEGIN SELECT RAISE(ABORT, 'rights may not be wider than the referenced observation'); END;

CREATE TRIGGER trg_vc_conflict BEFORE UPDATE OF record_status ON vehicle_config
WHEN NEW.record_status IN ('engine_accepted','published') AND EXISTS
     (SELECT 1 FROM snapshot_refs WHERE ca_id = NEW.ca_id AND conflict_open = 1 AND mapping_status = 'accepted')
BEGIN SELECT RAISE(ABORT, 'unresolved inventory conflict blocks promotion'); END;
CREATE TRIGGER trg_vc_conflict_i BEFORE INSERT ON vehicle_config
WHEN NEW.record_status IN ('engine_accepted','published') AND EXISTS
     (SELECT 1 FROM snapshot_refs WHERE ca_id = NEW.ca_id AND conflict_open = 1)
BEGIN SELECT RAISE(ABORT, 'unresolved inventory conflict blocks promotion'); END;

------------------------------------------------------------------ identifiers
CREATE TABLE vehicle_identifiers (
  identifier_id  INTEGER PRIMARY KEY,
  namespace      TEXT NOT NULL,
  market         TEXT NOT NULL,
  code           TEXT CHECK (code IS NULL OR typeof(code) = 'text'),
  hsn            TEXT CHECK (hsn IS NULL OR hsn GLOB '[0-9][0-9][0-9][0-9]'),
  tsn            TEXT CHECK (tsn IS NULL OR tsn GLOB '[0-9A-Z][0-9A-Z][0-9A-Z]'),
  ca_id          TEXT REFERENCES vehicle_config(ca_id) ON DELETE RESTRICT,
  source_edition TEXT NOT NULL,
  effective_from TEXT CHECK (effective_from IS NULL OR date(effective_from) IS effective_from),
  effective_to   TEXT CHECK (effective_to IS NULL OR date(effective_to) IS effective_to),
  mapping_status TEXT NOT NULL CHECK (mapping_status IN ('accepted','ambiguous','rejected','superseded')),
  rights_status  TEXT NOT NULL DEFAULT 'unknown'
                 CHECK (rights_status IN ('open','attribution','research_only','restricted','unknown')),
  CHECK (effective_from IS NULL OR effective_to IS NULL OR effective_to >= effective_from),
  CHECK (CASE WHEN namespace = 'DE_HSN_TSN' THEN code IS NULL AND tsn IS NOT NULL
              ELSE code IS NOT NULL AND code <> '' AND hsn IS NULL AND tsn IS NULL END),
  CHECK (mapping_status <> 'accepted' OR (ca_id IS NOT NULL AND (namespace <> 'DE_HSN_TSN' OR hsn IS NOT NULL)))
);
CREATE INDEX idx_vi_code ON vehicle_identifiers (namespace, market, code);
CREATE INDEX idx_vi_hsn ON vehicle_identifiers (hsn, tsn);

------------------------------------------------------------------ offers
ALTER TABLE market_offer ADD COLUMN offer_kind TEXT NOT NULL DEFAULT 'list_cash'
  CHECK (offer_kind IN ('list_cash','financing_linked','promotion','used_asking'));
-- v2.0 requires valid_from; this says whether it is a stated start of validity.
ALTER TABLE market_offer ADD COLUMN valid_from_basis TEXT NOT NULL DEFAULT 'observation_date'
  CHECK (valid_from_basis IN ('stated','observation_date'));
ALTER TABLE market_offer ADD COLUMN observed_at TEXT;
ALTER TABLE market_offer ADD COLUMN order_code TEXT;
ALTER TABLE market_offer ADD COLUMN commercial_id INTEGER REFERENCES commercial_versions(commercial_id) ON DELETE RESTRICT;
CREATE TRIGGER trg_mo_dates_i BEFORE INSERT ON market_offer
WHEN date(NEW.valid_from, '+0 days') IS NOT NEW.valid_from OR (NEW.valid_to IS NOT NULL AND date(NEW.valid_to, '+0 days') IS NOT NEW.valid_to)
     OR (NEW.observed_at IS NOT NULL AND date(NEW.observed_at, '+0 days') IS NOT NEW.observed_at)
     OR NEW.currency NOT GLOB '[A-Z][A-Z][A-Z]'
BEGIN SELECT RAISE(ABORT, 'invalid offer date or currency'); END;
CREATE TRIGGER trg_mo_dates_u BEFORE UPDATE ON market_offer
WHEN date(NEW.valid_from, '+0 days') IS NOT NEW.valid_from OR (NEW.valid_to IS NOT NULL AND date(NEW.valid_to, '+0 days') IS NOT NEW.valid_to)
     OR (NEW.observed_at IS NOT NULL AND date(NEW.observed_at, '+0 days') IS NOT NEW.observed_at)
     OR NEW.currency NOT GLOB '[A-Z][A-Z][A-Z]'
BEGIN SELECT RAISE(ABORT, 'invalid offer date or currency'); END;

------------------------------------------------------------------ v2.0 history
-- Kept row for row; the v2.1 tables are the only place new data goes.
CREATE TRIGGER trg_frozen_field_provenance_insert BEFORE INSERT ON field_provenance
BEGIN SELECT RAISE(ABORT, 'field_provenance is read-only history; write source_assertions'); END;
CREATE TRIGGER trg_frozen_field_provenance_update BEFORE UPDATE ON field_provenance
BEGIN SELECT RAISE(ABORT, 'field_provenance is read-only history; write source_assertions'); END;
CREATE TRIGGER trg_frozen_field_provenance_delete BEFORE DELETE ON field_provenance
BEGIN SELECT RAISE(ABORT, 'field_provenance is read-only history; write source_assertions'); END;
CREATE TRIGGER trg_frozen_vehicle_crosswalk_insert BEFORE INSERT ON vehicle_crosswalk
BEGIN SELECT RAISE(ABORT, 'vehicle_crosswalk is read-only history; write vehicle_identifiers'); END;
CREATE TRIGGER trg_frozen_vehicle_crosswalk_update BEFORE UPDATE ON vehicle_crosswalk
BEGIN SELECT RAISE(ABORT, 'vehicle_crosswalk is read-only history; write vehicle_identifiers'); END;
CREATE TRIGGER trg_frozen_vehicle_crosswalk_delete BEFORE DELETE ON vehicle_crosswalk
BEGIN SELECT RAISE(ABORT, 'vehicle_crosswalk is read-only history; write vehicle_identifiers'); END;

UPDATE schema_meta SET value = '2.1.0' WHERE key = 'schema_version';
