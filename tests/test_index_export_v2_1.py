"""WO-1c AT-6..AT-9, AT-13: public and internal export, projections."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from index_fixtures import AS_OF, ROOT, complete, digest, index_db, insert, master, offer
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
        return {p.relative_to(out).as_posix(): p.read_bytes() for p in sorted(out.rglob("*")) if p.is_file()}

    def exported(self):
        return {p.stem for p in (self.out / "variants").glob("*.json")}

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
        self.assertEqual(listed, {name: digest(self.out / name) for name in files})

    def test_unrelated_directory_is_never_replaced(self):
        (self.out / "keep").mkdir(parents=True)
        (self.out / "keep" / "me.txt").write_text("x")
        with self.assertRaisesRegex(ValueError, "not a previous export"):
            self.export()
        self.assertTrue((self.out / "keep" / "me.txt").exists())

    def test_at9_market_currency_powertrain_and_offer_guards(self):
        good = complete(self.master)
        complete(self.master, "ch", offers=({"market": "CH", "currency": "CHF"},))
        complete(self.master, "chf", offers=({"currency": "CHF"},))
        complete(self.master, "hev", powertrain="hev")
        complete(self.master, "two", offers=({}, {"offer_label": "other"}))
        complete(self.master, "expired", offers=({"valid_to": "2026-01-31"},))
        complete(self.master, "finance", offers=({"offer_kind": "financing_linked"},))
        result = self.export()
        self.assertEqual(self.exported(), {good})
        self.assertEqual(len(result["excluded"]), 6)

    def test_restricted_identity_withheld_despite_authorized_numerics(self):
        import index_fixtures
        ca_id = index_db.mint(self.master)
        conn = index_db.connect(self.master)
        try:
            index_fixtures.config(conn, ca_id)
            for field, value, basis in index_fixtures.VALUES:
                index_fixtures.assertion(conn, ca_id, field, value, measurement_basis=basis,
                                        rights_status="open", source_licence="CC0 1.0")
            for field, value in (("identity.make", "test"), ("identity.model", "Model A"),
                                ("identity.generation", "Gen1"), ("identity.variant_name", "rwd"),
                                ("identity.drivetrain", "RWD"), ("identity.make_slug", "test"),
                                ("identity.model_slug", "model-a"), ("identity.generation_slug", "gen1"),
                                ("identity.variant_slug", "rwd")):
                index_fixtures.assertion(conn, ca_id, field, value, rights_status="restricted",
                                        source_licence="CC0 1.0")
            index_fixtures.offer(conn, ca_id)
        finally:
            conn.close()
        self.export()
        self.assertNotIn(ca_id, self.exported())
        self.assertIn(ca_id, self.export()["excluded"])

    def test_engine_record_contract(self):
        ca_id = complete(self.master, offers=({"valid_to": "2026-12-31"}, {"market": "DE"}))
        self.export()
        record = json.loads((self.out / "variants" / f"{ca_id}.json").read_text())
        self.assertNotIn("registration", record)
        self.assertNotIn("model_year_from", record["identity"])
        self.assertNotIn("tco_ready", json.dumps(record))
        self.assertEqual([o["country"] for o in record["offers"]], ["AT", "DE"])
        self.assertEqual(record["offers"][0]["valid_to"], "2026-12-31")
        self.assertIsNone(record["offers"][0]["valid_from"])  # only an observation date
        for path in ("variant_id", "identity.powertrain", "identity.vehicle_class", "dimensions.own_weight_kg",
                     "energy.consumption_wh_km.real_world", "offers.1.list_price_minor"):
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
        read = lambda key: json.loads((self.out / "variants" / f"{ids[key]}.json").read_text())["identity"]
        self.assertEqual(read("open")["production"]["from"], "2025")
        self.assertNotIn("production", read("restricted"))

    def test_selector_build_never_overwrites_another_database(self):
        other = self.tmp / "other.sqlite3"
        other.write_bytes(b"keep me")
        for target in (other, self.tmp / "carautopsy.db"):
            with self.assertRaises((ValueError, index_db.MasterError)):
                exporter.build_selector_index(self.master, target, as_of=AS_OF)
        self.assertEqual(other.read_bytes(), b"keep me")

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
        self.assertEqual(exporter.build_selector_index(self.master, first, as_of=AS_OF), 2)
        exporter.build_selector_index(self.master, second, as_of=AS_OF)
        self.assertEqual(first.read_bytes(), second.read_bytes())
        self.assertEqual(self.files(self.tmp)["master.sqlite3"], before["master.sqlite3"])
        with self.assertRaisesRegex(ValueError, "overwrite the master"):
            exporter.build_selector_index(self.master, self.master, as_of=AS_OF)

    def test_legacy_path_and_master_never_mix(self):
        with self.assertRaisesRegex(ValueError, "only v2.0"):
            exporter.build(self.master, self.out)


if __name__ == "__main__":
    unittest.main()
