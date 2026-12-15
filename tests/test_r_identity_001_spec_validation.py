"""Isolated validation harness for ROSETTA R-IDENTITY-001 (PR #414 Sec 5)."""
from __future__ import annotations

import concurrent.futures as cf, contextlib, json, re, shutil, sqlite3, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import index_db  # noqa: E402

SPEC = ROOT / "docs/operations/rosetta-r-identity-001-normative-spec.md"
SHA5 = "954e0401b54ea5a39729f042e3f8c752df70543da64ec4dc21cf41265608ee60"
SHA6 = "83a226a7a62fef5dd4fc370b939d1c7b64d72ea09683570228be741d4630e905"
SQL_0005 = """-- 0005: artifact registry for evidence bindings (WO-1d, A3).
-- This is NOT a trust authority. Acceptance receipts stay in the repository
-- evidence register and are verified by the CHRONOS field-provenance gate; this
-- table only lets the master refuse a binding that cites an unregistered artifact.
CREATE TABLE evidence_artifacts (
  artifact_ref  TEXT PRIMARY KEY CHECK (artifact_ref <> '' AND artifact_ref NOT GLOB '/*'
                                        AND artifact_ref NOT GLOB '*..*' AND artifact_ref NOT GLOB '*\\*'),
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
"""
SQL_0006 = """-- 0006: an assertion bound to an artifact can never be more open than that artifact (WO-1d, T1).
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
"""
REF = (sqlite3.IntegrityError, sqlite3.OperationalError)
CID, C2, C3, C4 = "ca.f49a6cfef821", "ca.321542090461", "ca.1111aaaa2222", "ca.deadbeef1234"
OA, OR_R, OL_A, T0, U0, CAA = "a/o", "a/r", "a/ol", "2026-12-15T00:00:00Z", "https://o.t", "ca.aaaa000000"
STC, VED, ONW, MU = "SAME_TECHNICAL_CONFIGURATION", "VERIFIED_EXACT_DUPLICATE", "ORDERABLE_NEW", "MARKET_UNKNOWN"
CA, VC, CTL, LOPO, FBR, MLS = "ca_issuance", "vehicle_config", "commercial_technical_links", "local_oem_price_offers", "foreign_bdp_references", "market_lifecycle_status"
CIA, VMY, PI, HOP, DPO = "config_id_aliases", "vehicle_model_year_applicability", "production_interval", "historical_oem_prices", "dealer_and_promotional_observations"
RS, LO, AR, LS, SC, LCID = "rights_status", "local_only", "artifact_ref", "lifecycle_status", "surviving_ca_id", "legacy_config_id"
S_VMY = f"INSERT INTO {VMY} (ca_id,model_year_code,model_year_num,fractional_tag,market,evidence_ref,{AR},{RS},{LO}) VALUES (?,?,?,?,?,'e',?,?,?)"
S_PI = f"INSERT INTO {PI} (ca_id,from_state,to_state,evidence_ref,{AR},{RS},{LO}) VALUES (?,'unknown','unknown','e',?,?,?)"
S_HP = f"INSERT INTO {HOP} (ca_id,market,currency,gross_amount_minor,tax_basis,price_date_precision,source_evidence_ref,{AR},{RS},{LO}) VALUES (?,'AT','EUR',4500000,'incl_vat',?,'e',?,?,?)"
S_DP = f"INSERT INTO {DPO} (ca_id,market,obs_kind,currency,amount_minor,observed_date,observed_date_precision,source_url,evidence_ref,{AR},{RS},{LO}) VALUES (?,'AT','promo_cash','EUR',2699000,?,?,?,'e',?,?,?)"


def _sql7() -> str:
    return re.search(r"-- BEGIN R-IDENTITY-001 MIGRATION 0007\n(.*?)\n-- END R-IDENTITY-001 MIGRATION 0007", SPEC.read_text("utf-8"), re.S).group(1)


