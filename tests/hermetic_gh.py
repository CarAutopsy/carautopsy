"""Keep hive pipeline subprocess tests away from the real GitHub CLI.

The hive pipeline tests used to prepend a directory holding an extensionless
Python script named ``gh`` to PATH. That works on POSIX. On Windows,
CreateProcess resolves ``gh`` to the real, authenticated ``gh.exe`` instead, so
the pipeline under test invoked the real GitHub CLI with the developer's
credentials.

``GH_INTERCEPT`` is prepended to each sandbox ``sitecustomize.py``. Inside the
pipeline subprocess it rewrites any ``gh`` argv to ``python <stub> ...`` on
every platform, and it fails closed when no stub is configured. The stub
contents and the assertions of each test are unchanged.
"""

GH_STUB_ENV = "HIVE_TEST_GH_STUB"

GH_INTERCEPT = r'''
import os as _hermetic_os
import subprocess as _hermetic_subprocess
import sys as _hermetic_sys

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
