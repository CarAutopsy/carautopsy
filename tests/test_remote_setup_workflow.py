"""Static check: remote-setup.yml must never overwrite an existing docs/README.md."""
from pathlib import Path
import re
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_PATH = ROOT / ".github" / "workflows" / "remote-setup.yml"


def setup_script():
    workflow = yaml.safe_load(WORKFLOW_PATH.read_text(encoding="utf-8"))
    for step in workflow["jobs"]["remote_setup"]["steps"]:
        if "python - <<'PY'" in step.get("run", ""):
            return step["run"]
    raise AssertionError("remote-setup.yml has no inline Python setup step")


class RemoteSetupReadmeTest(unittest.TestCase):
    def test_docs_readme_is_never_written_unconditionally(self):
        script = setup_script()
        self.assertIsNone(
            re.search(r"(?<![\w])write\(\s*[\"']docs/README\.md[\"']", script),
            "docs/README.md must not be written with the overwriting write()",
        )

    def test_docs_readme_is_written_only_if_missing(self):
        script = setup_script()
        self.assertRegex(script, r"write_if_missing\(\s*[\"']docs/README\.md[\"']")
        helper = re.search(r"def write_if_missing\(.*?\n\n", script, re.S)
        self.assertIsNotNone(helper)
        self.assertIn(".exists()", helper.group(0))
        self.assertIn("return", helper.group(0))


if __name__ == "__main__":
    unittest.main()