def _mfiles(sd: Path, include7: bool = True) -> list[tuple[int, Path]]:
    m, ps = ROOT / "db/migrations", []
    for i, fn, txt in ((5, "0005_evidence_artifacts.sql", SQL_0005), (6, "0006_artifact_rights_inheritance.sql", SQL_0006)):
        p = m / fn
        if not p.exists():
            p = sd / fn; p.write_text(txt, "utf-8")
        ps.append((i, p))
    assert index_db.checksum(ps[0][1]) == SHA5 and index_db.checksum(ps[1][1]) == SHA6
    res = [(1, ROOT / "db/carautopsy_index_v2.sql"), (2, m / "0002_index_v2_1.sql"), (3, m / "0003_unknown_production_start.sql"), (4, m / "0004_local_only_offers_intervals.sql")] + ps
    if include7:
        p7 = sd / "0007.sql"
        if not p7.exists():
            p7.write_text(_sql7(), "utf-8")
        res.append((7, p7))
    return res


def _run_m(fn, *a, sd: Path, include7: bool = True):
    with mock.patch.object(index_db, "_migration_files", lambda: _mfiles(sd, include7)):
        return fn(*a)


def _seed(db: Path, td: Path) -> None:
    _run_m(index_db.migrate, db, sd=td, include7=False); s1 = index_db.mint(db)
    with contextlib.closing(index_db.connect(db)) as c, index_db.transaction(c):
        e, em = c.execute, c.executemany
        em(f"INSERT INTO {CA} (seq,ca_id,origin) VALUES (?,?,'minted')", [(2, C2), (3, CID), (4, C3)])
        em("INSERT INTO generations (generation_id,make_slug,model_slug,generation_slug,name) VALUES (?,?,?,?,?)", [(1, "t", "m1", "g1", "G1"), (2, "s", "enyaq", "g2", "FL")])
        em(f"INSERT INTO {VC} (ca_id,make,make_slug,model,model_slug,generation,generation_slug,variant_slug,trim_label,powertrain,drivetrain,generation_id,record_status) VALUES (?,?,?,?,?,'G',?,?,?,'bev','AWD',?,'engine_accepted')", [(s1, "T", "t", "M1", "m1", "g1", "b", "B", 1), (C2, "X", "x", "G", "g6", "fl", "awd", "P", None), (CID, "S", "s", "E", "enyaq", "g2", "85x", "85", 2), (C3, "R", "r", "5", "5e", "g1", "52", "52", 1)])
        e(f"INSERT INTO {PI} (ca_id,from_state,to_state,evidence_ref) VALUES (?,'unknown','unknown','e')", (s1,))
        em("INSERT INTO commercial_versions (commercial_id,generation_id,family_key,name,trim_label) VALUES (?,2,?,?,?)", [(1, "sel", "Sel", "S"), (2, "spt", "Spt", "P"), (3, "pro", "Pro", "Pro")])
        e(f"INSERT INTO {CTL} (link_id,commercial_id,ca_id,market,effective_from,effective_to,match_status,evidence_ref) VALUES (1,1,?,'AT','2026-01-01','2026-12-31','accepted','ev')", (CID,))
        em("INSERT INTO evidence_artifacts VALUES (?,?,'2026-12',?,?,?,?,'')", [(OA, "a" * 64, U0, "open", 0, T0), (OR_R, "b" * 64, U0, "restricted", 1, T0)])
        e("INSERT INTO source_assertions (ca_id,field_name,value_text,status,confidence,rights_status,is_selected) VALUES (?,'w','1950','verified','official_manufacturer','open',1)", (CID,))
        e("INSERT INTO vehicle_identifiers (namespace,market,code,ca_id,source_edition,mapping_status) VALUES ('AT_NATCODE','AT','001234',?,'e1','accepted')", (CID,))
        e("INSERT INTO market_offer (ca_id,market,currency,list_price_gross_minor,valid_from,commercial_id,availability,tco_ready,valid_from_basis,valid_to) VALUES (?,'AT','EUR',5379000,'2026-01-01',1,'orderable',1,'stated','2026-12-31')", (CID,))
    index_db._log_high_water(db, 4)


