-- 0006: an assertion bound to an artifact can never be more open than that artifact (WO-1d, T1).
-- Rank: open 4 > attribution 3 > research_only 2 > unknown 1 > restricted 0. local_only is monotonic:
-- a local-only artifact only yields local-only assertions. No licence is implied by registering bytes.
-- Enforced on INSERT and on UPDATE, so direct SQL cannot widen rights either.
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
