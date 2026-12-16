-- 0008_strict_offer_date_triggers.sql: regenerate the market_offer date-validation
-- triggers with strict calendar validation (WO-1d) without changing already-applied
-- migration 0002. Additive: replaces only trg_mo_dates_i and trg_mo_dates_u; all
-- existing observations and unrelated schema objects are kept.
-- 0007 is reserved for 0007_fingerprint_ca_issuance.sql on the downstream release
-- branches; the migration runner applies this 0008 now and any later 0007 after it.
DROP TRIGGER IF EXISTS trg_mo_dates_i;
DROP TRIGGER IF EXISTS trg_mo_dates_u;
CREATE TRIGGER trg_mo_dates_i BEFORE INSERT ON market_offer
WHEN date(NEW.valid_from, '+0 days') IS NOT NEW.valid_from
     OR (NEW.valid_to IS NOT NULL AND date(NEW.valid_to, '+0 days') IS NOT NEW.valid_to)
     OR (NEW.observed_at IS NOT NULL AND date(NEW.observed_at, '+0 days') IS NOT NEW.observed_at)
     OR NEW.currency NOT GLOB '[A-Z][A-Z][A-Z]'
BEGIN SELECT RAISE(ABORT, 'invalid offer date or currency'); END;
CREATE TRIGGER trg_mo_dates_u BEFORE UPDATE ON market_offer
WHEN date(NEW.valid_from, '+0 days') IS NOT NEW.valid_from
     OR (NEW.valid_to IS NOT NULL AND date(NEW.valid_to, '+0 days') IS NOT NEW.valid_to)
     OR (NEW.observed_at IS NOT NULL AND date(NEW.observed_at, '+0 days') IS NOT NEW.observed_at)
     OR NEW.currency NOT GLOB '[A-Z][A-Z][A-Z]'
BEGIN SELECT RAISE(ABORT, 'invalid offer date or currency'); END;
