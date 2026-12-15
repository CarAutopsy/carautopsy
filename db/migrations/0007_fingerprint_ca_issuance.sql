-- carautopsy:rebuild
-- 0007_fingerprint_ca_issuance.sql: OPERATION FINGERPRINT permanent identity registry (R-IDENTITY-002).
-- Rebuilds ca_issuance to track permanent grandfathered/retired/reserved/burned classes,
-- blocks ca.tmp.* temporary IDs in production, adds append-history ca_identity_bindings,
-- and hardens vehicle_config triggers without modifying vehicle_config columns or FKs.
-- Keeps schema_version = '2.1.0' so canonical exporters continue to recognize migrated masters.

------------------------------------------------------------------ ca_issuance rebuild
CREATE TABLE ca_issuance_new (
  seq               INTEGER PRIMARY KEY CHECK (seq > 0),
  ca_id             TEXT NOT NULL UNIQUE
                    CHECK (ca_id GLOB 'ca.*' AND ca_id = lower(ca_id) AND ca_id NOT GLOB 'ca.tmp.*'),
  origin            TEXT NOT NULL CHECK (origin IN (
                      'minted',
                      'backfill',
                      'burned',
                      'grandfathered_active',
                      'retired_historical',
                      'reserved_legacy_do_not_reuse',
                      'reserved_shadow_leaked'
                    )),
  issued_utc        TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  issuance_class    TEXT NOT NULL DEFAULT 'confirmed_issued' CHECK (issuance_class IN (
                      'confirmed_issued',
                      'calculated_unissued_legacy_hash',
                      'leaked_shadow_ephemeral',
                      'burned_gap'
                    )),
  initial_config_id TEXT CHECK (initial_config_id IS NULL OR initial_config_id <> ''),
  source_commit     TEXT,
  evidence_ref      TEXT,
  CHECK (
    (origin = 'burned' AND issuance_class = 'burned_gap') OR
    (origin = 'reserved_legacy_do_not_reuse' AND issuance_class = 'calculated_unissued_legacy_hash') OR
    (origin = 'reserved_shadow_leaked' AND issuance_class = 'leaked_shadow_ephemeral') OR
    (origin IN ('minted', 'backfill', 'grandfathered_active', 'retired_historical')
     AND issuance_class = 'confirmed_issued')
  )
);

INSERT INTO ca_issuance_new (seq, ca_id, origin, issued_utc, issuance_class, initial_config_id, source_commit, evidence_ref)
SELECT seq,
       ca_id,
       origin,
       issued_utc,
       CASE WHEN origin = 'burned' THEN 'burned_gap' ELSE 'confirmed_issued' END,
       NULL,
       NULL,
       NULL
FROM ca_issuance;

DROP TRIGGER IF EXISTS trg_vc_issued;
DROP TABLE ca_issuance;
ALTER TABLE ca_issuance_new RENAME TO ca_issuance;

CREATE TRIGGER trg_iss_replace BEFORE INSERT ON ca_issuance
WHEN EXISTS (SELECT 1 FROM ca_issuance WHERE seq = NEW.seq OR ca_id = NEW.ca_id)
BEGIN SELECT RAISE(ABORT, 'ca_issuance is append-only'); END;

CREATE TRIGGER trg_iss_update BEFORE UPDATE ON ca_issuance
BEGIN SELECT RAISE(ABORT, 'ca_issuance is append-only'); END;

CREATE TRIGGER trg_iss_delete BEFORE DELETE ON ca_issuance
BEGIN SELECT RAISE(ABORT, 'ca_issuance is append-only'); END;

