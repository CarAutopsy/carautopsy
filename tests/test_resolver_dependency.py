"""The temporal wrapper fails closed on a missing or altered resolver (D4)."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import temporal  # noqa: E402


class ResolverDependencyTests(unittest.TestCase):
    def load_from(self, mutate):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            for name in ("resolver.py", "oracle_manifest.json"):
                shutil.copy(temporal._HOME / name, home / name)
            mutate(home / "resolver.py")
            with mock.patch.object(temporal, "_HOME", home):
                temporal._load()

    def test_altered_resolver_is_refused(self):
        with self.assertRaisesRegex(RuntimeError, "oracle manifest"):
            self.load_from(lambda path: path.write_bytes(path.read_bytes() + b"\n# altered\n"))

    def test_missing_resolver_is_refused(self):
        with self.assertRaises(FileNotFoundError):
            self.load_from(Path.unlink)


if __name__ == "__main__":
    unittest.main()