def _al(c, lc, lca=None, sca=None, rel="UNRESOLVED", eq=0, art=None, rs="unknown", lo=1):
    return c.execute(f"INSERT INTO {CIA} ({LCID},legacy_ca_id,{SC},relationship,commercial_equivalence_verified,evidence_refs_json,{AR},{RS},{LO},reason) VALUES (?,?,?,?,?,'[\"r\"]',?,?,?,'r')", (lc, lca, sca, rel, eq, art, rs, lo))


def _off(c, cid=CID, com=1, lid=1, mkt="AT", pd="2026-06-01", art=OA, rs="open", lo=0):
    return c.execute(f"INSERT INTO {LOPO} (ca_id,commercial_id,link_id,market,price_kind,currency,gross_amount_minor,tax_basis,price_date,verification_status,source_url,retrieval_utc,quote_excerpt,evidence_ref,{AR},{RS},{LO}) VALUES (?,?,?,?,'exact_trim_list','EUR',5379000,'incl_vat',?,'verified_primary',?,?,'E','ev',?,?,?)", (cid, com, lid, mkt, pd, U0, T0, art, rs, lo)).lastrowid


def _bdp(c, cid=CID, com=2, lid=2, src="DE", tgt="AT", so=1, art=OA, rs="open", lo=0):
    return c.execute(f"INSERT INTO {FBR} (ca_id,commercial_id,link_id,source_country,target_country,original_amount_minor,original_currency,original_tax_basis,price_date,retrieval_utc,source_offer_id,source_evidence_ref,{AR},{RS},{LO},derivation_method,verification_status) VALUES (?,?,?,?,?,5000000,'EUR','incl_19pct_de_vat','2026-06-01',?,?,'ev',?,?,?,'de_else_it_list_fallback_v1','verified_source_foreign_reference')", (cid, com, lid, src, tgt, T0, so, art, rs, lo)).lastrowid


def _mls(c, cid, com, lid, mkt, st, dp, ed="2026-12-15", pr="day", art=OA, rs="open", lo=0):
    return c.execute(f"INSERT INTO {MLS} (ca_id,commercial_id,link_id,market,lifecycle_state,queue_disposition,evidence_date,evidence_date_precision,evidence_ref,{AR},{RS},{LO}) VALUES (?,?,?,?,?,?,?,?,'ev',?,?,?)", (cid, com, lid, mkt, st, dp, ed, pr, art, rs, lo)).lastrowid


def _ctl(c, com, cid, mkt, ef="2026-01-01", et="2026-12-31", ms="accepted", art=None, rs="unknown", lo=1, lid=None):
    v = (lid, com, cid, mkt, ef, et, ms, "ev", art, rs, lo) if lid else (com, cid, mkt, ef, et, ms, "ev", art, rs, lo)
    cols = "link_id," * bool(lid) + f"commercial_id,ca_id,market,effective_from,effective_to,match_status,evidence_ref,{AR},{RS},{LO}"
    return c.execute(f"INSERT INTO {CTL} ({cols}) VALUES ({','.join('?'*len(v))})", v).lastrowid


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, self.tmp, True)

    def db(self, name="m.sqlite3") -> Path:
        p = self.tmp / name; _seed(p, self.tmp); _run_m(index_db.migrate, p, sd=self.tmp); return p

    def open(self, db: Path):
        c = index_db.connect(db); self.addCleanup(c.close); return c

    def bad(self, c, sql: str, p=()):
        with self.assertRaises(REF, msg=sql):
            c.execute(sql, p)

    def badfn(self, fn, *a, **kw):
        with self.assertRaises(REF):
            fn(*a, **kw)


