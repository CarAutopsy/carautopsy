-- carautopsy:rebuild  (runner disables foreign keys outside the transaction)
-- 0003: vehicle_config.prod_from may be NULL (owner GO, MASTER M5, 2026-12-11).
-- Rebuild of one table: same columns in the same order, every row copied.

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

CREATE TABLE vehicle_config_new (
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

  prod_from        TEXT CHECK (prod_from GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]'),
  prod_to          TEXT CHECK (prod_to IS NULL OR prod_to GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]'),
  prod_span_status TEXT NOT NULL DEFAULT 'unknown'
                   CHECK (prod_span_status IN ('verified','inferred','unknown')),

  record_status    TEXT NOT NULL DEFAULT 'research'
                   CHECK (record_status IN ('research','candidate','engine_accepted','published')),
  created_utc      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  updated_utc      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')), lifecycle_status TEXT NOT NULL DEFAULT 'active'
  CHECK (lifecycle_status IN ('active','retired','superseded')), retired_utc TEXT, superseded_by TEXT REFERENCES vehicle_config(ca_id) ON DELETE RESTRICT, generation_id INTEGER REFERENCES generations(generation_id) ON DELETE RESTRICT, own_weight_basis TEXT
  CHECK (own_weight_basis IN ('at_eigengewicht','eu_mro','manufacturer_curb')), continuous_power_basis TEXT
  CHECK (continuous_power_basis IN ('homologated_30_min','manufacturer_continuous')),

  CHECK (prod_to IS NULL OR prod_to >= prod_from),
  -- An unevidenced start is NULL, never a placeholder.
    CHECK (prod_from IS NOT NULL OR prod_span_status = 'unknown'),
    UNIQUE (make_slug, model_slug, generation_slug, variant_slug)
);

INSERT INTO vehicle_config_new SELECT * FROM vehicle_config;
DROP TABLE vehicle_config;
ALTER TABLE vehicle_config_new RENAME TO vehicle_config;

CREATE INDEX idx_vc_lookup ON vehicle_config (make_slug, model_slug, generation_slug);
CREATE INDEX idx_vc_span   ON vehicle_config (prod_from, prod_to);
CREATE VIEW v_selector AS
SELECT vc.ca_id, vc.make, vc.make_slug, vc.model, vc.model_slug,
       vc.generation, vc.trim_label, vc.drivetrain, vc.powertrain,
       vc.prod_from, vc.prod_to, vc.prod_span_status, vc.record_status,
       mo.market, mo.availability, mo.tco_ready
FROM vehicle_config vc
JOIN market_offer mo ON mo.ca_id = vc.ca_id
WHERE vc.record_status IN ('engine_accepted','published')
  AND mo.tco_ready = 1;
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
WHEN (NEW.prod_from IS NOT NULL AND date(NEW.prod_from || '-01') IS NULL) OR (NEW.prod_to IS NOT NULL AND date(NEW.prod_to || '-01') IS NULL)
BEGIN SELECT RAISE(ABORT, 'invalid production month'); END;
CREATE TRIGGER trg_vc_months_u BEFORE UPDATE OF prod_from, prod_to ON vehicle_config
WHEN (NEW.prod_from IS NOT NULL AND date(NEW.prod_from || '-01') IS NULL) OR (NEW.prod_to IS NOT NULL AND date(NEW.prod_to || '-01') IS NULL)
BEGIN SELECT RAISE(ABORT, 'invalid production month'); END;
CREATE TRIGGER trg_vc_conflict BEFORE UPDATE OF record_status ON vehicle_config
WHEN NEW.record_status IN ('engine_accepted','published') AND EXISTS
     (SELECT 1 FROM snapshot_refs WHERE ca_id = NEW.ca_id AND conflict_open = 1 AND mapping_status = 'accepted')
BEGIN SELECT RAISE(ABORT, 'unresolved inventory conflict blocks promotion'); END;
CREATE TRIGGER trg_vc_conflict_i BEFORE INSERT ON vehicle_config
WHEN NEW.record_status IN ('engine_accepted','published') AND EXISTS
     (SELECT 1 FROM snapshot_refs WHERE ca_id = NEW.ca_id AND conflict_open = 1)
BEGIN SELECT RAISE(ABORT, 'unresolved inventory conflict blocks promotion'); END;
