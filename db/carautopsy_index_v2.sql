-- carautopsy_index_v2.sql   (SQLite 3.35+)
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

CREATE TABLE schema_meta (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
INSERT INTO schema_meta VALUES ('schema_version', '2.0.0');

-- 1) IDENTITY: one row = one physical configuration = one permanent ca_id
CREATE TABLE vehicle_config (
  ca_id            TEXT PRIMARY KEY
                   CHECK (ca_id GLOB 'ca.*' AND ca_id = lower(ca_id)),
  make             TEXT NOT NULL,
  make_slug        TEXT NOT NULL,
  model            TEXT NOT NULL,
  model_slug       TEXT NOT NULL,
  generation       TEXT NOT NULL,
  generation_slug  TEXT NOT NULL,
  variant_slug     TEXT NOT NULL,
  trim_label       TEXT NOT NULL,
  body_style       TEXT,
  vehicle_class    TEXT NOT NULL DEFAULT 'M1',
  powertrain       TEXT NOT NULL
                   CHECK (powertrain IN ('bev','phev','hev','ice_petrol','ice_diesel')),
  drivetrain       TEXT NOT NULL CHECK (drivetrain IN ('RWD','FWD','AWD')),

  battery_chemistry        TEXT CHECK (battery_chemistry IN ('LFP','NMC','NCA','OTHER')),
  battery_usable_wh        INTEGER CHECK (battery_usable_wh > 0),
  battery_gross_wh         INTEGER CHECK (battery_gross_wh > 0),
  motor_configuration      TEXT,

  electric_motor_continuous_power_w INTEGER CHECK (electric_motor_continuous_power_w > 0),
  electric_motor_peak_power_w       INTEGER CHECK (electric_motor_peak_power_w > 0),
  own_weight_kg            INTEGER CHECK (own_weight_kg > 0),
  max_permissible_mass_kg  INTEGER CHECK (max_permissible_mass_kg > 0),
  engine_displacement_cm3  INTEGER CHECK (engine_displacement_cm3 >= 0),
  ignition_type            TEXT CHECK (ignition_type IN ('spark','compression')),
  co2_wltp_gpkm            REAL    CHECK (co2_wltp_gpkm >= 0),
  wltp_wh_km               REAL    CHECK (wltp_wh_km > 0),
  real_world_wh_km         REAL    CHECK (real_world_wh_km > 0),

  prod_from        TEXT NOT NULL CHECK (prod_from GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]'),
  prod_to          TEXT CHECK (prod_to IS NULL OR prod_to GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]'),
  prod_span_status TEXT NOT NULL DEFAULT 'unknown'
                   CHECK (prod_span_status IN ('verified','inferred','unknown')),

  record_status    TEXT NOT NULL DEFAULT 'research'
                   CHECK (record_status IN ('research','candidate','engine_accepted','published')),
  created_utc      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  updated_utc      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),

  CHECK (prod_to IS NULL OR prod_to >= prod_from),
  UNIQUE (make_slug, model_slug, generation_slug, variant_slug)
);

CREATE INDEX idx_vc_lookup ON vehicle_config (make_slug, model_slug, generation_slug);
CREATE INDEX idx_vc_span   ON vehicle_config (prod_from, prod_to);

-- 2) CROSSWALK
CREATE TABLE vehicle_crosswalk (
  crosswalk_id   INTEGER PRIMARY KEY,
  ca_id          TEXT NOT NULL REFERENCES vehicle_config(ca_id) ON DELETE CASCADE,
  source_system  TEXT NOT NULL
                 CHECK (source_system IN ('EU_TVV','EEA_ROW','NL_RDW','NO_SVV',
                                          'DE_HSN_TSN','AT_NATCODE','CH_TG',
                                          'LEGACY_INVENTORY','LEGACY_CATALOG','OTHER')),
  source_code    TEXT NOT NULL,
  source_year    INTEGER,
  match_quality  TEXT NOT NULL DEFAULT 'unreviewed'
                 CHECK (match_quality IN ('exact','probable','unreviewed')),
  rights_status  TEXT NOT NULL DEFAULT 'unknown'
                 CHECK (rights_status IN ('open','attribution','restricted','unknown')),
  notes          TEXT,
  UNIQUE (source_system, source_code, ca_id)
);
CREATE INDEX idx_cw_code ON vehicle_crosswalk (source_system, source_code);