class DDLAndMigrationDryRunTests(Base):
    def test_lossless_migration(self):
        p = self.tmp / "d.sqlite3"; _seed(p, self.tmp); man = index_db.backup(p, self.tmp / "bk"); _run_m(index_db.migrate, p, sd=self.tmp); c = self.open(p); e, eq = c.execute, self.assertEqual
        eq(([r[0] for r in e("PRAGMA integrity_check")], e("PRAGMA foreign_key_check").fetchall(), e("PRAGMA foreign_keys").fetchone()[0]), (["ok"], [], 1))
        eq(e("SELECT value FROM schema_meta WHERE key='schema_version'").fetchone()[0], "2.2.0-r-identity-001-proposed")
        eq((e(f"SELECT COUNT(*) FROM {CA}").fetchone()[0], e(f"SELECT COUNT(*) FROM {VC}").fetchone()[0], e("SELECT code FROM vehicle_identifiers WHERE ca_id=?", (CID,)).fetchone()[0], e("SELECT value_text FROM source_assertions WHERE ca_id=?", (CID,)).fetchone()[0]), (4, 4, "001234", "1950"))
        eq((len(e("SELECT * FROM v_selector").fetchall()), len(e("SELECT * FROM v_coverage_gaps").fetchall())), (1, 4))
        e(f"INSERT INTO {CA} (seq,ca_id,origin,initial_config_id) VALUES (5,'ca.v2.000000000005','minted','n')")
        e(f"INSERT INTO {CA} (seq,ca_id,origin) VALUES (6,'{C4}','reserved_legacy_do_not_reuse')")
        self.bad(c, f"INSERT INTO {CA} (seq,ca_id,origin) VALUES (7,'ca.tmp.000000000007','minted')")
        self.bad(c, f"INSERT INTO {VC} (ca_id,make,make_slug,model,model_slug,variant_slug,trim_label,powertrain) VALUES ('{C4}','A','a','B','b','c','c','bev')")
        self.assertTrue(man.exists())

    def test_model_year_index(self):
        c = self.open(self.db())
        for a in ((CID, "MY2024", 2024, None, None, None, "unknown", 1), (CID, "MY2026", 2026, None, None, None, "unknown", 1), (CID, "MY2027.75", 2027, ".75", "AT", None, "unknown", 1)):
            c.execute(S_VMY, a)
        self.bad(c, S_VMY, (CID, "MY2026", 2026, None, None, None, "unknown", 1))

    def test_deterministic_rebuild_restore(self):
        da, db = self.tmp / "a", self.tmp / "b"; da.mkdir(); db.mkdir(); pa, pb = da / "m.sqlite3", db / "m.sqlite3"
        for p, sd in ((pa, da), (pb, db)):
            _seed(p, sd)
            with mock.patch("index_db.datetime", create=True):
                _run_m(index_db.migrate, p, sd=sd)
        with contextlib.closing(sqlite3.connect(pa)) as ca, contextlib.closing(sqlite3.connect(pb)) as cb:
            q = "SELECT type,name,sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY type,name"
            self.assertEqual(ca.execute(q).fetchall(), cb.execute(q).fetchall())
        man, post = index_db.backup(pa, da / "bk"), index_db.mint(pa)
        self.assertEqual(_run_m(index_db.restore, man, pa, sd=da)["burned"], 1)
        self.assertNotEqual(index_db.mint(pa), post)
        with contextlib.closing(index_db.connect(pa, readonly=True)) as c:
            self.assertEqual(([r[0] for r in c.execute("PRAGMA integrity_check")], c.execute("PRAGMA foreign_key_check").fetchall(), c.execute(f"SELECT origin FROM {CA} WHERE ca_id=?", (post,)).fetchone()[0]), (["ok"], [], "burned"))


