"""EEA fuel type/mode contract, engine capacity and plug-in hybrid CO2 (issue #226, G7).

Authority: European Commission, "Guidelines on monitoring and reporting CO2
emissions from light-duty vehicles", Version 11 (December 2019):
section 3.2.19 (fuel type and fuel mode table, pages 16-18), sections 3.2.16
and 3.2.17 (weighted combined CO2 for OVC hybrids) and 3.2.20 plus the field
table (engine capacity: integer, at most 4 digits).

Every combination the mapper cannot place with certainty must stay
unclassified; nothing is guessed.
"""
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from validate_bulk_source import (  # noqa: E402
    PERMITTED_FUEL_MODES,
    SUPPORTED_POWERTRAINS,
    classify_fuel,
    engine_capacity_cm3,
    engine_extensions,
    map_powertrain,
    map_record,
)
from validate_eea_with_adapters import map_row, read_rows  # noqa: E402

SAMPLES = ROOT / "docs" / "data-sources" / "sample"
ROW = {
    "ID": "2680770", "MS": "AT", "Mh": "SKODA", "Mk": "SUPERB",
    "Ve": "NFD7FD7CW0027CPSTN1C7B", "Ct": "M1", "m (kg)": "1489", "Mt": "1616",
    "Enedc (g/km)": "", "Ewltp (g/km)": "160", "Ft": "PETROL", "Fm": "M",
    "ec (cm3)": "1984", "ep (KW)": "110", "TAN": "E1*2007/46*0220*46", "z (Wh/km)": "",
}


def row(**changes):
    return dict(ROW, **changes)


class FuelContractTests(unittest.TestCase):
    """Guideline 3.2.19: the required mappings and nothing more."""

    def test_required_mappings(self):
        cases = {
            ("PETROL", "M"): "ice_petrol",
            ("DIESEL", "M"): "ice_diesel",
            ("PETROL", "H"): "hev",
            ("DIESEL", "H"): "hev",
            ("PETROL/ELECTRIC", "P"): "phev",
            ("DIESEL/ELECTRIC", "P"): "phev",
            ("ELECTRIC", "E"): "bev",
        }
        for (fuel, mode), expected in cases.items():
            self.assertEqual(classify_fuel(fuel, mode), (expected, "supported"), (fuel, mode))

    def test_codes_are_case_and_whitespace_insensitive(self):
        self.assertEqual(map_powertrain(" Petrol ", "h"), "hev")
        self.assertEqual(map_powertrain("diesel/electric", " p"), "phev")
        self.assertEqual(map_powertrain("Electric", "e"), "bev")

    def test_inconsistent_pairs_are_rejected(self):
        for fuel, mode in (
            ("PETROL/ELECTRIC", "H"), ("DIESEL/ELECTRIC", "H"), ("PETROL/ELECTRIC", "M"),
            ("PETROL", "P"), ("DIESEL", "P"), ("PETROL", "E"), ("DIESEL", "B"),
            ("ELECTRIC", "M"), ("ELECTRIC", "P"), ("NG-BIOMETHANE", "M"), ("PETROL", "X"),
        ):
            self.assertEqual(classify_fuel(fuel, mode), (None, "inconsistent"), (fuel, mode))

    def test_permitted_gas_ethanol_hydrogen_stay_unclassified(self):
        for fuel, mode in (
            ("LPG", "M"), ("LPG", "B"), ("NG", "M"), ("NG-BIOMETHANE", "B"),
            ("HYDROGEN", "M"), ("HYDROGEN", "B"), ("E85", "F"), ("E85", "H"),
            ("E85/ELECTRIC", "P"), ("HYDROGEN/ELECTRIC", "P"),
        ):
            self.assertEqual(classify_fuel(fuel, mode), (None, "unsupported"), (fuel, mode))

    def test_unknown_and_legacy_strings_are_not_guessed(self):
        for fuel in ("HYBRID", "HYBRID ELECTRIC", "PLUG-IN HYBRID", "PETROL-ELECTRIC", "GASOLINE", "?"):
            self.assertEqual(classify_fuel(fuel, "M"), (None, "unknown"), fuel)

    def test_missing_type_or_mode_is_not_guessed(self):
        for fuel, mode in (("PETROL", ""), ("PETROL", None), ("", "M"), (None, None), ("  ", " ")):
            self.assertEqual(classify_fuel(fuel, mode), (None, "missing"), (fuel, mode))

    def test_supported_pairs_are_a_subset_of_permitted_pairs(self):
        for fuel, mode in SUPPORTED_POWERTRAINS:
            self.assertIn(mode, PERMITTED_FUEL_MODES[fuel], (fuel, mode))


