"""One car, one ID merge (scripts/merge_model_identity.py) against the real ledger at the PR base."""
import shutil, sqlite3, subprocess, sys, tempfile, unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
import merge_model_identity as m  # noqa: E402

BASE = "7ea31ae"  # ledger before the merge


ADDED = {"model_year_from", "model_year_to", "merged_from_json"}


def dump(db, where="1=1"):
    """Every table's rows; the columns the merge adds are left out so base and merged ledgers compare."""
    c = sqlite3.connect(db)
    try:
        out = {}
        for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name <> 'conflicts'"):
            cols = [r[1] for r in c.execute(f"PRAGMA table_info({t})")]
            sel = ", ".join(x for x in cols if x not in ADDED)
            q = f"SELECT {sel} FROM {t}" + (f" WHERE config_id IN (SELECT config_id FROM configurations WHERE {where})" if "config_id" in cols and t != "configurations" else f" WHERE {where}" if t == "configurations" else "")
            out[t] = sorted(map(repr, c.execute(q)))
        return out
    finally:
        c.close()


class MergeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.base = cls.tmp / "base.db"
        cls.base.write_bytes(subprocess.run(["git", "show", f"{BASE}:data/inventory/carautopsy.db"], cwd=REPO, capture_output=True, check=True).stdout)
        cls.db = cls.tmp / "merged.db"
        shutil.copy(cls.base, cls.db)
        for model in ("Model 3", "Model S", "Model X", "Model Y"):
            m.merge(cls.db, "Tesla", model)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def q(self, db, sql, *a):
        c = sqlite3.connect(db)
        try:
            return c.execute(sql, a).fetchall()
        finally:
            c.close()

    def test_no_child_row_lost_or_duplicated(self):
        for t in ("market_observations", "spec_assertions", "quarantine_notices"):
            sql = f"SELECT count(*) FROM {t} WHERE config_id LIKE 'tesla.%'"
            self.assertEqual(self.q(self.base, sql), self.q(self.db, sql), t)
            ids = f"SELECT id FROM {t} WHERE config_id LIKE 'tesla.%' ORDER BY id"
            self.assertEqual(self.q(self.base, ids), self.q(self.db, ids), t)

    def test_other_makes_untouched(self):
        self.assertEqual(dump(self.base, "lower(make) <> 'tesla'"), dump(self.db, "lower(make) <> 'tesla'"))

    def test_second_run_changes_nothing(self):
        full = lambda: {t: sorted(map(repr, rows)) for t, rows in ((t, self.q(self.db, f"SELECT * FROM {t}")) for t in ("configurations", "conflicts", "market_observations", "spec_assertions"))}
        before = full()
        for model in ("Model 3", "Model S", "Model X", "Model Y"):
            m.merge(self.db, "Tesla", model)
        self.assertEqual(before, full())

    def test_model3_spans_cover_2025_and_full_2026_lineup(self):
        rows = self.q(self.db, "SELECT config_id, model_year_from, model_year_to FROM configurations WHERE model='Model 3'")
        def offered(y):
            return sorted(c for c, f, t in rows if f <= y <= (t or 2026))
        self.assertEqual(len(rows), 7)
        self.assertEqual(offered(2025), sorted(c for c, f, t in rows if ".highland." in c))
        self.assertEqual(len(offered(2026)), 4)

    def test_generationless_row_joins_only_when_it_agrees(self):
        merged = self.q(self.db, "SELECT merged_from_json FROM configurations WHERE config_id='tesla.model-3.highland.standard-rwd.bev'")[0][0]
        self.assertIn("tesla.model-3.standard-rwd.bev", merged)  # same peak power, WLTP and curb weight as Highland MY2023
        a = {"battery_gross_kwh": 64.5, "battery_usable_kwh": None, "electric_peak_power_kw": 208.0, "wltp_consumption_kwh_100km": 14.5, "curb_weight_kg": 1761.0}
        b = {"battery_gross_kwh": 64.5, "battery_usable_kwh": 60.0, "electric_peak_power_kw": 208.0, "wltp_consumption_kwh_100km": 12.2, "curb_weight_kg": 1847.0}
        self.assertTrue(m.differs(a, b, m.IDENTITY_CHECK_COLS))

    def test_hardware_revision_stays_a_separate_car(self):
        rows = dict((c, (f, t)) for c, f, t in self.q(self.db, "SELECT config_id, model_year_from, model_year_to FROM configurations WHERE config_id LIKE 'tesla.model-y.pre-juniper.long-range-awd%'"))
        self.assertEqual(rows, {"tesla.model-y.pre-juniper.long-range-awd.2021-2023.bev": (2021, 2023),
                                "tesla.model-y.pre-juniper.long-range-awd.bev": (2024, 2025)})
        hw = self.q(self.db, "SELECT count(*) FROM conflicts WHERE config_id LIKE 'tesla.model-y.pre-juniper.%' AND field_name IN ('battery_gross_kwh','battery_usable_kwh','electric_peak_power_kw')")
        self.assertEqual(hw, [(0,)])


if __name__ == "__main__":
    unittest.main()