class AliasAdversarialTests(Base):
    def _prep(self, c):
        for s in (10, 11, 12, 13, 14):
            c.execute(f"INSERT INTO {CA} (seq,ca_id,origin) VALUES (?,?,'minted')", (s, f"{CAA}{s}"))
            c.execute(f"INSERT INTO {VC} (ca_id,make,make_slug,model,model_slug,variant_slug,trim_label,powertrain) VALUES (?,'M','m','X','x',?,?,'bev')", (f"{CAA}{s}", f"v{s}", f"v{s}"))
        c.execute(f"UPDATE {VC} SET {LS}='retired',retired_utc='{T0}' WHERE ca_id='{CAA}13'")
        c.execute(f"UPDATE {VC} SET {LS}='superseded',retired_utc='{T0}',superseded_by='{CAA}11' WHERE ca_id='{CAA}14'")

    def test_graph_retired_superseded(self):
        c = self.open(self.db()); self._prep(c); bf = self.badfn
        for bad in (("old.s", f"{CAA}10", f"{CAA}10"), ("old.r", f"{CAA}10", f"{CAA}13"), ("old.sup", f"{CAA}10", f"{CAA}14")):
            bf(_al, c, *bad)
        _al(c, "old.10", f"{CAA}10", f"{CAA}11", STC)
        for bad in (("old.11", f"{CAA}11", f"{CAA}12"), ("old.12", f"{CAA}12", f"{CAA}10"), ("old.10b", f"{CAA}10", f"{CAA}12")):
            bf(_al, c, *bad)
        _al(c, "old.p11", f"{CAA}11"); _al(c, "old.10c", f"{CAA}10")
        for lc, s in (("old.p11", 10), ("old.p11", 12), ("old.10", 13), ("old.10", 14), ("old.10c", 12)):
            self.bad(c, f"UPDATE {CIA} SET {SC}=? WHERE {LCID}=?", (f"{CAA}{s}", lc))

    def test_individual_receipt_history(self):
        c = self.open(self.db()); self._prep(c); e, bad, eq = c.execute, self.bad, self.assertEqual
        e("INSERT INTO owner_approval_receipts VALUES ('rc-b','alias_individual_approval','batch','owner:j',?,'r'),('rc-10','alias_individual_approval','old.10','owner:j',?,'r')", (T0, T0))
        _al(c, "old.10", f"{CAA}10", f"{CAA}11", VED, 1, OA, "open", 0); _al(c, "old.12", f"{CAA}12", f"{CAA}11", STC, 0)
        u = f"UPDATE {CIA} SET approval_status='approved',auto_resolve=1,approved_by=?,approved_utc='{T0}',approval_receipt_ref=? WHERE {LCID}='old.10'"
        for args in (("owner:j", "rc-b"), ("agent:b", "rc-10")):
            bad(c, u, args)
        bad(c, f"UPDATE {CIA} SET auto_resolve=1 WHERE {LCID}='old.12'")
        e(u, ("owner:j", "rc-10"))
        eq(e(f"SELECT {SC} FROM v_public_config_id_aliases WHERE {LCID}='old.10'").fetchone()[0], f"{CAA}11")
        bad(c, f"UPDATE {VC} SET {LS}='retired',retired_utc='{T0}' WHERE ca_id='{CAA}11'")
        e(f"UPDATE {CIA} SET approval_status='rejected',auto_resolve=0,reason='rb' WHERE {LCID}='old.10'")
        eq((e("SELECT COUNT(*) FROM v_public_config_id_aliases").fetchone()[0], list(map(tuple, e(f"SELECT action,new_approval_status FROM config_id_alias_events WHERE {LCID}='old.10' ORDER BY event_id")))), (0, [("INSERT", "pending"), ("UPDATE", "approved"), ("UPDATE", "rejected")]))
        for t in ("config_id_alias_events", "owner_approval_receipts", CIA):
            bad(c, f"DELETE FROM {t}")