class EngineCapacityTests(unittest.TestCase):
    """Guideline field table: "Ec" is an integer of at most 4 digits."""

    def test_valid_integers(self):
        for raw, expected in (("1984", 1984), (" 999 ", 999), ("1598.0", 1598), ("1", 1), ("9999", 9999)):
            self.assertEqual(engine_capacity_cm3(raw), expected, raw)
            self.assertIsInstance(engine_capacity_cm3(raw), int)

    def test_invalid_values_are_rejected(self):
        for raw in ("", None, "0", "-1984", "1984.5", "0.4", "nan", "NaN", "inf", "-inf",
                    "1e309", "10000", "1,984", "1 984", "abc", "True"):
            self.assertIsNone(engine_capacity_cm3(raw), raw)

    def test_rejected_capacity_keeps_raw_cell_but_no_displacement(self):
        ext = engine_extensions(row(**{"ec (cm3)": "1984.5"}))
        self.assertEqual(ext["eea_engine_capacity_raw"], "1984.5")
        self.assertNotIn("engine_displacement_cm3", ext)
        self.assertEqual(ext["ignition_type"], "spark")


class EngineExtensionTests(unittest.TestCase):
    def test_source_codes_are_preserved_and_ignition_derivation_labelled(self):
        ext = engine_extensions(row())
        self.assertEqual((ext["eea_fuel_type"], ext["eea_fuel_mode"]), ("PETROL", "M"))
        self.assertEqual(ext["eea_engine_capacity_raw"], "1984")
        self.assertEqual(ext["eea_fuel_classification"], "supported")
        self.assertEqual(ext["engine_displacement_cm3"], 1984)
        self.assertEqual(ext["ignition_type"], "spark")
        derivation = ext["ignition_type_derivation"]
        self.assertIs(derivation["derived"], True)
        self.assertIs(derivation["measured"], False)
        self.assertEqual(derivation["derived_from"], "Ft")

    def test_ignition_per_supported_combustion_pair(self):
        for fuel, mode, ignition in (
            ("PETROL", "M", "spark"), ("PETROL", "H", "spark"), ("PETROL/ELECTRIC", "P", "spark"),
            ("DIESEL", "M", "compression"), ("DIESEL", "H", "compression"),
            ("DIESEL/ELECTRIC", "P", "compression"),
        ):
            ext = engine_extensions(row(Ft=fuel, Fm=mode))
            self.assertEqual(ext["ignition_type"], ignition, (fuel, mode))
            self.assertEqual(ext["engine_displacement_cm3"], 1984, (fuel, mode))

    def test_no_engine_facts_for_bev_unsupported_inconsistent_or_unknown(self):
        for fuel, mode in (("ELECTRIC", "E"), ("NG-BIOMETHANE", "B"), ("LPG", "B"),
                           ("PETROL/ELECTRIC", "H"), ("HYBRID", "M"), ("PETROL", "")):
            ext = engine_extensions(row(Ft=fuel, Fm=mode))
            self.assertNotIn("ignition_type", ext, (fuel, mode))
            self.assertNotIn("ignition_type_derivation", ext, (fuel, mode))
            self.assertNotIn("engine_displacement_cm3", ext, (fuel, mode))
            self.assertEqual(ext["eea_engine_capacity_raw"], "1984", (fuel, mode))


