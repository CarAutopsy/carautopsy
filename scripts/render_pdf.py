"""OPTIONAL: print a rendered PRESSROOM HTML report to PDF with a local headless browser.

Owner decision OD-2 (a browser on the runner VM) is still open, so this script
is never required: it adds no dependency and is not used by any test that must
pass. It looks for an installed Chromium-family browser (``PRESSROOM_BROWSER``,
then Microsoft Edge, Chrome or Chromium) and prints the exact HTML file it is
given. If none is found it exits with status 3 and a clear message.

Usage: ``python scripts/render_pdf.py REPORT.html OUT.pdf``
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

NO_BROWSER = 3
CANDIDATES = (
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "/usr/bin/microsoft-edge", "/usr/bin/chromium", "/usr/bin/chromium-browser",
    "/usr/bin/google-chrome",
)
NAMES = ("msedge", "microsoft-edge", "chromium", "chromium-browser", "google-chrome", "chrome")


def find_browser() -> str | None:
    env = os.environ.get("PRESSROOM_BROWSER")
    if env and Path(env).is_file():
        return env
    for path in CANDIDATES:
        if Path(path).is_file():
            return path
    for name in NAMES:
        found = shutil.which(name)
        if found:
            return found
    return None


def render_pdf(html_path: Path, pdf_path: Path, browser: str, timeout: int = 120) -> None:
    html_path, pdf_path = Path(html_path).resolve(), Path(pdf_path).resolve()
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as profile:
        cmd = [browser, "--headless", "--disable-gpu", "--no-first-run", "--disable-extensions",
               "--disable-background-networking", "--no-pdf-header-footer",
               f"--user-data-dir={profile}", f"--print-to-pdf={pdf_path}", html_path.as_uri()]
        subprocess.run(cmd, check=True, timeout=timeout, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL)
    if not pdf_path.is_file() or pdf_path.stat().st_size == 0:
        raise RuntimeError("the browser did not write a PDF")


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2:
        print("usage: python scripts/render_pdf.py REPORT.html OUT.pdf", file=sys.stderr)
        return 2
    browser = find_browser()
    if browser is None:
        print("PDF NOT_RENDERED: no headless Edge/Chromium found (OD-2 open). "
              "Set PRESSROOM_BROWSER to a Chromium-family browser to enable PDF output.", file=sys.stderr)
        return NO_BROWSER
    render_pdf(Path(args[0]), Path(args[1]), browser)
    print(args[1])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
