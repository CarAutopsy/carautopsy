-- 0004: LOCAL_ONLY marking for offers and production intervals (MASTER M1).
ALTER TABLE market_offer ADD COLUMN local_only INTEGER NOT NULL DEFAULT 0 CHECK (local_only IN (0,1));
ALTER TABLE production_interval ADD COLUMN local_only INTEGER NOT NULL DEFAULT 0 CHECK (local_only IN (0,1));
