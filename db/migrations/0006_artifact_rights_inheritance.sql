-- 0006: an assertion bound to an artifact can never be more open than that artifact (WO-1d, T1).
-- Rank: open 4 > attribution 3 > research_only 2 > unknown 1 > restricted 0. local_only is monotonic:
-- a local-only artifact only yields local-only assertions. No licence is implied by registering bytes.
-- Enforced on INSERT and on UPDATE, so direct SQL cannot widen rights either.
-- Preflight: a 0005 database can already hold a wider binding (0005 checked hash and
-- edition only). Abort before installing the triggers if one exists; the offending
-- bindings are the rows of the INSERT's SELECT (same predicate as the triggers).
CREATE TEMP TABLE _0006_preflight(ok INTEGER NOT NULL CHECK (ok = 1));
INSERT INTO _0006_preflight SELECT 0 FROM source_assertions s
  JOIN evidence_artifacts a ON a.artifact_ref = s.artifact_ref
  WHERE s.artifact_ref IS NOT NULL AND (
    (CASE s.rights_status WHEN 'open' THEN 4 WHEN 'attribution' THEN 3 WHEN 'research_only' THEN 2 WHEN 'unknown' THEN 1 ELSE 0 END) >
    (CASE a.rights_status  WHEN 'open' THEN 4 WHEN 'attribution' THEN 3 WHEN 'research_only' THEN 2 WHEN 'unknown' THEN 1 ELSE 0 END)
    OR (a.local_only = 1 AND s.local_only = 0)) LIMIT 1;
DROP TABLE _0006_preflight;
CREATE TRIGGER trg_sa_rights_insert BEFORE INSERT ON source_assertions
WHEN NEW.artifact_ref IS NOT NULL AND EXISTS (
  SELECT 1 FROM evidence_artifacts a WHERE a.artifact_ref = NEW.artifact_ref AND (
    (CASE NEW.rights_status WHEN 'open' THEN 4 WHEN 'attribution' THEN 3 WHEN 'research_only' THEN 2 WHEN 'unknown' THEN 1 ELSE 0 END) >
    (CASE a.rights_status  WHEN 'open' THEN 4 WHEN 'attribution' THEN 3 WHEN 'research_only' THEN 2 WHEN 'unknown' THEN 1 ELSE 0 END)
    OR (a.local_only = 1 AND NEW.local_only = 0)))
BEGIN SELECT RAISE(ABORT, 'assertion rights exceed its artifact rights'); END;
CREATE TRIGGER trg_sa_rights_update BEFORE UPDATE ON source_assertions
WHEN NEW.artifact_ref IS NOT NULL AND EXISTS (
  SELECT 1 FROM evidence_artifacts a WHERE a.artifact_ref = NEW.artifact_ref AND (
    (CASE NEW.rights_status WHEN 'open' THEN 4 WHEN 'attribution' THEN 3 WHEN 'research_only' THEN 2 WHEN 'unknown' THEN 1 ELSE 0 END) >
    (CASE a.rights_status  WHEN 'open' THEN 4 WHEN 'attribution' THEN 3 WHEN 'research_only' THEN 2 WHEN 'unknown' THEN 1 ELSE 0 END)
    OR (a.local_only = 1 AND NEW.local_only = 0)))
BEGIN SELECT RAISE(ABORT, 'assertion rights exceed its artifact rights'); END;
