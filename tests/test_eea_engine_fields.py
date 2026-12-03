"""EEA fuel type/mode contract, engine capacity and plug-in hybrid CO2 (issue #226, G7).

Authority: European Commission, "Guidelines on monitoring and reporting CO2
emissions from light-duty vehicles", Version 11 (December 2019, reporting year
2019; reporting year 2020 uses Version 12, section 3.2.20, with the same table):
section 3.2.19 (fuel type and fuel mode table, pages 16-18), sections 3.2.16
and 3.2.17 (weighted combined CO2 for OVC hybrids) and 3.2.20 plus the field
table (engine capacity: integer, at most 4 digits).

Every combination the mapper cannot place with certainty, including any
reporting year outside the evidenced contract, must stay unclassified, keep its
raw source evidence and emit no CO2 under a basis it cannot vouch for.
"""
import math
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from validate_bulk_source import (  # noqa: E402
    FUEL_CONTRACT_EVIDENCE,
    FUEL_CONTRACT_PENDING,
    PERMITTED_FUEL_MODES,
    SUPPORTED_POWERTRAINS,
    classify_fuel,
    co2_fields,
    engine_capacity_cm3,
    engine_extensions,
    map_powertrain,
    map_record,
    statutory_reference_date,
)
from validate_eea_with_adapters import map_row, read_rows  # noqa: E402

SAMPLES = ROOT / "docs" / "data-sources" / "sample"
YEAR = 2020
ROW = {
    "ID": "2680770", "MS": "AT", "Mh": "SKODA", "Mk": "SUPERB",
    "Ve": "NFD7FD7CW0027CPSTN1C7B", "Ct": "M1", "m (kg)": "1489", "Mt": "1616",
    "Enedc (g/km)": "", "Ewltp (g/km)": "160", "Ft": "PETROL", "Fm": "M",
    "ec (cm3)": "1984", "ep (KW)": "110", "TAN": "E1*2007/46*0220*46", "z (Wh/km)": "",
}


def row(**changes):
    return dict(ROW, **changes)


def both(source, year=YEAR):
    """The bulk and the adapter mapper on the same row."""
    return map_record(source, year), map_row(source, year, None)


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
            self.assertEqual(classify_fuel(fuel, mode, YEAR), (expected, "supported"), (fuel, mode))

    def test_codes_are_case_and_whitespace_insensitive(self):
        self.assertEqual(map_powertrain(" Petrol ", "h", YEAR), "hev")
        self.assertEqual(map_powertrain("diesel/electric", " p", YEAR), "phev")
        self.assertEqual(map_powertrain("Electric", "e", YEAR), "bev")

    def test_inconsistent_pairs_are_rejected(self):
        for fuel, mode in (
            ("PETROL/ELECTRIC", "H"), ("DIESEL/ELECTRIC", "H"), ("PETROL/ELECTRIC", "M"),
            ("PETROL", "P"), ("DIESEL", "P"), ("PETROL", "E"), ("DIESEL", "B"),
            ("ELECTRIC", "M"), ("ELECTRIC", "P"), ("NG-BIOMETHANE", "M"), ("PETROL", "X"),
        ):
            self.assertEqual(classify_fuel(fuel, mode, YEAR), (None, "inconsistent"), (fuel, mode))

    def test_permitted_gas_ethanol_hydrogen_stay_unclassified(self):
        for fuel, mode in (
            ("LPG", "M"), ("LPG", "B"), ("NG", "M"), ("NG-BIOMETHANE", "B"),
            ("HYDROGEN", "M"), ("HYDROGEN", "B"), ("E85", "F"), ("E85", "H"),
            ("E85/ELECTRIC", "P"), ("HYDROGEN/ELECTRIC", "P"),
        ):
            self.assertEqual(classify_fuel(fuel, mode, YEAR), (None, "unsupported"), (fuel, mode))

    def test_unknown_and_legacy_strings_are_not_guessed(self):
        for fuel in ("HYBRID", "HYBRID ELECTRIC", "PLUG-IN HYBRID", "PETROL-ELECTRIC", "GASOLINE", "?"):
            self.assertEqual(classify_fuel(fuel, "M", YEAR), (None, "unknown"), fuel)

    def test_missing_type_or_mode_is_not_guessed(self):
        for fuel, mode in (("PETROL", ""), ("PETROL", None), ("", "M"), (None, None), ("  ", " ")):
            self.assertEqual(classify_fuel(fuel, mode, YEAR), (None, "missing"), (fuel, mode))

    def test_supported_pairs_are_a_subset_of_permitted_pairs(self):
        for fuel, mode in SUPPORTED_POWERTRAINS:
            self.assertIn(mode, PERMITTED_FUEL_MODES[fuel], (fuel, mode))


