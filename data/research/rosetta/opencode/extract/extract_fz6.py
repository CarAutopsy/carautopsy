#!/usr/bin/env python3
"""Reproducible offline extractor for the R-OC DE HSN/TSN corpus.

Input: KBA FZ 6.1 (Bestand ... am 1. Januar 2024) XLSX, hash-pinned.
Output: observations/de-hsn-tsn-*.jsonl + manifest.json + coverage.json + sources.json
under the lane directory. Standard library only (zipfile + ElementTree); no openpyxl.

The FZ 6.1 worksheet carries a title block (rows 1-8) and a trailing copyright row.
Only rows with a non-empty HSN (col B) AND TSN (col D) are identifier assertions;
title/navigation/copyright rows are skipped (they are not vehicle codes).

FZ 6.1 is an all-vehicle-class stock register: it has no M1 column, no model year,
no drivetrain. Observations are therefore UNMATCHED to configurations and carry
explicit limitations. M1 isolation requires a separate class-annotated KBA source.

Usage:
    python extract_fz6.py --xlsx <path> --out <lane_dir> [--sha256 <expected>]
"""
import argparse
import collections
import hashlib
import json
import os
import sys
import zipfile
import xml.etree.ElementTree as ET

M = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
EXPECTED_SHA256 = "2c2d5cac510214a8849f6429b2c9b4fdc85a9349114859f5d6ceceaef713a1c0"
SOURCE_URL = ("https://www.kba.de/SharedDocs/Downloads/DE/Statistik/Fahrzeuge/FZ6/"
              "fz6_2024.xlsx?__blob=publicationFile&v=2")
RELEASE = ("FZ 6.1 Bestand an Kraftfahrzeugen und Kraftfahrzeuganhängern nach "
           "Herstellern und Typen am 1. Januar 2024")
VERSION_DATE = "2024-01-01"
RIGHTS = "PUBLIC_OPEN (KBA govdata; verify exact license on govdata dataset page)"
LIMITATIONS = [
    "FZ 6.1 has no vehicle-class (M1) column",
    "no model year",
    "no drivetrain/powertrain",
    "handelsname is trade name not exact variant",
]
SHARD_MAX_BYTES = 5 * 1024 * 1024  # 5 MiB
SHARD_MAX_ROWS = 10000


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_sheet(xlsx_path, sheet_name="FZ 6.1"):
    z = zipfile.ZipFile(xlsx_path)
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    rmap = {rel.get("Id"): rel.get("Target") for rel in rels}
    target = None
    for s in wb.findall(".//{%s}sheet" % M):
        if s.get("name") == sheet_name:
            t = rmap[s.get("{%s}id" % R)]
            target = t if t.startswith("xl/") else "xl/" + t.lstrip("/")
    if target is None:
        raise ValueError("sheet %r not found" % sheet_name)
    ss = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("{%s}si" % M):
            ss.append("".join(t.text or "" for t in si.iter("{%s}t" % M)))

    def cv(c):
        t = c.get("t")
        v = c.find("{%s}v" % M)
        if t == "s":
            return ss[int(v.text)]
        if t == "inlineStr":
            return "".join(x.text or "" for x in c.iter("{%s}t" % M))
        return v.text if v is not None else None

    root = ET.fromstring(z.read(target))
    for r in root.findall(".//{%s}row" % M):
        rn = int(r.get("r"))
        cells = {}
        for c in r.findall("{%s}c" % M):
            ref = c.get("r")
            col = "".join(ch for ch in ref if ch.isalpha())
            cells[col] = cv(c)
        yield rn, cells


def iter_observations(xlsx_path, artifact_sha):
    for rn, cells in load_sheet(xlsx_path):
        if rn <= 8:  # title block + header
            continue
        hsn = cells.get("B")
        make = cells.get("C")
        tsn = cells.get("D")
        hn = cells.get("E")
        if hsn is None or tsn is None:
            continue
        hsn = str(hsn).strip()
        tsn = str(tsn).strip()
        if not hsn or not tsn:
            continue
        # KBA HSN/TSN are fixed-width vehicle codes: HSN = 4 chars,
        # TSN = 3 chars. Title/navigation/copyright/section-header rows
        # never satisfy this, so they cannot become observations.
        if len(hsn) != 4 or len(tsn) != 3:
            continue
        if not hsn.isalnum() or not tsn.isalnum():
            continue
        if "Kraftfahrt-Bundesamt" in str(make or "") or "Kraftfahrt-Bundesamt" in hsn:
            continue
        if "zur" in hsn.lower() and "inhaltsverzeichnis" in hsn.lower():
            continue
        obs = {
            "observation_id": "de-hsn-tsn:%s:%s" % (hsn, tsn),
            "country": "DE",
            "system": "DE_HSN_TSN",
            "code_components": {"hsn": hsn, "tsn": tsn, "field_2_2": None},
            "status": "OBSERVED",
            "identity": {
                "make": make, "model": None, "generation": None, "variant": None,
                "model_year": None, "drivetrain": None, "powertrain": None,
            },
            "source_ref": {
                "source_id": "kba-fz6-2024", "url": SOURCE_URL, "release": RELEASE,
                "version_date": VERSION_DATE,
                "locator": "sheet FZ 6.1, HSN=%s TSN=%s" % (hsn, tsn),
                "artifact_sha256": artifact_sha,
            },
            "source_scope": "PUBLIC",
            "rights_status": RIGHTS,
            "candidate_config_ids": [],
            "identity_match_status": "UNMATCHED",
            "evidence": ("KBA FZ 6.1 stock count row; HSN=%s TSN=%s manufacturer=%s "
                         "handelsname=%s." % (hsn, tsn, make, hn)),
            "limitations": LIMITATIONS,
        }
        yield obs