-- 3) MARKET OFFER
CREATE TABLE market_offer (
  offer_id          INTEGER PRIMARY KEY,
  ca_id             TEXT NOT NULL REFERENCES vehicle_config(ca_id) ON DELETE CASCADE,
  market            TEXT NOT NULL CHECK (market IN ('AT','DE','CH')),
  offer_label       TEXT NOT NULL DEFAULT 'base',
  availability      TEXT NOT NULL DEFAULT 'unknown'
                    CHECK (availability IN ('orderable','in_stock_only','used_only','discontinued','unknown')),
  currency          TEXT NOT NULL DEFAULT 'EUR',
  list_price_gross_minor INTEGER CHECK (list_price_gross_minor > 0),
  list_price_net_minor   INTEGER CHECK (list_price_net_minor > 0),
  vat_rate          REAL,
  vat_basis         TEXT,
  price_tier        TEXT NOT NULL DEFAULT 'unknown'
                    CHECK (price_tier IN ('verified','derived','approximate','unknown')),
  valid_from        TEXT NOT NULL CHECK (valid_from GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]-[0-3][0-9]'),
  valid_to          TEXT,
  source_url        TEXT,
  source_licence    TEXT,
  rights_status     TEXT NOT NULL DEFAULT 'unknown'
                    CHECK (rights_status IN ('open','attribution','research_only','restricted','unknown')),
  tco_ready         INTEGER NOT NULL DEFAULT 0 CHECK (tco_ready IN (0,1)),
  CHECK (valid_to IS NULL OR valid_to >= valid_from),
  UNIQUE (ca_id, market, offer_label, valid_from)
);
CREATE INDEX idx_mo_lookup ON market_offer (market, ca_id, valid_from);

-- 4) PROVENANCE
CREATE TABLE field_provenance (
  provenance_id  INTEGER PRIMARY KEY,
  ca_id          TEXT NOT NULL REFERENCES vehicle_config(ca_id) ON DELETE CASCADE,
  field_name     TEXT NOT NULL,
  value_text     TEXT,
  status         TEXT NOT NULL
                 CHECK (status IN ('verified','approximate','conflict','unknown')),
  confidence     TEXT NOT NULL
                 CHECK (confidence IN ('official_authority','official_manufacturer',
                                       'club_test','dealer_document','estimated')),
  source_url     TEXT,
  source_sha256  TEXT,
  source_date    TEXT,
  market         TEXT,
  limitation     TEXT,
  UNIQUE (ca_id, field_name, source_url)
);
CREATE INDEX idx_fp_field ON field_provenance (ca_id, field_name);

-- Selector view
CREATE VIEW v_selector AS
SELECT vc.ca_id, vc.make, vc.make_slug, vc.model, vc.model_slug,
       vc.generation, vc.trim_label, vc.drivetrain, vc.powertrain,
       vc.prod_from, vc.prod_to, vc.prod_span_status, vc.record_status,
       mo.market, mo.availability, mo.tco_ready
FROM vehicle_config vc
JOIN market_offer mo ON mo.ca_id = vc.ca_id
WHERE vc.record_status IN ('engine_accepted','published')
  AND mo.tco_ready = 1;

-- Coverage view
CREATE VIEW v_coverage_gaps AS
SELECT ca_id, record_status, prod_span_status,
  (electric_motor_continuous_power_w IS NULL) AS missing_cont_power,
  (own_weight_kg IS NULL)                     AS missing_own_weight,
  (max_permissible_mass_kg IS NULL)           AS missing_gvw,
  (battery_usable_wh IS NULL)                 AS missing_battery,
  (wltp_wh_km IS NULL)                        AS missing_wltp,
  (SELECT COUNT(*) FROM market_offer m WHERE m.ca_id = vehicle_config.ca_id) AS offer_rows
FROM vehicle_config;

CREATE TRIGGER trg_vc_touch AFTER UPDATE ON vehicle_config
BEGIN
  UPDATE vehicle_config SET updated_utc = strftime('%Y-%m-%dT%H:%M:%SZ','now')
  WHERE ca_id = NEW.ca_id;
END;