class CommercialBindingAndGranularityTests(Base):
    def test_binding_window_overlap(self):
        c = self.open(self.db()); bad, bf = self.bad, self.badfn
        _ctl(c, 2, CID, "AT", art=OA, rs="open", lo=0, lid=2); _ctl(c, 1, CID, "DE", ms="ambiguous", lid=3)
        bf(_ctl, c, 1, CID, "AT", "2026-06-01", "2027-01-01")
        _ctl(c, 1, CID, "AT", "2027-01-01", None, lid=4)
        bad(c, f"UPDATE {CTL} SET effective_from='2026-12-15' WHERE link_id=4")
        for args in ((C3, 1, 1, "AT", "2026-06-01"), (CID, 2, 1, "AT", "2026-06-01"), (CID, 1, 1, "DE", "2026-06-01"), (CID, 1, 3, "DE", "2026-06-01"), (CID, 1, 1, "AT", "2025-12-31")):
            bf(_off, c, *args)
        oid = _off(c, com=2, lid=2, pd="2026-06-15")
        bad(c, f"UPDATE {CTL} SET effective_to='2026-06-01' WHERE link_id=2")
        bad(c, f"UPDATE {LOPO} SET price_date='2027-01-02' WHERE offer_id=?", (oid,))

    def test_offering_isolation_link_rights(self):
        c = self.open(self.db()); e = c.execute
        e(f"UPDATE {CTL} SET {AR}=?,{RS}='open',{LO}=0 WHERE link_id=1", (OA,))
        _ctl(c, 2, CID, "AT", art=OA, rs="open", lo=0, lid=2)
        _off(c, com=1, lid=1, pd="2026-12-15"); _off(c, com=2, lid=2, pd="2026-12-15")
        _mls(c, CID, 1, 1, "AT", ONW, "CURRENT_PRICE_VERIFIED"); _mls(c, CID, 2, 2, "AT", "DISCONTINUED", "DISCONTINUED")
        q = "SELECT commercial_id FROM v_eligible_current_price_prefills WHERE ca_id=? AND market='AT'"
        self.assertEqual([r[0] for r in e(q, (CID,))], [1])
        for u in (f"{RS}='restricted'", f"{RS}='open',{LO}=1"):
            e(f"UPDATE {CTL} SET {u} WHERE link_id=1")
            self.assertEqual(e(q, (CID,)).fetchall(), [])
        self.badfn(_mls, c, C2, None, None, "AT", ONW, "CURRENT_PRICE_MISSING", art=None, rs="unknown", lo=1)


