"""EEA engine capacity, ignition type and hybrid fuel codes (issue #226, G7).

The EEA CO2 microdata carry ``ec (cm3)`` (engine capacity), ``Ft`` (fuel type)
and ``Fm`` (fuel mode). German vehicle tax needs displacement and ignition
type; both mappers must record them as stated and never guess a powertrain.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from validate_bulk_source import engine_extensions, map_powertrain, map_record  # noqa: E402
from validate_eea_with_adapters import map_row, read_rows  # noqa: E402

ROW = {
    "ID": "2680770", "MS": "AT", "Mh": "SKODA", "Mk": "SUPERB",
    "Ve": "NFD7FD7CW0027CPSTN1C7B", "Ct": "M1", "m (kg)": "1489", "Mt": "1616",
    "Enedc (g/km)": "", "Ewltp (g/km)": "160", "Ft": "PETROL", "Fm": "M",
    "ec (cm3)": "1984", "ep (KW)": "110", "TAN": "E1*2007/46*0220*46", "z (Wh/km)": "",
}


def row(**changes):
    return dict(ROW, **changes)


class PowertrainTests(unittest.TestCase):
    def test_single_fuels_map_case_insensitively(self):
        self.assertEqual(map_powertrain("Petrol", "M"), "ice_petrol")
        self.assertEqual(map_powertrain("diesel", "M"), "ice_diesel")
        self.assertEqual(map_powertrain("Electric", "E"), "bev")

    def test_wltp_hybrid_codes_need_the_fuel_mode(self):
        self.assertEqual(map_powertrain("PETROL/ELECTRIC", "P"), "phev")
        self.assertEqual(map_powertrain("petrol/electric", "h"), "hev")
        self.assertEqual(map_powertrain("DIESEL/ELECTRIC", "P"), "phev")
        self.assertEqual(map_powertrain("DIESEL/ELECTRIC", "H"), "hev")

    def test_hybrid_without_known_mode_is_not_guessed(self):
        for mode in ("", None, "M", "B", "X"):
            self.assertIsNone(map_powertrain("PETROL/ELECTRIC", mode), mode)

    def test_gas_and_ethanol_fuels_are_not_relabelled_petrol(self):
        for fuel in ("NG-BIOMETHANE", "NG", "LPG", "E85", "HYDROGEN", ""):
            self.assertIsNone(map_powertrain(fuel, "B"), fuel)


class EngineExtensionTests(unittest.TestCase):
    def test_displacement_and_ignition_for_petrol(self):
        ext = engine_extensions(row())
        self.assertEqual(ext["engine_displacement_cm3"], 1984)
        self.assertIsInstance(ext["engine_displacement_cm3"], int)
        self.assertEqual(ext["ignition_type"], "spark")
        self.assertEqual((ext["eea_fuel_type"], ext["eea_fuel_mode"]), ("PETROL", "M"))

    def test_compression_ignition_for_diesel_and_diesel_hybrid(self):
        self.assertEqual(engine_extensions(row(Ft="Diesel"))["ignition_type"], "compression")
        ext = engine_extensions(row(Ft="DIESEL/ELECTRIC", Fm="P"))
        self.assertEqual((ext["ignition_type"], ext["engine_displacement_cm3"]), ("compression", 1984))

    def test_gas_fuel_keeps_spark_ignition_and_displacement(self):
        ext = engine_extensions(row(Ft="NG-BIOMETHANE", Fm="B"))
        self.assertEqual((ext["ignition_type"], ext["engine_displacement_cm3"]), ("spark", 1984))

    def test_bev_has_no_engine_facts(self):
        ext = engine_extensions(row(Ft="ELECTRIC", Fm="E", **{"ec (cm3)": ""}))
        self.assertNotIn("engine_displacement_cm3", ext)
        self.assertNotIn("ignition_type", ext)
        self.assertEqual(ext["eea_fuel_type"], "ELECTRIC")

    def test_missing_zero_or_invalid_capacity_is_omitted(self):
        for value in ("", "0", "-5", "n/a"):
            self.assertNotIn("engine_displacement_cm3", engine_extensions(row(**{"ec (cm3)": value})), value)

    def test_unknown_fuel_records_no_ignition(self):
        ext = engine_extensions(row(Ft="HYDROGEN", Fm="M"))
        self.assertNotIn("ignition_type", ext)
        self.assertNotIn("engine_displacement_cm3", ext)


class MapperIntegrationTests(unittest.TestCase):
    def test_bulk_mapper_carries_engine_facts(self):
        record = map_record(row(Ft="PETROL/ELECTRIC", Fm="P"))
        self.assertEqual(record["identity"]["powertrain"], "phev")
        self.assertEqual(record["extensions"]["engine_displacement_cm3"], 1984)
        self.assertEqual(record["extensions"]["ignition_type"], "spark")

    def test_adapter_mapper_carries_engine_facts_and_raw_codes(self):
        record = map_row(row(Ft="DIESEL", **{"Ewltp (g/km)": "130"}), 2021, None)
        self.assertEqual(record["identity"]["powertrain"], "ice_diesel")
        self.assertEqual(record["extensions"]["engine_displacement_cm3"], 1984)
        self.assertEqual(record["extensions"]["ignition_type"], "compression")
        self.assertIn("fuel_consumption_l_100km", record["extensions"])
        self.assertEqual(record["source_fields"]["fuel_mode"], "M")
        self.assertEqual(record["source_fields"]["engine_capacity_cm3"], 1984)

    def test_adapter_mapper_does_not_derive_petrol_litres_for_gas(self):
        record = map_row(row(Ft="NG-BIOMETHANE", Fm="B"), 2021, None)
        self.assertNotIn("powertrain", record["identity"])
        self.assertNotIn("fuel_consumption_l_100km", record.get("extensions", {}))
        self.assertEqual(record["extensions"]["ignition_type"], "spark")

    def test_committed_samples_give_displacement_to_every_combustion_row(self):
        for name in ("eea_at_120.tsv", "eea_at_2018_wltp_sample.tsv"):
            for source in read_rows(ROOT / "docs" / "data-sources" / "sample" / name):
                record = map_row(source, 2021, None)
                if record["identity"].get("powertrain") in {"ice_petrol", "ice_diesel"}:
                    self.assertGreater(record["extensions"]["engine_displacement_cm3"], 0, source["ID"])
                if record["identity"].get("powertrain") == "bev":
                    self.assertNotIn("engine_displacement_cm3", record.get("extensions", {}), source["ID"])


if __name__ == "__main__":
    unittest.main()
