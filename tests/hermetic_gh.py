"""Keep hive pipeline subprocess tests away from the owner's credentials.

Two layers, both required:

``hermetic_env`` builds every fixture and pipeline subprocess environment from
an explicit allow-list instead of copying ``os.environ``. Provider API keys,
GitHub tokens, cloud credentials and any other inherited variable are dropped.
HOME, USERPROFILE, APPDATA, XDG and GitHub CLI configuration point into the
test sandbox, and Git ignores the system and global configuration, so neither
the GitHub CLI nor a Git credential helper can find the owner's login.

``GH_INTERCEPT`` is prepended to each sandbox ``sitecustomize.py``. Inside the
pipeline subprocess it rewrites any ``gh`` argv to ``python <stub> ...`` on
every platform (on Windows, CreateProcess would otherwise resolve ``gh`` to the
real ``gh.exe`` on PATH), and it fails closed when no stub is configured. It
also acts as a tripwire: if any variable carrying ``CANARY_MARKER`` reaches the
subprocess, it exits immediately with ``CANARY_EXIT_CODE``.
"""

import os
import site
from pathlib import Path

GH_STUB_ENV = "HIVE_TEST_GH_STUB"
CANARY_MARKER = "hermetic-canary"
CANARY_EXIT_CODE = 97

# Variables a Python/Git subprocess needs to start and that never carry
# credentials. Matched case-insensitively because Windows names are.
INHERITED_ENV_ALLOWLIST = frozenset({
    "PATH", "PATHEXT", "SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC",
    "TEMP", "TMP", "TMPDIR",
    "LANG", "LC_ALL", "LC_CTYPE", "TZ",
    "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE", "OS",
})


def hermetic_env(sandbox, **overrides):
    """Return a credential-free environment rooted in ``sandbox``.

    Only ``INHERITED_ENV_ALLOWLIST`` survives from ``os.environ``. Keyword
    arguments are applied last, so tests add synthetic values explicitly.
    """
    home = Path(sandbox) / "hermetic-home"
    hooks_dir = home / "empty-hooks"
    templates_dir = home / "empty-templates"
    for directory in (home, home / "AppData" / "Roaming", home / "AppData" / "Local",
                      home / "xdg-config", home / "xdg-cache", home / "gh-config",
                      hooks_dir, templates_dir):
        directory.mkdir(parents=True, exist_ok=True)

    env = {key: value for key, value in os.environ.items()
           if key.upper() in INHERITED_ENV_ALLOWLIST}
    env.update({
        "HOME": str(home),
        "USERPROFILE": str(home),
        "APPDATA": str(home / "AppData" / "Roaming"),
        "LOCALAPPDATA": str(home / "AppData" / "Local"),
        "XDG_CONFIG_HOME": str(home / "xdg-config"),
        "XDG_CACHE_HOME": str(home / "xdg-cache"),
        "GH_CONFIG_DIR": str(home / "gh-config"),
        "GH_PROMPT_DISABLED": "1",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_TEMPLATE_DIR": str(templates_dir),
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": "core.hooksPath",
        "GIT_CONFIG_VALUE_0": str(hooks_dir),
        "PYTHONDONTWRITEBYTECODE": "1",
        # Redirecting APPDATA/HOME would hide per-user site-packages; keep the
        # interpreter's own user base so dependencies still import.
        "PYTHONUSERBASE": site.getuserbase(),
    })
    env.update({key: str(value) for key, value in overrides.items()})
    return env


GH_INTERCEPT = r'''
import os as _hermetic_os
import subprocess as _hermetic_subprocess
import sys as _hermetic_sys

for _hermetic_key, _hermetic_value in _hermetic_os.environ.items():
    if "hermetic-canary" in (_hermetic_key + "=" + _hermetic_value).lower():
        _hermetic_sys.stderr.write(
            "HERMETIC_CANARY_LEAKED: inherited variable %s reached the pipeline\n" % _hermetic_key)
        _hermetic_sys.stderr.flush()
        _hermetic_os._exit(97)

_HERMETIC_GH_STUB = _hermetic_os.environ.get("HIVE_TEST_GH_STUB")
_hermetic_real_popen_init = _hermetic_subprocess.Popen.__init__


def _hermetic_popen_init(self, args, *popen_args, **popen_kwargs):
    argv = list(args) if isinstance(args, (list, tuple)) else None
    if argv and _hermetic_os.path.basename(str(argv[0])).lower() in ("gh", "gh.exe"):
        if not _HERMETIC_GH_STUB:
            raise RuntimeError("hermetic test refused to run the real gh CLI")
        args = [_hermetic_sys.executable, _HERMETIC_GH_STUB, *[str(a) for a in argv[1:]]]
    elif isinstance(args, str) and args.lstrip().split(" ", 1)[0].lower() in ("gh", "gh.exe"):
        raise RuntimeError("hermetic test refused a shell-string gh invocation")
    return _hermetic_real_popen_init(self, args, *popen_args, **popen_kwargs)


_hermetic_subprocess.Popen.__init__ = _hermetic_popen_init
'''