class PluginHybridCo2Tests(unittest.TestCase):
    """Guideline 3.2.16/3.2.17/3.2.19: mode P reports the weighted combined value."""

    def test_phev_wltp_goes_to_weighted_field_only(self):
        for mapped in (map_record(row(Ft="PETROL/ELECTRIC", Fm="P", **{"Ewltp (g/km)": "32"})),
                       map_row(row(Ft="PETROL/ELECTRIC", Fm="P", **{"Ewltp (g/km)": "32"}), 2021, None)):
            self.assertEqual(mapped["identity"]["powertrain"], "phev")
            self.assertEqual(mapped["emissions"], {"co2_wltp_weighted_combined_gpkm": 32.0})

    def test_phev_nedc_is_neither_wltp_nor_plain_combined(self):
        record = map_record(row(Ft="DIESEL/ELECTRIC", Fm="P", **{"Ewltp (g/km)": "", "Enedc (g/km)": "45"}))
        self.assertEqual(record["emissions"], {"co2_nedc_weighted_combined_gpkm": 45.0})

    def test_hev_and_ice_keep_plain_combined(self):
        for fuel, mode in (("PETROL", "H"), ("DIESEL", "M")):
            self.assertEqual(map_record(row(Ft=fuel, Fm=mode))["emissions"], {"co2_wltp_gpkm": 160.0})

    def test_adapter_labels_phev_co2_basis_and_derives_no_litres(self):
        record = map_row(row(Ft="PETROL/ELECTRIC", Fm="P", **{"Ewltp (g/km)": "32"}), 2021, None)
        self.assertEqual(record["source_fields"]["co2_basis"], "wltp")
        self.assertIs(record["source_fields"]["co2_weighted_combined"], True)
        diesel = map_row(row(Ft="DIESEL"), 2021, None)
        self.assertIs(diesel["source_fields"]["co2_weighted_combined"], False)
        self.assertNotIn("fuel_consumption_l_100km", record.get("extensions", {}))

    def test_engine_reads_the_field_the_mapper_writes(self):
        source = (ROOT / "engine" / "countries" / "at.py").read_text(encoding="utf-8")
        self.assertIn('"emissions.co2_wltp_weighted_combined_gpkm" if pt == "phev"', source)


class MapperIntegrationTests(unittest.TestCase):
    def test_adapter_mapper_carries_contract_fields(self):
        record = map_row(row(Ft="DIESEL", **{"Ewltp (g/km)": "130"}), 2021, None)
        self.assertEqual(record["identity"]["powertrain"], "ice_diesel")
        ext = record["extensions"]
        self.assertEqual((ext["engine_displacement_cm3"], ext["ignition_type"]), (1984, "compression"))
        self.assertEqual(ext["eea_fuel_classification"], "supported")
        self.assertIn("fuel_consumption_l_100km", ext)
        fields = record["source_fields"]
        self.assertEqual((fields["fuel_code"], fields["fuel_mode"], fields["engine_capacity_raw"]),
                         ("DIESEL", "M", "1984"))

    def test_gas_car_gets_no_powertrain_and_no_petrol_litres(self):
        record = map_row(row(Ft="NG-BIOMETHANE", Fm="B"), 2021, None)
        self.assertNotIn("powertrain", record["identity"])
        self.assertNotIn("fuel_consumption_l_100km", record.get("extensions", {}))
        self.assertEqual(record["extensions"]["eea_fuel_classification"], "unsupported")

    def test_both_mappers_agree_on_powertrain(self):
        for fuel, mode in list(SUPPORTED_POWERTRAINS) + [("LPG", "B"), ("PETROL/ELECTRIC", "H"), ("X", "M")]:
            r = row(Ft=fuel, Fm=mode)
            self.assertEqual(map_record(r)["identity"].get("powertrain"),
                             map_row(r, 2021, None)["identity"].get("powertrain"), (fuel, mode))


class DatasetYearConventionTests(unittest.TestCase):
    """The committed samples (2017 NEDC, 2018 WLTP, 120-row AT extract) follow the table."""

    EXPECTED = {
        "eea_at_2017_sample.tsv": {("PETROL", "M"): 7, ("DIESEL", "M"): 13},
        "eea_at_2018_wltp_sample.tsv": {("PETROL", "M"): 60, ("DIESEL", "M"): 85, ("ELECTRIC", "E"): 9},
        "eea_at_120.tsv": {("PETROL", "M"): 62, ("DIESEL", "M"): 57, ("NG-BIOMETHANE", "B"): 1},
    }

    def test_every_sample_row_is_a_permitted_pair_with_expected_counts(self):
        for name, expected in self.EXPECTED.items():
            counts = {}
            for source in read_rows(SAMPLES / name):
                key = (source["Ft"].strip().upper(), source["Fm"].strip().upper())
                counts[key] = counts.get(key, 0) + 1
                self.assertNotIn(classify_fuel(*key)[1], {"inconsistent", "unknown", "missing"}, (name, key))
            self.assertEqual(counts, expected, name)

    def test_every_sample_combustion_row_gets_a_valid_displacement(self):
        for name in self.EXPECTED:
            for source in read_rows(SAMPLES / name):
                ext = map_row(source, 2021, None).get("extensions", {})
                if ext.get("ignition_type"):
                    value = ext["engine_displacement_cm3"]
                    self.assertTrue(isinstance(value, int) and 0 < value <= 9999 and math.isfinite(value),
                                    (name, source["ID"]))


if __name__ == "__main__":
    unittest.main()