class DatasetYearBoundaryTests(unittest.TestCase):
    """The contract applies only to reporting years with evidence."""

    def test_evidenced_years(self):
        self.assertEqual(sorted(FUEL_CONTRACT_EVIDENCE), [2017, 2018, 2019, 2020])
        for year in FUEL_CONTRACT_EVIDENCE:
            self.assertEqual(classify_fuel("PETROL", "M", year), ("ice_petrol", "supported"), year)

    def test_2020_cites_its_own_guideline_version(self):
        self.assertIn("Version 12", FUEL_CONTRACT_EVIDENCE[2020])
        self.assertIn("3.2.20", FUEL_CONTRACT_EVIDENCE[2020])
        self.assertNotIn("Version 11", FUEL_CONTRACT_EVIDENCE[2020])

    def test_researched_post_2020_years_stay_locked(self):
        self.assertEqual(sorted(FUEL_CONTRACT_PENDING), [2021, 2022, 2023, 2024, 2025])
        self.assertFalse(set(FUEL_CONTRACT_PENDING) & set(FUEL_CONTRACT_EVIDENCE))
        for year in FUEL_CONTRACT_PENDING:
            for fuel, mode in (("PETROL", "M"), ("PETROL/ELECTRIC", "P"), ("ELECTRIC", "E"), ("NG", "B")):
                self.assertEqual(classify_fuel(fuel, mode, year), (None, "unverified_year"), (year, fuel, mode))

    def test_other_years_are_unverified_even_for_plain_codes(self):
        for year in (2010, 2016, 2021, 2023, 2026, None, "2020", 2020.0, True):
            self.assertEqual(classify_fuel("PETROL", "M", year), (None, "unverified_year"), year)

    def test_unverified_year_row_keeps_evidence_but_no_powertrain_co2_or_engine_facts(self):
        for mapped in both(row(Ft="PETROL/ELECTRIC", Fm="P", **{"Ewltp (g/km)": "32"}), 2021):
            self.assertNotIn("powertrain", mapped["identity"])
            self.assertNotIn("emissions", mapped)
            ext = mapped["extensions"]
            self.assertEqual(ext["eea_fuel_classification"], "unverified_year")
            self.assertEqual(ext["eea_dataset_year"], 2021)
            self.assertNotIn("engine_displacement_cm3", ext)
            self.assertNotIn("ignition_type", ext)
        bulk = map_record(row(Ft="PETROL/ELECTRIC", Fm="P", **{"Ewltp (g/km)": "32"}), 2021)
        self.assertEqual((bulk["extensions"]["eea_fuel_type"], bulk["extensions"]["eea_fuel_mode"],
                          bulk["extensions"]["eea_co2_wltp_raw"]), ("PETROL/ELECTRIC", "P", "32"))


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
        ext = engine_extensions(row(**{"ec (cm3)": "1984.5"}), YEAR)
        self.assertEqual(ext["eea_engine_capacity_raw"], "1984.5")
        self.assertNotIn("engine_displacement_cm3", ext)
        self.assertEqual(ext["ignition_type"], "spark")


class EvidenceTests(unittest.TestCase):
    def test_source_codes_are_preserved_and_ignition_derivation_labelled(self):
        ext = engine_extensions(row(), YEAR)
        self.assertEqual((ext["eea_fuel_type"], ext["eea_fuel_mode"]), ("PETROL", "M"))
        self.assertEqual((ext["eea_engine_capacity_raw"], ext["eea_co2_wltp_raw"]), ("1984", "160"))
        self.assertNotIn("eea_co2_nedc_raw", ext)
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
            ext = engine_extensions(row(Ft=fuel, Fm=mode), YEAR)
            self.assertEqual(ext["ignition_type"], ignition, (fuel, mode))
            self.assertEqual(ext["engine_displacement_cm3"], 1984, (fuel, mode))

    def test_unresolved_rows_keep_classification_and_raw_evidence_in_both_mappers(self):
        for fuel, mode, status in (("ELECTRIC", "E", "supported"), ("NG-BIOMETHANE", "B", "unsupported"),
                                   ("PETROL/ELECTRIC", "H", "inconsistent"), ("HYBRID", "M", "unknown"),
                                   ("PETROL", "", "missing")):
            source = row(Ft=fuel, Fm=mode)
            bulk, adapter = both(source)
            for mapped in (bulk, adapter):
                ext = mapped["extensions"]
                self.assertEqual(ext["eea_fuel_classification"], status, (fuel, mode))
                self.assertNotIn("ignition_type", ext, (fuel, mode))
                self.assertNotIn("ignition_type_derivation", ext, (fuel, mode))
                self.assertNotIn("engine_displacement_cm3", ext, (fuel, mode))
            self.assertEqual(bulk["extensions"]["eea_engine_capacity_raw"], "1984", (fuel, mode))
            fields = adapter["source_fields"]
            self.assertEqual((fields["fuel_code"], fields["fuel_classification"], fields["engine_capacity_raw"]),
                             (fuel.upper(), status, "1984"), (fuel, mode))


