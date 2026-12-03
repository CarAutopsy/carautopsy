"""Adversarial & contract tests for the offline RDW Socrata adapter (A21)."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from rdw_offline_adapter import (  # noqa: E402
    NL_MASS_DEFINITION_NOTE,
    RdwAdapterError,
    guard_safe_path,
    main,
    run_rdw_offline_adapter,
)

FIXTURE_DIR = ROOT / "tests" / "fixtures" / "rdw_offline"
CORE_PATH = FIXTURE_DIR / "sample_m9d7_ebf2.json"
FUEL_PATH = FIXTURE_DIR / "sample_8ys7_d773.json"
META_PATH = FIXTURE_DIR / "sample_metadata.json"


class RdwOfflineAdapterTests(unittest.TestCase):
    def test_aggregates_by_tvv_strips_pii_and_isolates_at_eigengewicht(self) -> None:
        report = run_rdw_offline_adapter(CORE_PATH, FUEL_PATH, META_PATH)
        self.assertEqual(report["network_calls"], 0)
        self.assertEqual(report["catalog_writes"], 0)
        self.assertTrue(report["pii_stripped"])
        self.assertEqual(report["market"], "NL")
        self.assertFalse(report["austrian_statutory_equivalent"])
        self.assertEqual(report["tvv_group_count"], 2)

        serialized = json.dumps(report)
        for forbidden in ("kenteken", "SYN001", "SYN002", "SYN003", "vin"):
            self.assertNotIn(forbidden, serialized)

        # TIGUAN diesel TVV group sorts before EV3 e6* or after by type_approval_number
        by_ta = {rec["tvv"]["type_approval_number"]: rec for rec in report["records"]}
        ev3 = by_ta["e6*2018/858*00331*01"]
        self.assertEqual(ev3["identity"]["powertrain"], "bev")
        self.assertIsNone(ev3["identity"]["drivetrain"])
        self.assertEqual(ev3["powertrain_specs"]["continuous_power_30min_kw"], 50.0)
        self.assertEqual(ev3["powertrain_specs"]["continuous_power_30min_w"], 50000)
        self.assertEqual(ev3["dimensions"]["mass_in_running_order_kg"], 1885.0)
        self.assertEqual(ev3["dimensions"]["nl_unladen_mass_kg"], 1785.0)
        self.assertEqual(ev3["dimensions"]["nl_unladen_definition_tag"], NL_MASS_DEFINITION_NOTE)
        self.assertEqual(ev3["dimensions"]["max_permissible_mass_kg"], 2355.0)
        self.assertIsNone(ev3["dimensions"]["own_weight_kg"])
        # Wheel-dependent WLTP conflict preserved as observations rather than silently overwritten
        self.assertIn("wltp_electric_wh_km", ev3["intra_tvv_conflicts"])
        self.assertEqual(ev3["wltp"]["electric_consumption_observations_wh_km"], [149.0, 158.0])

        tiguan = by_ta["e1*2018/858*00302*09"]
        self.assertEqual(tiguan["identity"]["powertrain"], "ice_diesel")
        self.assertEqual(tiguan["powertrain_specs"]["engine_displacement_cm3"], 1968)
        self.assertEqual(tiguan["powertrain_specs"]["peak_power_kw"], 110.0)
        self.assertEqual(tiguan["wltp"]["co2_wltp_gpkm"], 143.0)
        self.assertIsNone(tiguan["dimensions"]["own_weight_kg"])

    def test_rejects_bad_metadata_duplicate_keys_and_missing_join(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            meta = json.loads(META_PATH.read_text(encoding="utf-8"))
            meta["datasets"]["8ys7-d773"]["columns"] = [{"fieldName": "kenteken"}]
            bad_meta = Path(tmp) / "bad_meta.json"
            bad_meta.write_text(json.dumps(meta), encoding="utf-8")
            with self.assertRaisesRegex(RdwAdapterError, "missing required field definitions"):
                run_rdw_offline_adapter(CORE_PATH, FUEL_PATH, bad_meta)

            dup = Path(tmp) / "dup.json"
            dup.write_text('[{"kenteken": "X", "kenteken": "Y"}]', encoding="utf-8")
            with self.assertRaisesRegex(RdwAdapterError, "Duplicate JSON object key"):
                run_rdw_offline_adapter(dup, FUEL_PATH, META_PATH)

            orphan_core = Path(tmp) / "orphan.json"
            orphan_core.write_text(
                json.dumps([{
                    "kenteken": "ORPHAN99",
                    "merk": "KIA",
                    "handelsbenaming": "EV3",
                    "variant": "F5E22",
                    "uitvoering": "E11AZ1",
                    "typegoedkeuringsnummer": "e6*2018/858*00331*01",
                    "massa_rijklaar": "1885",
                    "toegestane_maximum_massa_voertuig": "2355",
                }]),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(RdwAdapterError, "no matching 8ys7-d773"):
                run_rdw_offline_adapter(orphan_core, FUEL_PATH, META_PATH)

    def test_blocks_overwrite_protected_dirs_and_verified_binding(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_file = Path(tmp) / "rdw.json"
            rc = main(["--core", str(CORE_PATH), "--fuel", str(FUEL_PATH), "--metadata", str(META_PATH), "--out", str(out_file)])
            self.assertEqual(rc, 0)
            with self.assertRaisesRegex(RdwAdapterError, "overwrite"):
                main(["--core", str(CORE_PATH), "--fuel", str(FUEL_PATH), "--metadata", str(META_PATH), "--out", str(out_file)])

        with self.assertRaisesRegex(RdwAdapterError, "protected directory"):
            guard_safe_path(ROOT / "catalog" / "variants" / "x.json", is_output=True)
        with self.assertRaisesRegex(RdwAdapterError, "protected directory"):
            guard_safe_path(ROOT / "staging" / "x.json", is_output=True)
        with self.assertRaisesRegex(RdwAdapterError, "VERIFIED_RETRIEVAL_AVAILABLE"):
            run_rdw_offline_adapter(CORE_PATH, FUEL_PATH, META_PATH, verified_binding={"license_verified": True})


class RdwAuditRegressionTests(unittest.TestCase):
    """Regressions for the independent A21 audit findings on #242."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.core = json.loads(CORE_PATH.read_text(encoding="utf-8"))
        self.fuel = json.loads(FUEL_PATH.read_text(encoding="utf-8"))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _run(self, core=None, fuel=None):
        core_path = self.tmp / "core.json"
        fuel_path = self.tmp / "fuel.json"
        core_path.write_text(json.dumps(core if core is not None else self.core), encoding="utf-8")
        fuel_path.write_text(json.dumps(fuel if fuel is not None else self.fuel), encoding="utf-8")
        return run_rdw_offline_adapter(core_path, fuel_path, META_PATH)

    def _core_with(self, row: int, **fields):
        core = json.loads(json.dumps(self.core))
        core[row].update(fields)
        return core

    def _assert_fails_without_echo(self, secret: str, **kwargs) -> None:
        with self.assertRaises(RdwAdapterError) as ctx:
            self._run(**kwargs)
        self.assertNotIn(secret, str(ctx.exception))

    def test_duplicate_plates_rejected(self) -> None:
        with self.assertRaisesRegex(RdwAdapterError, "duplicates an earlier vehicle"):
            self._run(core=self.core + [dict(self.core[0])])
        with self.assertRaisesRegex(RdwAdapterError, "duplicates an earlier fuel record"):
            self._run(fuel=self.fuel + [dict(self.fuel[0])])
        renumbered = dict(self.fuel[0], brandstof_volgnummer="2")
        with self.assertRaisesRegex(RdwAdapterError, "duplicates an earlier fuel record"):
            self._run(fuel=self.fuel + [renumbered])

    def test_conflicting_fuel_records_rejected(self) -> None:
        diesel_on_bev = dict(self.fuel[0], brandstof_volgnummer="2", brandstof_omschrijving="Diesel")
        with self.assertRaisesRegex(RdwAdapterError, "Conflicting RDW fuel records"):
            self._run(fuel=self.fuel + [diesel_on_bev])
        petrol_on_diesel = dict(self.fuel[2], brandstof_volgnummer="2", brandstof_omschrijving="Benzine")
        with self.assertRaisesRegex(RdwAdapterError, "several combustion fuels"):
            self._run(fuel=self.fuel + [petrol_on_diesel])
        # A declared hybrid class makes combustion + electric legitimate.
        fuel = json.loads(json.dumps(self.fuel))
        fuel[2]["klasse_hybride_elektrisch_voertuig"] = "OVC-HEV"
        fuel.append(dict(fuel[2], brandstof_volgnummer="2", brandstof_omschrijving="Elektriciteit"))
        report = self._run(fuel=fuel)
        self.assertIn("phev", {r["identity"]["powertrain"] for r in report["records"]})

    def test_no_plate_or_vin_leaks_through_values(self) -> None:
        plate = self.core[2]["kenteken"]
        leaks = [
            self._core_with(2, handelsbenaming=f"TIGUAN {plate}"),
            self._core_with(2, merk=plate.lower()),
            self._core_with(2, uitvoering=self.core[2]["uitvoering"] + plate),
            self._core_with(2, handelsbenaming="WVWZZZ1KZAW000001"),
            self._core_with(2, type="wvwzzz1kzaw000001"),
        ]
        for core in leaks:
            with self.subTest(core=core[2]):
                with self.assertRaisesRegex(RdwAdapterError, "leaked"):
                    self._run(core=core)
        plain = self._run()
        self.assertNotIn(plate, json.dumps(plain))

    def test_error_messages_never_echo_plates_or_values(self) -> None:
        plate = self.core[0]["kenteken"]
        self._assert_fails_without_echo(plate, core=self._core_with(0, massa_rijklaar=plate))
        plate2 = self.core[2]["kenteken"]
        self._assert_fails_without_echo(plate2, core=self._core_with(2, handelsbenaming=f"X {plate2}"))
        self._assert_fails_without_echo(plate, core=self.core + [dict(self.core[0])])
        self._assert_fails_without_echo("9999", core=self._core_with(0, massa_rijklaar="9999"))

    def test_mass_and_power_units_validated(self) -> None:
        for field, value in (
            ("massa_rijklaar", "1.650"),
            ("massa_rijklaar", "1_650"),
            ("massa_rijklaar", "1,650.0"),
            ("massa_rijklaar", "9999"),
            ("massa_ledig_voertuig", "17"),
            ("toegestane_maximum_massa_voertuig", "2e3"),
        ):
            with self.subTest(field=field, value=value):
                with self.assertRaises(RdwAdapterError):
                    self._run(core=self._core_with(2, **{field: value}))
        fuel = json.loads(json.dumps(self.fuel))
        fuel[0]["nominaal_continu_maximumvermogen"] = "50000"
        with self.assertRaisesRegex(RdwAdapterError, "kW"):
            self._run(fuel=fuel)
        report = self._run()
        kia = next(r for r in report["records"] if r["identity"]["make"] == "KIA")
        self.assertEqual(kia["powertrain_specs"]["continuous_power_30min_kw"], 50.0)
        self.assertEqual(kia["powertrain_specs"]["continuous_power_30min_w"], 50000)
        self.assertEqual(kia["dimensions"]["mass_in_running_order_kg"], 1885.0)
        self.assertIsNone(kia["dimensions"]["own_weight_kg"])

    def test_unladen_mass_and_displacement_conflicts_reported(self) -> None:
        core = self._core_with(1, massa_ledig_voertuig="1800")
        report = self._run(core=core)
        kia = next(r for r in report["records"] if r["identity"]["make"] == "KIA")
        self.assertIn("nl_unladen_mass_kg", kia["intra_tvv_conflicts"])


if __name__ == "__main__":
    unittest.main()