class PublicationRightsAndDatesTests(Base):
    def test_rights_9_tables_dates(self):
        c = self.open(self.db()); e, bad, bf = c.execute, self.bad, self.badfn
        e("INSERT INTO evidence_artifacts VALUES (?,?,'2026-12',?,'open',1,?,'')", (OL_A, "c" * 64, U0, T0))
        e(f"UPDATE {PI} SET {AR}=?,{RS}='restricted',{LO}=1 WHERE interval_id=1", (OR_R,))
        _ctl(c, 2, CID, "DE", et=None, art=OR_R, rs="restricted", lo=1, lid=2)
        e(S_VMY, (CID, "MY2026", 2026, None, None, OR_R, "restricted", 1))
        _mls(c, CID, 2, 2, "DE", "UNKNOWN", MU, None, "unknown", OR_R, "restricted", 1)
        off_r = _off(c, CID, 2, 2, "DE", "2026-06-01", OR_R, "restricted", 1); bdp_r = _bdp(c, CID, 2, 2, "DE", "AT", off_r, OR_R, "restricted", 1)
        e(S_HP, (CID, "unknown", OR_R, "restricted", 1)); e(S_DP, (CID, "2026-12", "month", U0, OR_R, "restricted", 1))
        _al(c, "old.r", C3, CID, "UNRESOLVED", 0, OR_R, "restricted", 1)
        for i, (a, r, l) in enumerate(((OR_R, "open", 1), (OL_A, "restricted", 0), (None, "open", 0))):
            bad(c, S_VMY, (CID, "MY2025", 2025, None, "AT", a, r, l)); bad(c, S_PI, (CID, a, r, l))
            bad(c, S_HP, (CID, "unknown", a, r, l)); bad(c, S_DP, (CID, None, "unknown", U0, a, r, l))
            bf(_ctl, c, 3, CID, "IT", art=a, rs=r, lo=l); bf(_mls, c, C3, None, None, "IT", "UNKNOWN", MU, None, "unknown", a, r, l)
            bf(_off, c, CID, 1, 1, "AT", "2026-06-01", a, r, l); bf(_bdp, c, CID, None, None, "DE", "IT", None, a, r, l)
            bf(_al, c, f"o.{i}", None, CID, "UNRESOLVED", 0, a, r, l)
        for tbl, w in ((VMY, "my_id=1"), (PI, "interval_id=1"), (CTL, "link_id=2"), (MLS, "lifecycle_id=1"), (LOPO, f"offer_id={off_r}"), (FBR, f"bdp_id={bdp_r}"), (HOP, "hist_price_id=1"), (DPO, "obs_id=1"), (CIA, f"{LCID}='old.r'")):
            for s in (f"{RS}='open',{LO}=1", f"{AR}='{OL_A}',{RS}='restricted',{LO}=0", f"{AR}=NULL,{RS}='open',{LO}=0"):
                bad(c, f"UPDATE {tbl} SET {s} WHERE {w}")
        bf(_bdp, c, CID, 2, 2, "DE", "AT", off_r, OA, "open", 0)
        _ctl(c, 1, CID, "DE", et=None, art=OA, rs="open", lo=0, lid=5)
        off_o = _off(c, CID, 1, 5, "DE", "2026-06-01", OA, "open", 0); _bdp(c, CID, 1, 5, "DE", "AT", off_o, OA, "open", 0)
        for col in (f"{RS}='restricted'", f"{LO}=1"):
            bad(c, f"UPDATE {LOPO} SET {col} WHERE offer_id=?", (off_o,))
        self.assertIsNone(e(f"SELECT price_date FROM {HOP} WHERE hist_price_id=1").fetchone()[0])
        self.assertEqual(e(f"SELECT observed_date FROM {DPO} WHERE obs_id=1").fetchone()[0], "2026-12")
        bf(_off, c, pd="2026-02-30")


class Authority:
    def __init__(self, db: Path, jl: Path, host: str = "architekt-vm-01"):
        self.db, self.jl, self.host = db, jl, host

    def _export(self, conn: sqlite3.Connection) -> None:
        index_db._write_text(self.jl, "".join(json.dumps(dict(r), sort_keys=True) + "\n" for r in conn.execute(f"SELECT seq,ca_id,origin,initial_config_id,issued_utc FROM {CA} ORDER BY seq")))

    def _read(self) -> list[dict]:
        return [json.loads(x) for x in self.jl.read_text("utf-8").splitlines() if x.strip()] if self.jl.exists() else []

    def _parity(self, conn: sqlite3.Connection, logged: int) -> None:
        rows, seen, ME = {r["seq"]: r["ca_id"] for r in conn.execute(f"SELECT seq,ca_id FROM {CA}")}, set(), index_db.MasterError
        for jr in self._read():
            s = jr["seq"]
            if s in seen:
                raise ME(f"divergence: {s}")
            seen.add(s)
            if rows.get(s) != jr["ca_id"]:
                raise ME(f"disagreement: {s}")
        if seen and max(seen) > logged:
            raise ME("ahead of sidecar")

    @contextlib.contextmanager
    def _ctx(self):
        idb = index_db
        with idb._locked(self.db, replacing=False):
            if not idb._hwm_log(self.db).exists():
                raise idb.MasterError("sidecar missing")
            conn = idb._open(self.db)
            try:
                logged = idb._logged_high_water(self.db); self._parity(conn, logged); yield conn, logged
            finally:
                conn.close()

    def mint_v2(self, *, host: str = "architekt-vm-01", cfg: str | None = None, crash: str | None = None) -> str:
        idb = index_db
        if host != self.host:
            raise idb.MasterError(f"unauthorized: {host}")
        with self._ctx() as (conn, logged):
            if crash == "before_res":
                raise RuntimeError("before_res")
            with idb.transaction(conn):
                idb._burn_through(conn, logged); seq = idb.high_water(conn) + 1; cid = f"ca.v2.{seq:012d}"; idb._log_high_water(self.db, seq)
                if crash == "after_wal":
                    raise RuntimeError("after_wal")
                conn.execute(f"INSERT INTO {CA} (seq,ca_id,origin,initial_config_id) VALUES (?,?,'minted',?)", (seq, cid, cfg))
            if crash == "after_commit":
                raise RuntimeError("after_commit")
            if crash == "before_replace":
                self.jl.with_name(self.jl.name + ".tmp").write_text("p", "utf-8"); raise RuntimeError("before_replace")
            self._export(conn); return cid

    def reconcile(self) -> None:
        with self._ctx() as (conn, logged):
            with index_db.transaction(conn):
                index_db._burn_through(conn, logged)
            self.jl.with_name(self.jl.name + ".tmp").unlink(missing_ok=True); self._export(conn)


