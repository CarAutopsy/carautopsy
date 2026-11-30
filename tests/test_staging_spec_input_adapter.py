import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts import staging_spec_input_adapter as adapter  # noqa: E402
from scripts.staging_spec_input_adapter import AdapterError, adapt_record, generate  # noqa: E402


def _record(index: int, **overrides) -> dict:
    record = {
        "brand": "Test",
        "model": f"Model {index}",
        "variant": None,
        "model_year": None,
        "source_id": "none",
        "source_url": None,
        "source_date": None,
        "confidence": None,
    }
    record.update(overrides)
    return record


def _write_records(input_dir: Path, count: int) -> None:
    input_dir.mkdir()
    for index in range(count):
        path = input_dir / f"{index:03d}-test.json"
        path.write_text(json.dumps(_record(index)), encoding="utf-8")


class StagingSpecInputAdapterTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_skips_aggregate_snapshot_and_emits_candidates(self) -> None:
        input_dir = self.tmp_path / "staging"
        _write_records(input_dir, 48)
        aggregate = input_dir / "staging-candidates-snapshot.json"
        aggregate.write_text(json.dumps([_record(0)]), encoding="utf-8")

        result = generate(input_dir)

        self.assertEqual(result["observation_count"], 48)
        self.assertEqual(len(result["observations"]), 48)
        self.assertEqual(
            result["skipped_files"],
            [
                {
                    "path": str(aggregate),
                    "reason": "aggregate_snapshot_not_individual_record",
                    "read_only": True,
                }
            ],
        )

    def test_rejects_when_individual_record_count_is_wrong(self) -> None:
        input_dir = self.tmp_path / "staging"
        _write_records(input_dir, 47)

        with self.assertRaisesRegex(AdapterError, "COUNT_MISMATCH"):
            generate(input_dir)

    def test_powertrain_is_normalized_and_ambiguous_values_stay_null(self) -> None:
        padded = adapt_record(_record(1, powertrain=" petrol "), "001-test.json")
        self.assertEqual(padded["identity"]["powertrain"], "petrol")
        self.assertEqual(padded["raw"]["powertrain"], " petrol ")

        ambiguous = adapt_record(_record(2, powertrain="petrol|diesel"), "002-test.json")
        self.assertIsNone(ambiguous["identity"]["powertrain"])
        self.assertEqual(ambiguous["raw"]["powertrain"], "petrol|diesel")

    def test_cli_artifact_preserves_raw_records(self) -> None:
        input_dir = self.tmp_path / "staging"
        _write_records(input_dir, 48)
        target = self.tmp_path / "docs" / "research" / "spec-input.json"

        with mock.patch.object(adapter, "ROOT", self.tmp_path), \
                contextlib.redirect_stdout(io.StringIO()):
            exit_code = adapter.main([
                "--input-dir", str(input_dir),
                "--tool-input", str(target),
            ])

        self.assertEqual(exit_code, 0)
        artifact = json.loads(target.read_text(encoding="utf-8"))
        self.assertEqual(len(artifact["records"]), 48)
        self.assertTrue(all(isinstance(r.get("raw"), dict) for r in artifact["records"]))
        self.assertTrue(all("raw" not in r for r in artifact["observations"]))
        self.assertEqual(artifact["observations"], artifact["candidates"])


if __name__ == "__main__":
    unittest.main()