def dumps(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def write_corpus(obs_list, out_dir):
    obs_dir = os.path.join(out_dir, "observations")
    os.makedirs(obs_dir, exist_ok=True)
    shards = []
    cur = []
    cur_bytes = 0
    idx = 0

    def flush():
        nonlocal cur, cur_bytes, idx
        if not cur:
            return
        name = "de-hsn-tsn-%04d.jsonl" % idx
        path = os.path.join(obs_dir, name)
        blob = "".join(dumps(o) + "\n" for o in cur).encode("utf-8")
        with open(path, "wb") as f:
            f.write(blob)
        shards.append({"path": "observations/" + name,
                       "sha256": hashlib.sha256(blob).hexdigest(),
                       "rows": len(cur)})
        idx += 1
        cur = []
        cur_bytes = 0

    for o in obs_list:
        line_bytes = len((dumps(o) + "\n").encode("utf-8"))
        if cur and (cur_bytes + line_bytes > SHARD_MAX_BYTES or len(cur) >= SHARD_MAX_ROWS):
            flush()
        cur.append(o)
        cur_bytes += line_bytes
    flush()
    return shards


def build_metadata(shards, obs_list, artifact_sha):
    by_make = collections.Counter(o["identity"]["make"] for o in obs_list)
    distinct_hsn = len({o["code_components"]["hsn"] for o in obs_list})
    n = len(obs_list)
    generated = "2026-12-07T12:00:00Z"
    manifest = {
        "schema_version": 1, "lane": "R-OC (OpenCode)", "generated_utc": generated,
        "counts": {
            "DE_HSN_TSN_observations": n, "DE_distinct_hsn_tsn_pairs": n,
            "DE_distinct_hsn": distinct_hsn, "AT_NATCODE_observations": 0,
            "total_observations": n,
        },
        "by_country": {"DE": n, "AT": 0},
        "by_system": {"DE_HSN_TSN": n, "AT_NATCODE": 0},
        "by_make": dict(sorted(by_make.items())),
        "files": shards,
        "input_artifact": {"path": "fz6_2024.xlsx (not committed)", "sha256": artifact_sha},
        "rights": "KBA FZ 6.1 published via govdata; verify exact license before redistribution.",
        "limitations": [
            "No AT Natcode observations collected (access barrier).",
            "DE observations are UNMATCHED to configs (no model/year in source).",
            "No fabricated identifiers.",
        ],
    }
    coverage = {
        "schema_version": 1, "lane": "R-OC (OpenCode)", "generated_utc": generated,
        "by_country": {
            "DE": {"observations": n, "distinct_codes": n, "unmatched": n,
                   "matched": 0, "ambiguous": 0, "no_code": 0},
            "AT": {"observations": 0, "distinct_codes": 0, "unmatched": 0,
                   "matched": 0, "ambiguous": 0, "no_code": 0},
        },
        "by_system": {"DE_HSN_TSN": n, "AT_NATCODE": 0},
        "by_make": dict(sorted(by_make.items())),
        "exact_match": 0, "candidate": 0, "ambiguous": 0, "unmatched": n, "no_code": 0,
        "notes": ["DE observations unmatched (no model/year in source).",
                  "AT: access barrier, 0 observations."],
    }
    return manifest, coverage


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--xlsx", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--sha256", default=EXPECTED_SHA256)
    args = ap.parse_args()
    actual = sha256_file(args.xlsx)
    if actual != args.sha256:
        sys.exit("SHA256 mismatch: expected %s got %s" % (args.sha256, actual))
    obs = list(iter_observations(args.xlsx, actual))
    keys = [o["observation_id"] for o in obs]
    if len(keys) != len(set(keys)):
        sys.exit("duplicate observation_id in extraction")
    shards = write_corpus(obs, args.out)
    manifest, coverage = build_metadata(shards, obs, actual)
    with open(os.path.join(args.out, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
        f.write("\n")
    with open(os.path.join(args.out, "coverage.json"), "w", encoding="utf-8") as f:
        json.dump(coverage, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("observations:", len(obs), "distinct_hsn:", manifest["counts"]["DE_distinct_hsn"],
          "shards:", len(shards))


if __name__ == "__main__":
    main()