class PluginHybridCo2Tests(unittest.TestCase):
    """Guideline 3.2.16/3.2.17/3.2.19: mode P reports the weighted combined value."""

    def test_phev_wltp_goes_to_weighted_field_only(self):
        for mapped in both(row(Ft="PETROL/ELECTRIC", Fm="P", **{"Ewltp (g/km)": "32"})):
            self.assertEqual(mapped["identity"]["powertrain"], "phev")
            self.assertEqual(mapped["emissions"], {"co2_wltp_weighted_combined_gpkm": 32.0})

    def test_phev_nedc_is_neither_wltp_nor_plain_combined(self):
        record = map_record(row(Ft="DIESEL/ELECTRIC", Fm="P", **{"Ewltp (g/km)": "", "Enedc (g/km)": "45"}), YEAR)
        self.assertEqual(record["emissions"], {"co2_nedc_weighted_combined_gpkm": 45.0})

    def test_unsupported_plugin_combinations_never_use_ordinary_combined(self):
        for fuel in ("E85/ELECTRIC", "HYDROGEN/ELECTRIC"):
            for mapped in both(row(Ft=fuel, Fm="P", **{"Ewltp (g/km)": "40"})):
                self.assertNotIn("powertrain", mapped["identity"], fuel)
                self.assertEqual(mapped["emissions"], {"co2_wltp_weighted_combined_gpkm": 40.0}, fuel)
            nedc = map_record(row(Ft=fuel, Fm="P", **{"Ewltp (g/km)": "", "Enedc (g/km)": "50"}), YEAR)
            self.assertEqual(nedc["emissions"], {"co2_nedc_weighted_combined_gpkm": 50.0}, fuel)

    def test_unresolved_classifications_emit_no_co2_field(self):
        for fuel, mode, year in (("PETROL/ELECTRIC", "H", YEAR), ("PETROL", "P", YEAR), ("ELECTRIC", "P", YEAR),
                                 ("HYBRID", "P", YEAR), ("PETROL/ELECTRIC", "", YEAR),
                                 ("PETROL/ELECTRIC", "P", 2022)):
            source = row(Ft=fuel, Fm=mode, **{"Ewltp (g/km)": "32", "Enedc (g/km)": "40"})
            self.assertEqual(co2_fields(source, year), {}, (fuel, mode, year))
            for mapped in both(source, year):
                self.assertNotIn("emissions", mapped, (fuel, mode, year))

    def test_hev_ice_and_gas_keep_plain_combined(self):
        for fuel, mode in (("PETROL", "H"), ("DIESEL", "M"), ("LPG", "B")):
            self.assertEqual(map_record(row(Ft=fuel, Fm=mode), YEAR)["emissions"], {"co2_wltp_gpkm": 160.0})

    def test_adapter_flags_weighted_co2_and_derives_no_litres(self):
        record = map_row(row(Ft="PETROL/ELECTRIC", Fm="P", **{"Ewltp (g/km)": "32"}), YEAR, None)
        self.assertEqual(record["source_fields"]["co2_basis"], "wltp")
        self.assertIs(record["source_fields"]["co2_weighted_combined"], True)
        self.assertNotIn("fuel_consumption_l_100km", record.get("extensions", {}))
        unsupported = map_row(row(Ft="E85/ELECTRIC", Fm="P"), YEAR, None)
        self.assertIs(unsupported["source_fields"]["co2_weighted_combined"], True)
        diesel = map_row(row(Ft="DIESEL"), YEAR, None)
        self.assertIs(diesel["source_fields"]["co2_weighted_combined"], False)

    def test_engine_reads_the_field_the_mapper_writes(self):
        source = (ROOT / "engine" / "countries" / "at.py").read_text(encoding="utf-8")
        self.assertIn('"emissions.co2_wltp_weighted_combined_gpkm" if pt == "phev"', source)


