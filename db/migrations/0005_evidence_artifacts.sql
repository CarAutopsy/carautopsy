-- 0005: artifact registry for evidence bindings (WO-1d, A3).
-- This is NOT a trust authority. Acceptance receipts stay in the repository
-- evidence register and are verified by the CHRONOS field-provenance gate; this
-- table only lets the master refuse a binding that cites an unregistered artifact.
CREATE TABLE evidence_artifacts (
  artifact_ref  TEXT NOT NULL PRIMARY KEY CHECK (artifact_ref <> '' AND artifact_ref NOT GLOB '/*'
                                        AND artifact_ref NOT GLOB '*..*' AND artifact_ref NOT GLOB '*\*'),
  sha256        TEXT NOT NULL CHECK (length(sha256) = 64 AND sha256 NOT GLOB '*[^0-9a-f]*'),
  edition       TEXT NOT NULL CHECK (edition <> ''),
  source_url    TEXT,
  rights_status TEXT NOT NULL DEFAULT 'unknown'
                CHECK (rights_status IN ('open','attribution','research_only','restricted','unknown')),
  local_only    INTEGER NOT NULL DEFAULT 1 CHECK (local_only IN (0,1)),
  captured_utc  TEXT NOT NULL CHECK (captured_utc <> ''),
  note          TEXT
);
CREATE TRIGGER trg_ea_replace BEFORE INSERT ON evidence_artifacts
WHEN EXISTS (SELECT 1 FROM evidence_artifacts WHERE artifact_ref = NEW.artifact_ref)
BEGIN SELECT RAISE(ABORT, 'artifact registrations are immutable'); END;
CREATE TRIGGER trg_ea_update BEFORE UPDATE ON evidence_artifacts
BEGIN SELECT RAISE(ABORT, 'artifact registrations are immutable'); END;
CREATE TRIGGER trg_ea_delete BEFORE DELETE ON evidence_artifacts
BEGIN SELECT RAISE(ABORT, 'artifact registrations are immutable'); END;
-- A binding may cite only a registered artifact, with the registered hash and edition.
CREATE TRIGGER trg_sa_artifact BEFORE INSERT ON source_assertions
WHEN (NEW.artifact_ref IS NOT NULL OR NEW.artifact_sha256 IS NOT NULL OR NEW.edition IS NOT NULL)
  AND NOT EXISTS (SELECT 1 FROM evidence_artifacts WHERE artifact_ref = NEW.artifact_ref
                  AND sha256 = NEW.artifact_sha256 AND edition = NEW.edition)
BEGIN SELECT RAISE(ABORT, 'binding cites an unregistered artifact'); END;
