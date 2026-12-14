#!/usr/bin/env python3
"""Start the whole first-drive shadow stack with one command (Windows, Linux, macOS).

builder -> shadow MASTER + TRIDENT selector -> pinned engine -> gateway -> (optional) web app.
Shadow only: nothing is published, imported or merged, and every result is a labelled user assumption.
"""
import argparse, collections, os, shutil, subprocess, sys, tempfile, threading, time
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]
import shadow_gateway, shadow_pack, trident_trial  # noqa: E402

REPO = Path(__file__).resolve().parents[1]


def drain_stderr(process, keep=8192):
    """Read a child's piped stderr continuously. The engine logs every request there; if nobody reads the pipe it fills (about 64 KB, a few hundred
    calculations) and the engine blocks on its next log line, so every calculation then hangs. Only the last ``keep`` bytes are retained."""
    tail = collections.deque(maxlen=keep)

    def pump():
        try:
            for chunk in iter(lambda: process.stderr.read(4096), b""):
                tail.extend(chunk)
        except (OSError, ValueError):  # the pipe was closed on shutdown
            pass
    threading.Thread(target=pump, daemon=True).start()
    return tail


class _DrainedSubprocess:
    """Stands in for the ``subprocess`` module inside trident_trial (a file owned by another lane, left unchanged): same behaviour, but any
    child started with a piped stderr gets that pipe drained."""

    def __getattr__(self, name):
        return getattr(subprocess, name)

    @staticmethod
    def Popen(*args, **kwargs):  # noqa: N802
        process = subprocess.Popen(*args, **kwargs)
        if kwargs.get("stderr") == subprocess.PIPE:
            drain_stderr(process)
        return process


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--chronos-root", type=Path, required=True, help="clean checkout of CHRONOS pin edab39be54e2eb6d3b26ae64fddb82d298b1e362")
    ap.add_argument("--workspace", type=Path, default=REPO / ".shadow" / "shadow-run", help="directory named shadow-*; cleared on start")
    ap.add_argument("--gateway-port", type=int, default=8800)
    ap.add_argument("--selector-source", choices=("shadow", "rosetta"), default=None,
                    help="car list source: shadow (default) or the ROSETTA master; sets CARAUTOPSY_SELECTOR_SOURCE")
    ap.add_argument("--web", action="store_true", help="also build and start the website")
    ap.add_argument("--web-port", type=int, default=3199)
    a = ap.parse_args(argv)
    source = (a.selector_source or os.environ.get(shadow_gateway.SELECTOR_SOURCE_ENV) or "shadow").strip().lower()
    os.environ[shadow_gateway.SELECTOR_SOURCE_ENV] = source  # the gateway reads the same switch
    trident_trial.subprocess = _DrainedSubprocess()
    if source == "shadow":
        summary = shadow_pack.build(a.workspace, a.chronos_root)
        print(f"pack built: {summary['in_master']} configs in the shadow MASTER, {len(summary['omitted_no_drivetrain'])} visible blockers")
    else:
        print(f"selector source: {source} (data/master/rosetta_cars.csv); no shadow pack is built")
    work = Path(tempfile.mkdtemp(prefix="shadow-engine-"))
    web = None
    try:
        with trident_trial.engine(a.chronos_root, [], work) as port:
            gw = shadow_gateway.gateway_for(a.workspace, f"http://127.0.0.1:{port}", a.chronos_root,
                                            trident_trial.evidence.CHRONOS_HEAD, source)
            server = gw.serve(a.gateway_port)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            print(f"engine http://127.0.0.1:{port}  gateway http://127.0.0.1:{a.gateway_port}/health")
            if a.web:
                npm = shutil.which("npm") or shutil.which("npm.cmd")
                if not npm:
                    raise SystemExit("npm not found: install Node.js 22 first")
                env = {**os.environ, "SHADOW_GATEWAY_URL": f"http://127.0.0.1:{a.gateway_port}", "CARAUTOPSY_SHADOW": "1"}
                web_dir = REPO / "apps" / "web"
                subprocess.run([npm, "run", "shadow:build"], cwd=web_dir, env=env, check=True)
                web = subprocess.Popen([npm, "run", "shadow:start", "--", "-H", "127.0.0.1", "-p", str(a.web_port)], cwd=web_dir, env=env)
                print(f"website http://127.0.0.1:{a.web_port}/")
            print("running; press Ctrl-C to stop")
            while True:
                time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        if web is not None:
            web.terminate()
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
