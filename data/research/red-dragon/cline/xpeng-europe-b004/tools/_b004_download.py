"""Re-download the 13 sha256-pinned XPENG B002 primary-source PDFs and verify each hash.

DRAGON-XPENG-EUROPE-B004-A setup: the PDF binaries were never committed (only their
sha256 pins in data/research/red-dragon/cline/xpeng-europe-b002/sources.json), so the
corpus is restored byte-exactly from the pinned official XPENG CDN URLs and every file
is verified against the recorded sha256 BEFORE any extraction happens.
"""
from __future__ import annotations

import hashlib
import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent  # this helper lives at the worktree root
SOURCES = ROOT / "data/research/red-dragon/cline/xpeng-europe-b002/sources.json"
OUT_DIR = ROOT / "data/research/captures/red-dragon-b004"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    doc = json.loads(SOURCES.read_text(encoding="utf-8"))
    results = []
    failures = 0
    for src in doc["sources"]:
        sid, url, expected = src["id"], src["url"], src["sha256"]
        dest = OUT_DIR / f"{sid}.pdf"
        entry = {"id": sid, "url": url, "retrieved_at_utc": utc_now(), "http_status": None,
                 "bytes": None, "sha256": None, "expected_sha256": expected, "match": False,
                 "error": None}
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (research-retrieval; CarAutopsy red-dragon)"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                entry["http_status"] = resp.status
                data = resp.read()
            dest.write_bytes(data)
            entry["bytes"] = len(data)
            entry["sha256"] = sha256_file(dest)
            entry["match"] = entry["sha256"] == expected
            if not entry["match"]:
                failures += 1
        except Exception as exc:  # noqa: BLE001 - log and continue
            entry["error"] = f"{type(exc).__name__}: {exc}"
            failures += 1
        results.append(entry)
        status = "OK " if entry["match"] else "FAIL"
        print(f"[{status}] {sid}: bytes={entry['bytes']} sha256={entry['sha256']} err={entry['error']}", flush=True)

    log = {"schema_version": "dragon-b004-retrieval-log-1",
           "generated_at_utc": utc_now(),
           "source_manifest": "data/research/red-dragon/cline/xpeng-europe-b002/sources.json",
           "results": results}
    (OUT_DIR / "retrieval-log.json").write_text(json.dumps(log, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"done: {sum(1 for r in results if r['match'])}/{len(results)} verified, failures={failures}")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
