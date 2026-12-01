"""Credential isolation of the hive pipeline subprocess tests.

Synthetic canaries stand in for the owner's credentials. Every value contains
``CANARY_MARKER``; none of them may reach a fixture or pipeline subprocess.
"""
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from hermetic_gh import (
    CANARY_EXIT_CODE, CANARY_MARKER, GH_INTERCEPT, INHERITED_ENV_ALLOWLIST, hermetic_env,
)

TESTS = Path(__file__).resolve().parent

CANARY_KEYS = (
    "GH_TOKEN", "GITHUB_TOKEN", "GH_ENTERPRISE_TOKEN",
    "DEEPSEEK_API_KEY", "DEEPSEEK_API_CARAUTOPSY_KEY", "GEMINI_API_KEY", "QWEN_API_KEY",
    "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "AWS_SECRET_ACCESS_KEY",
    "GIT_ASKPASS", "SSH_AUTH_SOCK", "HIVE_UNLISTED_SECRET",
)
CANARIES = {key: f"{CANARY_MARKER}-{key.lower()}" for key in CANARY_KEYS}

# Every test module that spawns autonomous_pipeline.py.
PIPELINE_TEST_MODULES = (
    "test_hive_pipeline_preflight",
    "test_hive_pipeline_robots_denial",
    "test_hive_pipeline_target_failure",
    "test_hive_restart_interruption",
    "test_hive_retry_recovery",
    "test_hive_research_gate",
)


class HermeticEnvironmentTests(unittest.TestCase):
    def test_allowlist_drops_every_inherited_credential(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, CANARIES):
            env = hermetic_env(directory)
        for key, value in CANARIES.items():
            self.assertNotIn(key, env)
            self.assertNotIn(value, env.values())
        self.assertFalse(any(CANARY_MARKER in f"{k}={v}" for k, v in env.items()))
        inherited = {k for k in env if k.upper() in INHERITED_ENV_ALLOWLIST}
        self.assertTrue(inherited <= {k for k in os.environ if k.upper() in INHERITED_ENV_ALLOWLIST})

    def test_home_and_cli_configuration_are_inside_the_sandbox(self):
        with tempfile.TemporaryDirectory() as directory:
            env = hermetic_env(directory)
            sandbox = Path(directory).resolve()
            for key in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA",
                        "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "GH_CONFIG_DIR"):
                self.assertTrue(Path(env[key]).resolve().is_relative_to(sandbox), key)
                self.assertTrue(Path(env[key]).is_dir(), key)
            self.assertEqual(env["GIT_CONFIG_NOSYSTEM"], "1")
            self.assertEqual(env["GIT_CONFIG_GLOBAL"], os.devnull)
            self.assertEqual(env["GIT_TERMINAL_PROMPT"], "0")

    def test_explicit_overrides_are_the_only_way_to_add_values(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, CANARIES):
            env = hermetic_env(directory, QWEN_API_KEY="synthetic-key")
        self.assertEqual(env["QWEN_API_KEY"], "synthetic-key")
        self.assertNotIn("GH_TOKEN", env)

    def test_child_process_sees_no_canary(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, CANARIES):
            result = subprocess.run(
                [sys.executable, "-c", "import json, os; print(json.dumps(dict(os.environ)))"],
                env=hermetic_env(directory), capture_output=True, text=True, check=True,
            )
        child = json.loads(result.stdout)
        self.assertFalse([k for k, v in child.items() if CANARY_MARKER in f"{k}={v}"])

    def test_git_reads_no_system_or_global_configuration(self):
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(
                ["git", "config", "--list", "--show-origin"],
                cwd=directory, env=hermetic_env(directory),
                capture_output=True, text=True, check=True,
            )
        origins = {line.split("\t", 1)[0] for line in result.stdout.splitlines() if line}
        self.assertEqual(origins, {"command line:"}, result.stdout)

    def test_intercept_tripwire_stops_a_leaked_canary(self):
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "sitecustomize.py").write_text(GH_INTERCEPT, encoding="utf-8")
            env = hermetic_env(directory, PYTHONPATH=directory,
                               HIVE_UNLISTED_SECRET=CANARIES["HIVE_UNLISTED_SECRET"])
            result = subprocess.run([sys.executable, "-c", "print('reached')"],
                                    env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, CANARY_EXIT_CODE, result.stderr)
        self.assertIn("HERMETIC_CANARY_LEAKED: inherited variable HIVE_UNLISTED_SECRET", result.stderr)
        self.assertNotIn("reached", result.stdout)

    def test_intercept_refuses_real_gh_without_stub(self):
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "sitecustomize.py").write_text(GH_INTERCEPT, encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-c",
                 "import subprocess; subprocess.run(['gh', 'auth', 'status'])"],
                env=hermetic_env(directory, PYTHONPATH=directory),
                capture_output=True, text=True,
            )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("hermetic test refused to run the real gh CLI", result.stderr)

    def test_pipeline_test_modules_do_not_copy_the_parent_environment(self):
        for name in PIPELINE_TEST_MODULES:
            source = (TESTS / f"{name}.py").read_text(encoding="utf-8")
            with self.subTest(module=name):
                self.assertIn("hermetic_env", source)
                self.assertIn("GH_INTERCEPT", source)
                for pattern in ("os.environ.copy()", "dict(os.environ)",
                                "**os.environ", "os.environ.items()"):
                    self.assertFalse(pattern in source, f"{name} uses {pattern}")

    def test_pipeline_suites_pass_with_canaries_in_the_parent_environment(self):
        # End to end: every pipeline subprocess loads GH_INTERCEPT, whose
        # tripwire exits with CANARY_EXIT_CODE if any canary was inherited.
        suite = unittest.defaultTestLoader.loadTestsFromNames(PIPELINE_TEST_MODULES)
        with patch.dict(os.environ, CANARIES):
            result = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)
        def summary(trace):
            lines = [line for line in trace.splitlines() if line.strip()]
            leak = [line for line in lines if "HERMETIC_CANARY_LEAKED" in line]
            return (leak or [line for line in lines if "Error" in line] or lines)[-1].strip()

        problems = [f"{test.id()}: {summary(trace)}"
                    for test, trace in result.failures + result.errors]
        self.assertEqual(problems, [])
        self.assertGreater(result.testsRun, 0)


if __name__ == "__main__":
    unittest.main()