class RegistrationProxyTests(unittest.TestCase):
    """The reporting year is a labelled proxy, never a first-registration date (#228)."""

    def test_mappers_never_write_first_registration_date(self):
        for mapped in both(row()):
            registration = mapped["registration"]
            self.assertNotIn("first_registration_date", registration)
            self.assertEqual(registration["dataset_year_proxy"], {
                "dataset_year": YEAR, "basis": "EEA reporting (dataset) year",
                "is_first_registration_date": False,
            })

    def test_reference_date_reports_its_basis(self):
        mapped = map_row(row(), 2018, None)
        self.assertEqual(statutory_reference_date(mapped), (date(2018, 1, 1), "dataset_year_proxy"))
        evidenced = dict(mapped, registration={"first_registration_date": "2019-06-14",
                                               "dataset_year_proxy": {"dataset_year": 2018}})
        self.assertEqual(statutory_reference_date(evidenced), (date(2019, 6, 14), "first_registration_date"))

    def test_reference_date_refuses_without_either(self):
        for registration in ({}, {"dataset_year_proxy": {"dataset_year": "2018"}},
                             {"dataset_year_proxy": {"dataset_year": True}}):
            with self.assertRaises(ValueError):
                statutory_reference_date({"registration": registration})


class MapperIntegrationTests(unittest.TestCase):
    def test_adapter_mapper_carries_contract_fields(self):
        record = map_row(row(Ft="DIESEL", **{"Ewltp (g/km)": "130"}), YEAR, None)
        self.assertEqual(record["identity"]["powertrain"], "ice_diesel")
        ext = record["extensions"]
        self.assertEqual((ext["engine_displacement_cm3"], ext["ignition_type"]), (1984, "compression"))
        self.assertEqual(ext["eea_fuel_classification"], "supported")
        self.assertIn("fuel_consumption_l_100km", ext)
        fields = record["source_fields"]
        self.assertEqual((fields["fuel_code"], fields["fuel_mode"], fields["engine_capacity_raw"]),
                         ("DIESEL", "M", "1984"))

    def test_gas_car_gets_no_powertrain_and_no_petrol_litres(self):
        record = map_row(row(Ft="NG-BIOMETHANE", Fm="B"), YEAR, None)
        self.assertNotIn("powertrain", record["identity"])
        self.assertNotIn("fuel_consumption_l_100km", record.get("extensions", {}))
        self.assertEqual(record["extensions"]["eea_fuel_classification"], "unsupported")

    def test_both_mappers_agree(self):
        pairs = list(SUPPORTED_POWERTRAINS) + [("LPG", "B"), ("E85/ELECTRIC", "P"), ("PETROL/ELECTRIC", "H"),
                                               ("X", "M"), ("PETROL", "")]
        for year in (2017, 2020, 2021):
            for fuel, mode in pairs:
                bulk, adapter = both(row(Ft=fuel, Fm=mode), year)
                key = (fuel, mode, year)
                self.assertEqual(bulk["identity"].get("powertrain"), adapter["identity"].get("powertrain"), key)
                self.assertEqual(bulk.get("emissions"), adapter.get("emissions"), key)
                self.assertEqual(bulk["extensions"]["eea_fuel_classification"],
                                 adapter["extensions"]["eea_fuel_classification"], key)


class DatasetYearConventionTests(unittest.TestCase):
    """The committed samples (2017 NEDC, 2018 WLTP, 2017 AT-120 extract) follow the table."""

    EXPECTED = {
        ("eea_at_2017_sample.tsv", 2017): {("PETROL", "M"): 7, ("DIESEL", "M"): 13},
        ("eea_at_2018_wltp_sample.tsv", 2018): {("PETROL", "M"): 60, ("DIESEL", "M"): 85, ("ELECTRIC", "E"): 9},
        ("eea_at_120.tsv", 2017): {("PETROL", "M"): 62, ("DIESEL", "M"): 57, ("NG-BIOMETHANE", "B"): 1},
    }

    def test_every_sample_row_is_a_permitted_pair_with_expected_counts(self):
        for (name, year), expected in self.EXPECTED.items():
            counts = {}
            for source in read_rows(SAMPLES / name):
                key = (source["Ft"].strip().upper(), source["Fm"].strip().upper())
                counts[key] = counts.get(key, 0) + 1
                self.assertIn(classify_fuel(*key, year)[1], {"supported", "unsupported"}, (name, key))
            self.assertEqual(counts, expected, name)

    def test_every_sample_combustion_row_gets_a_valid_displacement(self):
        for name, year in self.EXPECTED:
            for source in read_rows(SAMPLES / name):
                ext = map_row(source, year, None).get("extensions", {})
                if ext.get("ignition_type"):
                    value = ext["engine_displacement_cm3"]
                    self.assertTrue(isinstance(value, int) and 0 < value <= 9999 and math.isfinite(value),
                                    (name, source["ID"]))


if __name__ == "__main__":
    unittest.main()
