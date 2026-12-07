"""Regression tests for OPERATION ROSETTA R-INT-010 deliverables.

Covers: rosetta_r_int_010_digest.json schema/provenance/scope, XPENG B002 visual-render
corrections applied to the consolidated inventory, XPENG G9L Ultra variants, MG Europe
B001 enrichment (MG4 Urban / MGS5 EV / MG HS PHEV / IM5), zero null-to-zero coercions,
and proof that the R-INT-008 digest artifacts were not altered.
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (str(ROOT), str(ROOT / "scripts")):
    if p not in sys.path:
        sys.path.insert(0, p)


class RosettaRInt010Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.digest = json.loads((ROOT / "data/inventory/rosetta_r_int_010_digest.json").read_text(encoding="utf-8"))
        cls.digest_text = (ROOT / "data/inventory/rosetta_r_int_010_digest.json").read_text(encoding="utf-8")
        cls.inv = json.loads((ROOT / "data/inventory/consolidated_vehicle_inventory.json").read_text(encoding="utf-8"))
        cls.by_id = {c["config_id"]: c for c in cls.inv["configurations"]}
        cls.r8_digest = json.loads((ROOT / "data/inventory/rosetta_r_int_008_digest.json").read_text(encoding="utf-8"))

    # --- digest schema, provenance, scope ---

    def test_digest_schema_and_source_provenance(self) -> None:
        self.assertEqual(self.digest["schema_version"], 1)
        self.assertEqual(self.digest["work_order"], "R-INT-010")
        self.assertEqual(self.digest["scope"], "PUBLIC_ONLY")
        prov = self.digest["source_provenance"]
        self.assertIn("c9a0615", prov["xpeng_b003"]["commit"])
        self.assertIn("a9d9208", prov["mg_b001"]["commit"])
        for lane in ("xpeng_b003", "mg_b001"):
            self.assertGreaterEqual(len(prov[lane]["files"]), 2)
            for f in prov[lane]["files"]:
                self.assertRegex(f["sha256"], r"^[0-9a-f]{64}$")
                self.assertGreater(f["bytes"], 0)
                self.assertTrue(f["path"].startswith("data/research/red-dragon/cline/"))
        self.assertTrue(prov["b003_source_manifest"]["structure_ok"])
        self.assertGreaterEqual(prov["b003_source_manifest"]["source_count"], 10)
        self.assertTrue(prov["mg_sources"]["structure_ok"])
        self.assertEqual(prov["mg_sources"]["source_count"], 7)
        self.assertEqual(len(prov["mg_sources"]["ledger_targets"]), 8)
        self.assertTrue(self.digest["verification"]["expected_value_checks_all_ok"])
        self.assertTrue(self.digest["verification"]["scope_scan_clean"])

    def test_digest_contains_zero_restricted_scope_strings(self) -> None:
        low = self.digest_text.lower()
        self.assertNotIn("local_only", low)
        self.assertNotIn("eurotax_restricted", low)

    def test_duplicate_collisions_and_gaps_preserved(self) -> None:
        col = self.digest["duplicate_collisions_preserved"]
        ids = [c["id"] for c in col["b002_b003_collisions"]]
        self.assertEqual(ids, ["RDX-D01", "RDX-D02", "RDX-D03", "RDX-D04", "RDX-D05"])
        anomaly_ids = [a["id"] for a in col["document_anomalies"]]
        self.assertEqual(anomaly_ids, ["RDX-A01", "RDX-A02", "RDX-A03", "RDX-A04"])
        gap_ids = [g["id"] for g in self.digest["gaps_preserved"]]
        self.assertEqual(gap_ids, [f"RDX3-G{i:02d}" for i in range(1, 10)])
        self.assertTrue(self.digest["xpeng_b002_corrections"]["retraction_rdx_c05"])
        self.assertTrue(self.digest["provisional_notices_preserved"])

    # --- B002 corrections ---

    def test_b002_correction_records_exact_values(self) -> None:
        corr = {c["correction_id"]: c for c in self.digest["xpeng_b002_corrections"]["corrections"]}
        self.assertEqual(len(corr), 13)
        self.assertEqual(corr["x9_de_2026_11.cell_type"]["corrected"], "NCM")
        self.assertEqual(corr["x9_de_2026_11.battery_gross_kwh"]["corrected"], 110.0)
        self.assertEqual(corr["x9_de_2026_11.battery_net_kwh"]["corrected"], 106.7)
        self.assertEqual(corr["x9_de_2026_11.dc_peak_kw"]["corrected"], 542.0)
        self.assertEqual(corr["g6_de_2026_10.long_range_rated_power_kw"]["corrected"], 110.0)
        self.assertEqual(corr["g6_de_2026_10.long_range_torque_nm"]["corrected"], 440.0)
        self.assertEqual(corr["g6_de_2026_10.awd_dc_peak_kw"]["corrected"], 451.0)
        self.assertEqual(corr["g9_de_2026_10.dc_peak_std"]["corrected"], 445.0)
        self.assertEqual(corr["g9_de_2026_10.dc_peak_long_awd"]["corrected"], 525.0)
        self.assertEqual(corr["l03_de_2026_10.confirmed_no_corrections"]["corrected"], "CONFIRMED correct")

    def test_consolidated_x9_long_range_corrected(self) -> None:
        c = self.by_id["xpeng.x9.h93aevr.long-range-fwd.my2026.bev"]
        self.assertEqual(c["specs"]["battery_gross_kwh"], 110.0)
        self.assertEqual(c["specs"]["battery_usable_kwh"], 106.7)
        self.assertEqual(c["specs"]["wltp_range_km"], 615.0)  # confirmed unchanged by addendum
        self.assertIn("XPENG_X9_LR_AWD_CHEMISTRY_NCM_CORRECTED_BY_B003", c["evidence_flags"])
        self.assertIn("XPENG_B003_B002_CORRECTION_APPLIED", c["evidence_flags"])
        assertions = {(a["field"], a["value"]) for a in c["spec_assertions"]}
        self.assertIn(("xpeng_dc_peak_kw", 542.0), assertions)
        self.assertIn(("xpeng_ac_time_5_100_h", 11.0), assertions)
        stale = [
            a for a in c["spec_assertions"]
            if a["field"] in ("battery_gross_kwh", "battery_usable_kwh")
            and a["value"] in (94.8, 93.9)
            and a["source_id"].startswith("NEXUS-301:")
        ]
        self.assertEqual(stale, [], "superseded B002 battery assertions must be removed from X9 Long Range")

    def test_consolidated_x9_standard_range_untouched(self) -> None:
        c = self.by_id["xpeng.x9.h93aevr.standard-range-fwd.my2026.bev"]
        self.assertEqual(c["specs"]["battery_gross_kwh"], 94.8)
        self.assertEqual(c["specs"]["battery_usable_kwh"], 93.9)
        self.assertNotIn("XPENG_X9_LR_AWD_CHEMISTRY_NCM_CORRECTED_BY_B003", c["evidence_flags"])

    def test_consolidated_g6_g9_corrections_applied(self) -> None:
        g6_lr = self.by_id["xpeng.g6.oct-2026-facelift.rwd-long-range.my2026.bev"]
        rated = {(a["field"], a["value"]) for a in g6_lr["spec_assertions"]}
        self.assertIn(("xpeng_brochure_rated_power_kw_provisional", 110.0), rated)
        self.assertNotIn(("xpeng_brochure_rated_power_kw_provisional", 160.0), rated)
        self.assertIn(("xpeng_torque_nm", 440.0), rated)
        self.assertIn(("xpeng_dc_peak_kw", 451.0), rated)
        self.assertIn(("xpeng_ac_time_5_100_h", 9.2), rated)
        g6_awd = self.by_id["xpeng.g6.oct-2026-facelift.awd-performance.my2026.bev"]
        awd = {(a["field"], a["value"]) for a in g6_awd["spec_assertions"]}
        self.assertIn(("xpeng_dc_peak_kw", 451.0), awd)
        self.assertIn(("xpeng_ac_time_5_100_h", 9.2), awd)
        g9_std = self.by_id["xpeng.g9.oct-2026-facelift.rwd-standard-range.my2026.bev"]
        self.assertIn(("xpeng_dc_peak_kw", 445.0), {(a["field"], a["value"]) for a in g9_std["spec_assertions"]})
        for cid in ("xpeng.g9.oct-2026-facelift.rwd-long-range.my2026.bev", "xpeng.g9.oct-2026-facelift.awd-performance.my2026.bev"):
            self.assertIn(("xpeng_dc_peak_kw", 525.0), {(a["field"], a["value"]) for a in self.by_id[cid]["spec_assertions"]})
        # Historical G9 edition must stay outside the g9-de-2026-10 correction scope
        hist = self.by_id["xpeng.g9.oct-2025-historical.rwd-long-range.my2025.bev"]
        self.assertNotIn("XPENG_B003_B002_CORRECTION_APPLIED", hist["evidence_flags"])

    def test_l03_configs_visually_confirmed_flag(self) -> None:
        l03 = [c for c in self.inv["configurations"] if c["config_id"].startswith("xpeng.l03.")]
        self.assertEqual(len(l03), 5)
        for c in l03:
            self.assertIn("XPENG_L03_B003_MERGED_CELLS_VISUALLY_CONFIRMED", c["evidence_flags"])
            self.assertIn("XPENG_B003_B002_CORRECTION_APPLIED", c["evidence_flags"])

    # --- XPENG G9L variants ---

    def test_g9l_digest_records_exact_values(self) -> None:
        recs = self.digest["xpeng_g9l_variants"]
        self.assertEqual(len(recs), 3)
        by_oid = {r["observation_id"]: r for r in recs}
        self.assertEqual(
            sorted(r["price_eur_from_de"] for r in recs),
            [74600.0, 79600.0, 85600.0],
        )
        self.assertEqual(by_oid["DRAGON_XPENG_G9L_RWD_LRU_7S"]["peak_power_kw"], 270.0)
        self.assertEqual(by_oid["DRAGON_XPENG_G9L_AWD_PU_7S"]["peak_power_kw"], 430.0)
        self.assertEqual(by_oid["DRAGON_XPENG_G9L_AWD_PU_6S"]["seats"], 6)
        self.assertEqual(by_oid["DRAGON_XPENG_G9L_RWD_LRU_7S"]["range_wltp_km"], 591.0)
        self.assertEqual(by_oid["DRAGON_XPENG_G9L_AWD_PU_7S"]["range_wltp_km"], 553.0)
        for r in recs:
            self.assertEqual(r["battery_unspecified_kwh"], 110.0)
            self.assertIn("NCM", r["battery_kwh_chemistry"])
            shared = r["shared_specs"]
            self.assertEqual(shared["dc_peak_kw"], 540)
            self.assertEqual(shared["at_price_eur_from"], 75600)
            self.assertIn("vorbehaltlich der finalen WLTP-Homologation", shared["consumption_wltp_kwh_100km"])
            self.assertIn("kerb_weight", shared["null_fields_with_reason"])
        self.assertTrue(by_oid["DRAGON_XPENG_G9L_RWD_LRU_7S"]["provisional_warning"])

    def test_consolidated_g9l_variants_present_with_prices_and_specs(self) -> None:
        expected = {
            "rwd-long-range-ultra-7-seater": (74600.0, 270.0, 591.0, 7),
            "awd-performance-ultra-7-seater": (79600.0, 430.0, 553.0, 7),
            "awd-performance-ultra-6-seater": (85600.0, 430.0, 553.0, 6),
        }
        for key, (price, peak, rng, seats) in expected.items():
            matches = [c for cid, c in self.by_id.items() if cid.startswith("xpeng.g9l.") and key in cid]
            self.assertEqual(len(matches), 1, f"expected exactly one consolidated G9L config for {key}")
            c = matches[0]
            self.assertEqual(c["make_slug"], "xpeng")
            self.assertEqual(c["model_slug"], "g9l")
            self.assertEqual(c["powertrain"], "BEV")
            self.assertEqual(c["specs"]["battery_unspecified_kwh"], 110.0)
            self.assertEqual(c["specs"]["electric_peak_power_kw"], peak)
            self.assertEqual(c["specs"]["wltp_range_km"], rng)
            de = [m for m in c["market_observations"] if m["market"] == "DE"]
            self.assertEqual([m["price_value"] for m in de], [price])
            self.assertEqual([m["price_basis"] for m in de], ["de_uvp_from_incl_19pct_mwst"])
            self.assertIn(("xpeng_seats", float(seats)), {(a["field"], a["value"]) for a in c["spec_assertions"]})
            self.assertIn(("xpeng_dc_peak_kw", 540.0), {(a["field"], a["value"]) for a in c["spec_assertions"]})
            self.assertIn("G9L_WLTP_CONSUMPTION_PROVISIONAL_PENDING_HOMOLOGATION", c["evidence_flags"])
            self.assertTrue(any("vorbehaltlich der finalen WLTP-Homologation" in n["reason"] for n in c["quarantine_notices"]))
        base = [c for cid, c in self.by_id.items() if cid.startswith("xpeng.g9l.") and "rwd-long-range-ultra-7-seater" in cid][0]
        at = [m for m in base["market_observations"] if m["market"] == "AT"]
        self.assertEqual([m["price_value"] for m in at], [75600.0])

    # --- MG B001 ---

    def test_mg4_urban_enrichment_without_corrupting_existing_records(self) -> None:
        std = self.by_id["mg.mg4-ev-urban.comfort-standard-range.unknown"]
        self.assertEqual(std["specs"]["battery_gross_kwh"], 42.8)
        self.assertEqual(std["specs"]["battery_usable_kwh"], 41.9)
        self.assertEqual(std["specs"]["electric_peak_power_kw"], 110.0)
        self.assertEqual(std["specs"]["wltp_consumption_kwh_100km"], 15.5)
        self.assertEqual(std["specs"]["wltp_range_km"], 325.0)  # pre-existing #195 value preserved
        self.assertEqual(std["specs"]["curb_weight_kg"], 1460.0)
        self.assertEqual(std["market_observations"][0]["price_value"], 19990.0)  # pre-existing AT promo price intact
        self.assertIn(("mg_dc_peak_kw", 82.0), {(a["field"], a["value"]) for a in std["spec_assertions"]})
        self.assertIn(("mg_torque_nm", 250.0), {(a["field"], a["value"]) for a in std["spec_assertions"]})
        long_ = self.by_id["mg.mg4-ev-urban.comfort-long-range.unknown"]
        self.assertEqual(long_["specs"]["battery_gross_kwh"], 53.9)
        self.assertEqual(long_["specs"]["battery_usable_kwh"], 52.8)
        self.assertEqual(long_["specs"]["electric_peak_power_kw"], 118.0)
        self.assertEqual(long_["specs"]["wltp_range_km"], 416.0)
        lux = self.by_id["mg.mg4-ev-urban.luxury-design-edition.bev"]
        self.assertEqual(lux["specs"]["battery_gross_kwh"], 53.9)
        self.assertEqual(lux["specs"]["battery_usable_kwh"], 52.8)
        # Pre-existing #195 values must NOT be overwritten by the B001 enrichment
        self.assertEqual(lux["specs"]["wltp_consumption_kwh_100km"], 16.0)
        self.assertEqual(lux["specs"]["wltp_range_km"], 405.0)
        self.assertIn(("wltp_consumption_kwh_100km", 15.5), {(a["field"], a["value"]) for a in lux["spec_assertions"] if a["source_id"].startswith("R-INT-010")})
        for c in (std, long_, lux):
            self.assertIn("MG_B001_PRIMARY_SOURCE_SHA256_PINNED", c["evidence_flags"])
            self.assertTrue(any(p.startswith("R-INT-010:a9d9208:mg-europe-b001") for p in c["provenance"]))

    def test_mgs5_and_hs_phev_enrichment(self) -> None:
        self.assertEqual(self.by_id["mg.mgs5-ev.comfort-standard-range.bev"]["specs"]["curb_weight_kg"], 1635.0)
        self.assertEqual(self.by_id["mg.mgs5-ev.comfort-long-range.bev"]["specs"]["curb_weight_kg"], 1680.0)
        self.assertEqual(self.by_id["mg.mgs5-ev.luxury-long-range.bev"]["specs"]["curb_weight_kg"], 1725.0)
        # Battery values corroborated (kept, plus additional B001 assertions)
        for cid, gross, usable in (
            ("mg.mgs5-ev.comfort-standard-range.bev", 49.0, 47.1),
            ("mg.mgs5-ev.comfort-long-range.bev", 64.0, 62.1),
            ("mg.mgs5-ev.luxury-long-range.bev", 64.0, 62.1),
        ):
            c = self.by_id[cid]
            self.assertEqual(c["specs"]["battery_gross_kwh"], gross)
            self.assertEqual(c["specs"]["battery_usable_kwh"], usable)
            self.assertIn(("mg_wltp_range_max_km", 480.0), {(a["field"], a["value"]) for a in c["spec_assertions"]})
        hs = self.by_id["mg.hs-phev-comfort-luxury.standard.phev"]
        self.assertEqual(hs["specs"]["battery_gross_kwh"], 21.4)
        self.assertEqual(hs["specs"]["battery_usable_kwh"], 20.1)
        self.assertEqual(hs["specs"]["system_power_kw"], 200.0)  # pre-existing #195 value preserved
        self.assertIn(("mg_phev_electric_range_wltp_km", 100.0), {(a["field"], a["value"]) for a in hs["spec_assertions"]})

    def test_mg_im5_configs_added_with_de_prices(self) -> None:
        premium = self.by_id["mg.im5.100-kwh-premium.rwd.bev"]
        awd = self.by_id["mg.im5.100-kwh-premium-awd.bev"]
        for c, peak, price in ((premium, 300.0, 53990.0), (awd, 553.0, 58990.0)):
            self.assertEqual(c["make"], "MG")
            self.assertEqual(c["model"], "IM5")
            self.assertEqual(c["powertrain"], "BEV")
            self.assertEqual(c["specs"]["battery_gross_kwh"], 100.0)
            self.assertEqual(c["specs"]["battery_usable_kwh"], 96.5)
            self.assertEqual(c["specs"]["electric_peak_power_kw"], peak)
            mo = c["market_observations"][0]
            self.assertEqual((mo["market"], mo["price_value"], mo["currency"]), ("DE", price, "EUR"))
        self.assertIn(("mg_peak_power_ps", 407.0), {(a["field"], a["value"]) for a in premium["spec_assertions"]})
        self.assertIn(("mg_peak_power_ps", 751.0), {(a["field"], a["value"]) for a in awd["spec_assertions"]})
        self.assertEqual(premium["drivetrain"], "RWD")
        self.assertEqual(awd["drivetrain"], "AWD")

    def test_zero_null_to_zero_coercions_on_touched_configs(self) -> None:
        touched_prefixes = ("xpeng.x9.", "xpeng.g6.oct-2026-facelift.", "xpeng.g9.oct-2026-facelift.", "xpeng.l03.", "xpeng.g9l.", "mg.")
        checked = 0
        for cid, c in self.by_id.items():
            if not cid.startswith(touched_prefixes):
                continue
            for field, val in c["specs"].items():
                self.assertNotEqual(val, 0, f"zero-coercion detected: {cid}.{field}")
            for m in c["market_observations"]:
                self.assertNotEqual(m["price_value"], 0, f"zero-coercion detected: {cid} price")
            checked += 1
        self.assertGreaterEqual(checked, 20)
        # The MG4 Urban price gap stays null-with-reason in the digest (never coerced to 0)
        mg4_std = [r for r in self.digest["mg_b001_observations"] if r["observation_id"] == "DRAGON_MG_MG4URBAN_STD"][0]
        self.assertIsNone(mg4_std["fields"]["price_eur"])
        self.assertTrue(mg4_std["fields"]["price_gap_reason"])

    def test_r_int_008_digest_artifacts_untouched(self) -> None:
        self.assertEqual(
            set(self.r8_digest.keys()) - {"xpeng_swiss_tg_33"},
            {"schema_version", "generated_at", "pr_314_xpeng", "xpeng_b002", "omoda_jaecoo_299", "exeed_300"},
        )
        if "xpeng_swiss_tg_33" in self.r8_digest:
            self.assertEqual(self.r8_digest["xpeng_swiss_tg_33"], [])
        self.assertNotIn("r_int_010", self.r8_digest)
        xb = self.r8_digest["xpeng_b002"]
        self.assertEqual(xb["parsed_variant_rows_total"], 36)
        self.assertEqual(xb["parsed_editions_count"], 12)


if __name__ == "__main__":
    unittest.main()
