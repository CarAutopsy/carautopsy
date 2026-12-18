"""WO-1c AT-6..AT-9, AT-13: public and internal export, projections."""
import json
import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path

from index_fixtures import (AS_OF, ORDERABLE, ROOT, SOURCE, assertion, complete, config, digest, index_db,
                            insert, master, offer)
import build_canonical_index as exporter  # noqa: E402


class Export(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.master = master(self.tmp)
        self.out = self.tmp / "out"

    def export(self, mode="public", out=None, **options):
        return exporter.build_v21(self.master, out or self.out, mode=mode, as_of=AS_OF, **options)

    def files(self, out=None):
        out = out or self.out
        if (out / "CURRENT").is_file():
            out = exporter.index_publish.load(out)
        return {p.relative_to(out).as_posix(): p.read_bytes() for p in sorted(out.rglob("*")) if p.is_file()}

    def exported(self):
        return {p.stem for p in exporter.index_publish.load(self.out).glob("variants/*/*.json")}

    def record(self, ca_id, market="AT"):
        path = exporter.index_publish.load(self.out) / "variants" / market / f"{ca_id}.json"
        return json.loads(path.read_text(encoding="utf-8"))

    def test_at6_only_allowlisted_rights_and_licences_export(self):
        ids = {rights: complete(self.master, rights.replace("_", "-"),
                                rights={"rights_status": rights, "source_licence": "CC0 1.0"})
               for rights in ("open", "attribution", "research_only", "restricted", "unknown")}
        complete(self.master, "bad-licence", rights={"source_licence": "all rights reserved"})
        complete(self.master, "no-url", rights={"source_url": None})
        self.export()
        self.assertEqual(self.exported(), {ids["open"], ids["attribution"]})
        everything = b"".join(self.files().values())
        for rights in ("research_only", "restricted", "unknown"):
            self.assertNotIn(ids[rights].encode(), everything)

    def test_at7_internal_needs_flags_and_never_touches_catalog(self):
        plain = complete(self.master, rights={"rights_status": "restricted"})
        local = complete(self.master, "awd", rights={})
        conn = index_db.connect(self.master)
        field = "dimensions.max_permissible_mass_kg"
        conn.execute("UPDATE source_assertions SET is_selected = 0 WHERE ca_id = ? AND field_name = ?", (local, field))
        insert(conn, "source_assertions", ca_id=local, field_name=field, value_text="2400", status="approximate",
               confidence="estimated", local_only=1, is_selected=1)
        conn.close()
        with self.assertRaisesRegex(ValueError, "allow_internal"):
            self.export("internal")
        with self.assertRaisesRegex(ValueError, "internal only"):
            self.export("public", allow_local_only=True)
        for target in (ROOT / "catalog", ROOT / "catalog" / "variants", ROOT):
            with self.assertRaisesRegex(ValueError, "catalog"):
                self.export("internal", target, allow_internal=True)
        self.export("internal", allow_internal=True)
        self.assertEqual(self.exported(), {plain})
        self.export("internal", allow_internal=True, allow_local_only=True)
        self.assertEqual(self.exported(), {plain, local})

    def test_at8_withdrawn_files_disappear_and_manifest_matches(self):
        keep, drop = complete(self.master), complete(self.master, "awd")
        self.export()
        self.assertEqual(self.exported(), {keep, drop})
        conn = index_db.connect(self.master)
        index_db.retire(conn, drop)
        conn.close()
        self.export()
        self.assertEqual(self.exported(), {keep})
        files = self.files()
        listed = json.loads(files.pop("manifest.json"))["files"]
        active = exporter.index_publish.load(self.out)
        self.assertEqual(listed, {name: digest(active / name) for name in files})
        self.assertFalse(list(self.out.rglob(f"{drop}.json")))

    def test_unrelated_directory_is_never_replaced(self):
        (self.out / "keep").mkdir(parents=True)
        (self.out / "keep" / "me.txt").write_text("x")
        with self.assertRaisesRegex(ValueError, "not an export"):
            self.export()
        self.assertTrue((self.out / "keep" / "me.txt").exists())

    def test_at9_market_currency_powertrain_and_offer_guards(self):
        good = complete(self.master)
        complete(self.master, "ch", offers=({"market": "CH", "currency": "CHF"},))
        complete(self.master, "chf", offers=({"currency": "CHF"},))
        complete(self.master, "hev", powertrain="hev")
        complete(self.master, "two", offers=({}, {"offer_label": "other", "list_price_gross_minor": 4100000}))
        complete(self.master, "expired", offers=({"valid_to": "2026-01-31"},))
        complete(self.master, "finance", offers=({"offer_kind": "financing_linked"},))
        result = self.export()
        self.assertEqual(self.exported(), {good})
        self.assertEqual(len(result["excluded"]), 6)
        self.assertIn(good, self.selector()[0])

    def everything(self):
        return b"".join(self.files().values())

    def selector(self):
        path = self.tmp / "selector.sqlite3"
        exporter.build_selector_index(self.master, path, as_of=AS_OF)
        conn = sqlite3.connect(path)
        try:
            return {row[0] for row in conn.execute("SELECT ca_id FROM selector")}, path.read_bytes()
        finally:
            conn.close()

    def reselect(self, ca_id, field, value, **overrides):
        conn = index_db.connect(self.master)
        conn.execute("UPDATE source_assertions SET is_selected = 0 WHERE ca_id = ? AND field_name = ?", (ca_id, field))
        assertion(conn, ca_id, field, value, **overrides)
        conn.close()

    def test_restricted_identity_withheld_despite_authorized_numerics(self):
        good = complete(self.master)
        bad = complete(self.master, "awd", trim_label="SECRET-TRIM")
        self.reselect(bad, "identity.trim", "SECRET-TRIM", rights_status="restricted")
        self.export()
        ids, blob = self.selector()
        self.assertEqual((self.exported(), ids), ({good}, {good}))
        self.assertNotIn(b"SECRET-TRIM", self.everything() + blob)

    def test_labels_must_equal_their_evidence(self):
        for number, (column, field) in enumerate((("model", "identity.model"), ("trim_label", "identity.trim"),
                                                  ("body_style", "identity.body_style"))):
            ca_id = complete(self.master, f"v{number}", **{column: "SECRET-LABEL"})
            self.reselect(ca_id, field, "Public Label")
        missing = complete(self.master, "none", trim_label="SECRET-LABEL")
        conn = index_db.connect(self.master)
        conn.execute("UPDATE source_assertions SET is_selected = 0 WHERE ca_id = ? AND field_name = 'identity.trim'",
                     (missing,))
        conn.close()
        self.export()
        ids, blob = self.selector()
        self.assertEqual((self.exported(), ids), (set(), set()))
        self.assertNotIn(b"SECRET-LABEL", self.everything() + blob)

    def test_restricted_or_local_only_offers_and_intervals_stay_out(self):
        restricted = complete(self.master, offers=({"rights_status": "restricted", "offer_label": "SECRET-OFFER"},))
        local = complete(self.master, "awd", offers=({"local_only": 1, "offer_label": "LOCAL-OFFER"},))
        dated = complete(self.master, "dated")
        conn = index_db.connect(self.master)
        insert(conn, "production_interval", ca_id=dated, from_state="closed", from_value="1999", from_precision="year",
               to_state="unknown", evidence_ref="test", rights_status="open", source_licence="CC0 1.0",
               source_url="https://example.test", local_only=1)
        conn.close()
        self.export()
        ids, blob = self.selector()
        self.assertEqual(self.exported(), {dated})
        self.assertEqual(ids, {dated, restricted, local})  # still discoverable, never priced
        self.assertNotIn(b"SECRET-OFFER", self.everything() + blob)
        self.assertNotIn(b"LOCAL-OFFER", self.everything() + blob)
        self.assertNotIn("production", self.record(dated)["identity"])
        self.export("internal", allow_internal=True)
        self.assertNotIn(b"LOCAL-OFFER", self.everything())
        self.assertNotIn("production", self.record(dated)["identity"])
        self.export("internal", allow_internal=True, allow_local_only=True)
        self.assertIn(b"LOCAL-OFFER", self.everything())
        self.assertEqual(self.record(dated)["identity"]["production"]["from"], "1999")
        self.assertIn(local, self.exported())
        self.assertIn(restricted, self.exported())

    def test_withheld_rows_never_resolve_an_ambiguity(self):
        ca_id = complete(self.master, offers=({}, {"offer_label": "hidden", "rights_status": "restricted",
                                                   "list_price_gross_minor": 4100000}))
        dated = complete(self.master, "awd")
        conn = index_db.connect(self.master)
        for value, rights in (("2024", "open"), ("2025", "restricted")):
            insert(conn, "production_interval", ca_id=dated, from_state="closed", from_value=value,
                   from_precision="year", to_state="unknown", evidence_ref="test", rights_status=rights,
                   source_licence="CC0 1.0", source_url="https://example.test")
        conn.close()
        self.export()
        self.assertNotIn(ca_id, self.exported())
        self.assertNotIn("production", self.record(dated)["identity"])

    def selector_rows(self):
        path = self.tmp / "selector-rows.sqlite3"
        exporter.build_selector_index(self.master, path, as_of=AS_OF)
        conn = sqlite3.connect(path)
        conn.row_factory = sqlite3.Row
        try:
            return {(r["ca_id"], r["market"]): dict(r) for r in conn.execute("SELECT * FROM selector")}
        finally:
            conn.close()

    def test_indicative_and_confirmed_prices_are_separate_states(self):
        cases = {"unknown": ({"availability": "unknown"}, "indicative"),
                 "stock": ({"availability": "in_stock_only"}, "indicative"),
                 "open-ended": ({"valid_to": None}, "indicative"),
                 "observed": ({"valid_from_basis": "observation_date"}, "indicative"),
                 "used": ({"availability": "used_only"}, "none"), "expired": ({"valid_to": "2026-01-31"}, "none"),
                 "future": ({"valid_from": "2027-01-01", "valid_to": "2027-02-01"}, "none"),
                 "confirmed": ({}, "confirmed_orderable")}
        ids = {name: complete(self.master, name, offers=(change,)) for name, (change, _) in cases.items()}
        self.export()
        rows = self.selector_rows()
        for name, (_, state) in cases.items():
            self.assertEqual(rows[(ids[name], "AT")]["commercial"], state, name)
        priced = {ids[n] for n, (_, s) in cases.items() if s != "none"}
        self.assertEqual(self.exported(), priced)
        record = self.record(ids["observed"])
        self.assertIsNone(record["offers"][0]["valid_from"])  # a price date never becomes a validity window
        self.assertEqual(record["offers"][0]["valid_to"], "2026-12-31")

    def test_every_state_is_independent_and_nothing_disappears(self):
        bare = complete(self.master, "bare", offers=())
        conn = index_db.connect(self.master)
        conn.execute("UPDATE source_assertions SET is_selected = 0 WHERE ca_id = ? AND field_name LIKE 'dimensions.%'", (bare,))
        conn.close()
        full = complete(self.master, "full")
        rows = self.selector_rows()
        flags = ("discovered", "inventory_mapped", "exact_identity", "statutory_complete", "assumption_calculable",
                 "verified_eligible")
        self.assertEqual({k: rows[(bare, "AT")][k] for k in flags},
                         dict(discovered=1, inventory_mapped=0, exact_identity=0, statutory_complete=0,
                              assumption_calculable=1, verified_eligible=0))
        self.assertEqual((rows[(bare, "AT")]["commercial"], rows[(full, "AT")]["commercial"]),
                         ("none", "confirmed_orderable"))
        self.assertEqual(rows[(full, "AT")]["statutory_complete"], 1)
        self.assertEqual(rows[(full, "AT")]["verified_eligible"], 0)  # only the CHRONOS gate can say so
        path = self.tmp / "verified.sqlite3"
        for forged in ({"verified": {(full, "AT")}}, {"verdicts": {(full, "AT"): {"findings": []}}}):
            with self.assertRaises(TypeError):  # no caller-supplied flag, set or verdict exists as an input
                exporter.build_selector_index(self.master, path, as_of=AS_OF, **forged)
        import index_evidence
        with self.assertRaisesRegex(index_evidence.EvidenceError, "HOLD"):  # not the declared pin: refuses to run
            exporter.build_selector_index(self.master, path, as_of=AS_OF, chronos_root=self.tmp)
        with self.assertRaises(TypeError):  # no register or artifact root can be supplied to the real path
            exporter.build_selector_index(self.master, path, as_of=AS_OF, register_path=self.tmp / "r.json")

    def test_unknown_production_start_exports_without_a_date(self):
        ca_id = complete(self.master, prod_from=None, prod_span_status="unknown")
        self.export()
        self.assertNotIn("production", self.record(ca_id)["identity"])
        self.assertEqual(self.selector()[0], {ca_id})

    def test_engine_record_contract(self):
        ca_id = complete(self.master, offers=({}, {"market": "DE"}))
        self.export()
        record = self.record(ca_id)
        self.assertNotIn("registration", record)
        self.assertNotIn("model_year_from", record["identity"])
        self.assertNotIn("tco_ready", json.dumps(record))
        self.assertEqual([o["country"] for o in record["offers"]], ["AT"])
        self.assertEqual([o["country"] for o in self.record(ca_id, "DE")["offers"]], ["DE"])
        self.assertEqual(record["offers"][0]["valid_to"], "2026-12-31")
        self.assertEqual(record["offers"][0]["valid_from"], "2026-01-01")
        for path in ("variant_id", "identity.powertrain", "identity.vehicle_class", "dimensions.own_weight_kg",
                     "energy.consumption_wh_km.real_world", "offers.0.list_price_minor"):
            self.assertIn(path, record["field_provenance"])
        from jsonschema import Draft202012Validator
        schema = json.loads((ROOT / "schemas/vehicle-variant.schema.json").read_text(encoding="utf-8"))
        self.assertEqual([e.message for e in Draft202012Validator(schema).iter_errors(record)], [])

    def test_production_interval_needs_public_rights(self):
        ids = {}
        for variant, rights in (("rwd", "open"), ("awd", "restricted")):
            ids[rights] = complete(self.master, variant)
            conn = index_db.connect(self.master)
            insert(conn, "production_interval", ca_id=ids[rights], from_state="closed", from_value="2025",
                   from_precision="year", to_state="unknown", evidence_ref="test", rights_status=rights,
                   source_licence="CC0 1.0", source_url="https://example.test")
            conn.close()
        self.export()
        read = lambda key: self.record(ids[key])["identity"]
        self.assertEqual(read("open")["production"]["from"], "2025")
        self.assertNotIn("production", read("restricted"))

    def test_selector_build_never_overwrites_another_database(self):
        other = self.tmp / "other.sqlite3"
        other.write_bytes(b"keep me")
        for target in (other, self.tmp / "carautopsy.db"):
            with self.assertRaises((ValueError, index_db.MasterError)):
                exporter.build_selector_index(self.master, target, as_of=AS_OF)
        self.assertEqual(other.read_bytes(), b"keep me")

    def test_evidence_applies_only_to_its_market_and_keeps_its_binding(self):
        ca_id = complete(self.master, offers=({}, {"market": "DE"}))
        conn = index_db.connect(self.master)
        field = "energy.battery_usable_wh"
        insert(conn, "evidence_artifacts", artifact_ref="test/a.txt", sha256="a" * 64, edition="e1",
               captured_utc="2026-12-11", rights_status="open", local_only=0)
        binding = dict(artifact_ref="test/a.txt", artifact_sha256="a" * 64, edition="e1", locator="p1",
                       identity_sha256="b" * 64, measurement_basis="test", acceptance_receipt="r1")
        insert(conn, "source_assertions", ca_id=ca_id, field_name=field, value_text="60000", market="AT",
               status="approximate", confidence="estimated", source_url="https://example.test",
               rights_status="open", source_licence="CC0 1.0", is_selected=1, **binding)
        conn.close()
        self.export()
        entry = self.record(ca_id)["field_provenance"][field]
        self.assertEqual({k: entry[k] for k in binding}, binding)
        self.assertEqual((entry["variant_id"], entry["market"]), (ca_id, "AT"))
        self.assertNotIn(field, self.record(ca_id, "DE")["field_provenance"])
        self.assertNotIn("battery_usable_wh", self.record(ca_id, "DE")["energy"])

    def test_wrong_weight_or_power_basis_never_substitutes(self):
        ca_id = complete(self.master)
        conn = index_db.connect(self.master)
        conn.execute("UPDATE source_assertions SET is_selected = 0 WHERE field_name = 'dimensions.own_weight_kg'")
        insert(conn, "source_assertions", ca_id=ca_id, field_name="dimensions.own_weight_kg", value_text="1900",
               status="approximate", confidence="estimated", measurement_basis="eu_mro", source_url="https://example.test",
               rights_status="open", source_licence="CC0 1.0", is_selected=1)
        conn.close()
        self.assertIn("dimensions.own_weight_kg", self.export()["excluded"][ca_id])

    def test_at13_deterministic_exports_and_disposable_index(self):
        complete(self.master)
        complete(self.master, "awd")
        before = self.files(self.tmp)
        self.export()
        self.export(out=self.tmp / "again")
        self.assertEqual(self.files(), self.files(self.tmp / "again"))
        first, second = self.tmp / "index" / "a.sqlite3", self.tmp / "index" / "b.sqlite3"
        self.assertEqual(exporter.build_selector_index(self.master, first, as_of=AS_OF), 4)  # 2 configurations x 2 markets
        exporter.build_selector_index(self.master, second, as_of=AS_OF)
        self.assertEqual(first.read_bytes(), second.read_bytes())
        self.assertEqual(self.files(self.tmp)["master.sqlite3"], before["master.sqlite3"])
        with self.assertRaisesRegex(ValueError, "overwrite the master"):
            exporter.build_selector_index(self.master, self.master, as_of=AS_OF)

    def test_legacy_path_and_master_never_mix(self):
        with self.assertRaisesRegex(ValueError, "only v2.0"):
            exporter.build(self.master, self.out)



class ArtifactRights(unittest.TestCase):
    """WO-1d T1: an assertion is never more open or less local than its artifact (direct SQL, no helper)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.master = master(self.tmp)
        self.ca_id = index_db.mint(self.master)
        self.conn = index_db.connect(self.master)
        self.addCleanup(self.conn.close)
        from index_fixtures import config
        config(self.conn, self.ca_id)

    def artifact(self, ref, rights="unknown", local_only=1):
        insert(self.conn, "evidence_artifacts", artifact_ref=ref, sha256="a" * 64, edition="e1", captured_utc="x",
               rights_status=rights, local_only=local_only)

    def bound(self, ref, **values):
        base = dict(ca_id=self.ca_id, field_name="energy.battery_usable_wh", value_text="1", status="approximate",
                    confidence="estimated", artifact_ref=ref, artifact_sha256="a" * 64, edition="e1",
                    rights_status="open", source_licence="CC0 1.0", source_url="https://example.test", local_only=0)
        return insert(self.conn, "source_assertions", **{**base, **values})

    def test_open_nonlocal_assertion_on_a_closed_artifact_is_refused(self):
        for number, (rights, local_only) in enumerate((("unknown", 1), ("restricted", 0), ("research_only", 0),
                                                        ("open", 1))):
            ref = f"t/{number}.txt"
            self.artifact(ref, rights, local_only)
            with self.assertRaisesRegex(sqlite3.IntegrityError, "exceed its artifact"):
                self.bound(ref)

    def test_a_narrower_assertion_is_allowed_and_update_cannot_widen_it(self):
        # Rights backstop in isolation: widening past the artifact's rights must fail
        # with the rights trigger's error specifically. The older immutability trigger
        # (trg_sa_update, 0002) fires first on these columns, so drop it in this
        # disposable fixture to prove the 0006 backstop independently; ordinary
        # immutability is covered by the other immutability tests on fresh masters.
        self.conn.execute("DROP TRIGGER trg_sa_update")
        self.artifact("t/ok.txt", "attribution", 0)
        assertion_id = self.bound("t/ok.txt", rights_status="restricted", local_only=1)
        with self.assertRaisesRegex(sqlite3.IntegrityError, "exceed its artifact"):
            self.conn.execute("UPDATE source_assertions SET rights_status = ? WHERE assertion_id = ?",
                              ("open", assertion_id))
        # Locality backstop in isolation: a local-only artifact admits only local-only
        # assertions, and updating one to nonlocal must fail the same specific check.
        self.artifact("t/local.txt", "open", 1)
        local_id = self.bound("t/local.txt", rights_status="restricted", local_only=1)
        with self.assertRaisesRegex(sqlite3.IntegrityError, "exceed its artifact"):
            self.conn.execute("UPDATE source_assertions SET local_only = 0 WHERE assertion_id = ?", (local_id,))

    def test_exporter_clamps_even_when_the_triggers_were_removed(self):
        self.artifact("t/x.txt", "restricted", 1)
        self.conn.execute("DROP TRIGGER trg_sa_rights_insert")
        self.bound("t/x.txt", status="approximate")
        rows = exporter._assertions(self.conn, "SELECT * FROM source_assertions WHERE ca_id = ?", (self.ca_id,))
        self.assertEqual((rows[0]["rights_status"], rows[0]["local_only"]), ("restricted", 1))
        self.assertFalse(exporter._usable(rows[0], "public", False))


class ExactIdentity(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.master = master(self.tmp)

    def flags(self, *ids):
        path = self.tmp / "s.sqlite3"
        exporter.build_selector_index(self.master, path, as_of=AS_OF)
        return {r[0]: r[1] for r in sqlite3.connect(path).execute("SELECT ca_id, exact_identity FROM selector WHERE market='AT'")}

    def test_a_shared_or_out_of_window_identifier_is_not_exact(self):
        one, two, late = (complete(self.master, name) for name in ("a", "b", "c"))
        conn = index_db.connect(self.master)
        def ident(ca_id, **kw):
            insert(conn, "vehicle_identifiers", namespace="AT_TYPE_CODE", market="AT", code=kw.pop("code", "X1"), ca_id=ca_id,
                   source_edition="e1", mapping_status="accepted", **kw)
        ident(one); ident(two)  # two configurations claim the same code
        ident(late, code="Y9", effective_from="2027-01-01")
        conn.close()
        self.assertEqual(self.flags(one, two, late), {one: 0, two: 0, late: 0})


class HistoricalOrderability(unittest.TestCase):
    """Historical rows keep every observation; the flag applies full cash prerequisites."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.master = master(self.tmp)
        self.count = 0

    def insert_offer(self, **overrides):
        self.count += 1
        ca_id = index_db.mint(self.master)
        conn = index_db.connect(self.master)
        try:
            config(conn, ca_id, f"hist{self.count}")
            offer(conn, ca_id, **{**ORDERABLE, **overrides})
        finally:
            conn.close()
        return ca_id

    def history(self, ca_id):
        conn = index_db.connect(self.master, readonly=True)
        try:
            rows = exporter._indicative(conn, ca_id, "AT", "public", False, AS_OF, exclude_chosen=False)
        finally:
            conn.close()
        self.assertEqual(len(rows), 1)
        return rows[0]

    def flag(self, **overrides):
        return self.history(self.insert_offer(**overrides))["confirmed_orderable"]

    def test_confirmed_requires_cash_eur_and_valid_current_dates(self):
        self.assertTrue(self.flag())
        self.assertTrue(self.flag(observed_at="2026-12-11"))
        for change in ({"offer_kind": "financing_linked"}, {"offer_kind": "promotion"},
                       {"offer_kind": "used_asking"}, {"currency": "USD"},
                       {"observed_at": "2027-01-01"}, {"valid_to": "2026-01-31"},
                       {"valid_from": "2027-01-01", "valid_to": "2027-02-01"},
                       {"availability": "used_only"}, {"availability": "discontinued"},
                       {"availability": "in_stock_only"}, {"availability": "unknown"},
                       {"valid_from_basis": "observation_date"}):
            self.assertFalse(self.flag(**change), change)

    def test_unsupported_leasing_enum_is_rejected_at_ingestion(self):
        ca_id = index_db.mint(self.master)
        conn = index_db.connect(self.master)
        self.addCleanup(conn.close)
        config(conn, ca_id, "hist-leasing")
        with self.assertRaises(sqlite3.IntegrityError):
            offer(conn, ca_id, **{**ORDERABLE, "offer_kind": "leasing_linked"})

    def test_impossible_or_missing_dates_are_rejected_and_never_confirmed(self):
        ca_ids = [index_db.mint(self.master) for _ in range(3)]
        conn = index_db.connect(self.master)
        self.addCleanup(conn.close)
        for number, (ca_id, change) in enumerate(zip(ca_ids, ({"observed_at": "2026-02-30"},
                                                               {"valid_from": None},
                                                               {"valid_to": "2026-02-30"}))):
            config(conn, ca_id, f"datecheck{number}")
            with self.assertRaises(sqlite3.IntegrityError, msg=str(change)):
                offer(conn, ca_id, **{**ORDERABLE, **change})
        base = dict(offer_kind="list_cash", currency="EUR", observed_at="2026-02-30",
                    valid_from_basis="stated", availability="orderable",
                    valid_from="2026-01-01", valid_to="2026-12-31")
        self.assertFalse(index_db.confirmed_orderable(base, AS_OF))
        self.assertFalse(index_db.confirmed_orderable({**base, "observed_at": None,
                                                       "valid_from": "2026-02-30"}, AS_OF))

    def test_failed_observation_is_retained_with_original_source_and_amount(self):
        ca_id = self.insert_offer(offer_kind="financing_linked", list_price_gross_minor=4123400,
                                  source_url="https://example.test/offer")
        row = self.history(ca_id)
        self.assertEqual((row["offer_kind"], row["availability"], row["confirmed_orderable"]),
                         ("financing_linked", "orderable", False))
        self.assertEqual((row["list_price_minor"], row["source_url"], row["license"]),
                         (4123400, "https://example.test/offer", "CC0 1.0"))

    def test_valid_cash_selection_is_unchanged_and_history_excludes_chosen(self):
        good = complete(self.master, "cashgood")
        financing = complete(self.master, "cashfin", offers=({"offer_kind": "financing_linked"},))
        out = self.tmp / "out"
        exporter.build_v21(self.master, out, mode="public", as_of=AS_OF)
        published = exporter.index_publish.load(out)
        record = json.loads((published / "variants" / "AT" / f"{good}.json").read_text(encoding="utf-8"))
        self.assertEqual(record["offers"][0]["list_price_minor"], 4000000)
        self.assertFalse((published / "indicative" / "AT" / f"{good}.json").exists())
        history = json.loads((published / "indicative" / "AT" / f"{financing}.json").read_text(encoding="utf-8"))
        self.assertEqual((history[0]["offer_kind"], history[0]["confirmed_orderable"],
                          history[0]["list_price_minor"]), ("financing_linked", False, 4000000))
        selector = self.tmp / "selector.sqlite3"
        exporter.build_selector_index(self.master, selector, as_of=AS_OF)
        conn = sqlite3.connect(selector)
        try:
            rows = {row[0]: (row[1], row[2]) for row in conn.execute(
                "SELECT ca_id, commercial, price_minor FROM selector WHERE market = 'AT'")}
        finally:
            conn.close()
        self.assertEqual(rows[good], ("confirmed_orderable", 4000000))
        self.assertEqual(rows[financing], ("none", None))


class OfferAmbiguity(unittest.TestCase):
    """WO-1d T3: same price and dates but a different source, licence or terms is still a competing offer."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.master = master(self.tmp)

    def level(self, *offers):
        self.count = getattr(self, "count", 0) + 1
        ca_id = complete(self.master, f"amb{self.count}", offers=offers)
        conn = index_db.connect(self.master, readonly=True)
        try:
            return exporter._commercial(conn, ca_id, "AT", AS_OF)[0]
        finally:
            conn.close()

    def test_same_price_and_dates_with_a_different_label_source_or_licence_compete(self):
        self.assertEqual(self.level({}, {"offer_label": "b"}), "ambiguous")
        self.assertEqual(self.level({}, {"offer_label": "b", "source_url": "https://example.test/other"}), "ambiguous")
        self.assertEqual(self.level({}, {"offer_label": "b", "source_licence": "CC-BY 4.0"}), "ambiguous")
        self.assertEqual(self.level({}, {"offer_label": "b", "rights_status": "restricted"}), "ambiguous")

    def test_a_single_offer_stays_unambiguous_and_future_observations_price_nothing(self):
        self.assertEqual(self.level({}), "confirmed_orderable")
        self.assertEqual(self.level({"observed_at": "2027-01-01"}), "none")  # observation in the future


if __name__ == "__main__":
    unittest.main()