class RegistryCrashRecoveryTests(Base):
    def test_10_recovery_scenarios(self):
        db, jl = self.db(), self.tmp / "reg.jsonl"; reg = Authority(db, jl); reg.reconcile(); seen: set[str] = set()
        for st, exp in (("before_res", "ca.v2.000000000005"), ("after_wal", "ca.v2.000000000007")):
            with self.assertRaisesRegex(RuntimeError, st):
                reg.mint_v2(crash=st)
            v = reg.mint_v2(); self.assertEqual(v, exp); seen.add(v)
        for st in ("after_commit", "before_replace"):
            with self.assertRaises(RuntimeError):
                reg.mint_v2(crash=st)
            reg.reconcile(); seen.add(reg._read()[-1]["ca_id"])
        v10 = reg.mint_v2(crash="after_replace"); self.assertNotIn(v10, seen); seen.add(v10); reg.reconcile()
        with self.assertRaisesRegex(index_db.MasterError, "unauthorized"):
            reg.mint_v2(host="win11-ws")
        with cf.ThreadPoolExecutor(max_workers=4) as ex:
            ms = list(ex.map(lambda i: reg.mint_v2(cfg=f"c.{i}"), range(8)))
        self.assertEqual((len(set(ms)), seen.isdisjoint(ms), len(reg._read())), (8, True, 18)); seen.update(ms)
        man, jsnap = index_db.backup(db, self.tmp / "bk"), jl.read_text("utf-8")
        seen.add(reg.mint_v2()); _run_m(index_db.restore, man, db, sd=self.tmp)
        with self.assertRaisesRegex(index_db.MasterError, "disagreement"):
            reg.reconcile()
        jl.write_text(jsnap, "utf-8"); reg.reconcile(); self.assertNotIn(reg.mint_v2(), seen)
        for pl, err in ((jl.read_text("utf-8") + json.dumps({"seq": 1, "ca_id": "ca.v2.999999999999"}) + "\n", "divergence"), (json.dumps({"seq": 1, "ca_id": "ca.v2.888888888888"}) + "\n", "disagreement")):
            jl.write_text(pl, "utf-8")
            with self.assertRaisesRegex(index_db.MasterError, err):
                reg.reconcile()
        index_db._hwm_log(db).unlink()
        for fn in (reg.reconcile, reg.mint_v2):
            with self.assertRaisesRegex(index_db.MasterError, "missing"):
                fn()


if __name__ == "__main__":
    unittest.main()