------------------------------------------------------------------ ca_identity_bindings
CREATE TABLE ca_identity_bindings (
  binding_id     INTEGER PRIMARY KEY,
  ca_id          TEXT NOT NULL REFERENCES ca_issuance(ca_id) ON DELETE RESTRICT,
  config_id      TEXT NOT NULL CHECK (config_id <> '' AND trim(config_id) = config_id),
  binding_status TEXT NOT NULL CHECK (binding_status IN ('active', 'superseded_rename', 'retired')),
  binding_kind   TEXT NOT NULL CHECK (binding_kind IN (
                   'initial_issuance',
                   'grandfathered_import',
                   'authorized_rename',
                   'recovery_restore'
                 )),
  authorized_by  TEXT NOT NULL CHECK (authorized_by <> ''),
  evidence_ref   TEXT NOT NULL CHECK (evidence_ref <> ''),
  recorded_utc   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE UNIQUE INDEX idx_cib_active_config ON ca_identity_bindings (config_id) WHERE binding_status = 'active';
CREATE UNIQUE INDEX idx_cib_active_ca     ON ca_identity_bindings (ca_id)     WHERE binding_status = 'active';
CREATE INDEX idx_cib_ca_history           ON ca_identity_bindings (ca_id, binding_id);
CREATE INDEX idx_cib_config_history       ON ca_identity_bindings (config_id, binding_id);

CREATE TRIGGER trg_cib_no_replace BEFORE INSERT ON ca_identity_bindings
WHEN NEW.binding_id IS NOT NULL AND EXISTS (SELECT 1 FROM ca_identity_bindings WHERE binding_id = NEW.binding_id)
BEGIN SELECT RAISE(ABORT, 'ca_identity_bindings is append-history'); END;

CREATE TRIGGER trg_cib_active_origin_i BEFORE INSERT ON ca_identity_bindings
WHEN NEW.binding_status = 'active' AND (
  NOT EXISTS (
    SELECT 1 FROM ca_issuance
    WHERE ca_id = NEW.ca_id AND origin IN ('minted', 'backfill', 'grandfathered_active')
  )
  OR EXISTS (
    SELECT 1 FROM ca_issuance
    WHERE initial_config_id = NEW.config_id
      AND origin IN ('retired_historical', 'reserved_legacy_do_not_reuse')
  )
)
BEGIN SELECT RAISE(ABORT, 'cannot bind non-active ca_id or reserved/retired configuration'); END;

CREATE TRIGGER trg_cib_no_delete BEFORE DELETE ON ca_identity_bindings
BEGIN SELECT RAISE(ABORT, 'ca_identity_bindings history is never deleted'); END;

CREATE TRIGGER trg_cib_immutable_fields BEFORE UPDATE ON ca_identity_bindings
WHEN NEW.binding_id IS NOT OLD.binding_id
  OR NEW.ca_id IS NOT OLD.ca_id
  OR NEW.config_id IS NOT OLD.config_id
  OR NEW.binding_kind IS NOT OLD.binding_kind
  OR NEW.authorized_by IS NOT OLD.authorized_by
  OR NEW.evidence_ref IS NOT OLD.evidence_ref
  OR NEW.recorded_utc IS NOT OLD.recorded_utc
BEGIN SELECT RAISE(ABORT, 'ca_identity_bindings fields are immutable'); END;

CREATE TRIGGER trg_cib_status_transition BEFORE UPDATE OF binding_status ON ca_identity_bindings
WHEN OLD.binding_status <> 'active' OR NEW.binding_status = 'active'
BEGIN SELECT RAISE(ABORT, 'invalid binding_status transition; insert a new binding row instead'); END;

------------------------------------------------------------------ vehicle_config isolation guards
CREATE TRIGGER trg_vc_issued BEFORE INSERT ON vehicle_config
WHEN NEW.ca_id GLOB 'ca.tmp.*' OR NOT EXISTS (
  SELECT 1 FROM ca_issuance
  WHERE ca_id = NEW.ca_id AND origin IN ('minted', 'backfill', 'grandfathered_active')
)
BEGIN SELECT RAISE(ABORT, 'ca_id was not issued as an active permanent identity'); END;

CREATE TRIGGER trg_vc_no_tmp_u BEFORE UPDATE OF ca_id ON vehicle_config
WHEN NEW.ca_id GLOB 'ca.tmp.*'
BEGIN SELECT RAISE(ABORT, 'temporary ca.tmp.* identifiers are prohibited in production master'); END;

------------------------------------------------------------------ master mode & version metadata
CREATE TABLE fingerprint_meta (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL
);

INSERT OR REPLACE INTO fingerprint_meta (key, value) VALUES ('master_mode', 'production');
INSERT OR REPLACE INTO fingerprint_meta (key, value) VALUES ('fingerprint_version', '1');
