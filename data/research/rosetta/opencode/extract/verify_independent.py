#!/usr/bin/env python3
"""Independent (non-ElementTree) verification of the R-OC DE HSN/TSN corpus.

Uses a regex-based XLSX reader (different code path from extract_fz6.py) to
re-derive the (HSN,TSN) pair set from the hash-pinned FZ 6.1 workbook and
compare it against the committed observations. Produces a machine-readable
peer-check receipt.

Usage:
  python verify_independent.py --xlsx <path> --lane <lane_dir> --out <receipt.json>
"""
import argparse
import hashlib
import json
import os
import re
import sys
import zipfile

EXPECTED_SHA = "2c2d5cac510214a8849f6429b2c9b4fdc85a9349114859f5d6ceceaef713a1c0"


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def read_shared_strings(z):
    # regex-based: extract <si>...</si> blocks, collect text
    if "xl/sharedStrings.xml" not in z.namelist():
        return []
    raw = z.read("xl/sharedStrings.xml").decode("utf-8")
    # split into <si> blocks
    sis = re.findall(r"<si>(.*?)</si>", raw, re.S)
    out = []
    for si in sis:
        # collect all <t>...</t> text (including rich text runs)
        texts = re.findall(r"<t[^>]*>(.*?)</t>", si, re.S)
        # unescape basic entities
        s = "".join(texts)
        s = s.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"').replace("&apos;", "'")
        out.append(s)
    return out


def find_sheet_target(z, name="FZ 6.1"):
    wb = z.read("xl/workbook.xml").decode("utf-8")
    rels = z.read("xl/_rels/workbook.xml.rels").decode("utf-8")
    # find sheet rId
    m = re.search(r'<sheet[^>]*name="%s"[^>]*r:id="([^"]+)"' % re.escape(name), wb)
    if not m:
        # try r:id before name
        m = re.search(r'<sheet[^>]*r:id="([^"]+)"[^>]*name="%s"' % re.escape(name), wb)
    if not m:
        raise ValueError("sheet not found")
    rid = m.group(1)
    m2 = re.search(r'<Relationship[^>]*Id="%s"[^>]*Target="([^"]+)"' % rid, rels)
    if not m2:
        raise ValueError("rel not found")
    target = m2.group(1)
    if not target.startswith("xl/"):
        target = "xl/" + target.lstrip("/")
    return target


def parse_rows_regex(z, target, ss):
    raw = z.read(target).decode("utf-8")
    pairs = set()
    junk = []
    row_matches = re.findall(r'<row[^>]*r="(\d+)"[^>]*>(.*?)</row>', raw, re.S)
    for rn_str, rowbody in row_matches:
        rn = int(rn_str)
        if rn <= 8:
            continue
        # parse cells: <c r="B12" t="s"><v>5</v></c> or inline
        cells = {}
        for cm in re.finditer(r'<c\b([^>]*?)(?:>(.*?)</c>|/>)', rowbody, re.S):
            attrs = cm.group(1)
            body = cm.group(2) or ""
            rm = re.search(r'\br="([A-Z]+)\d+"', attrs)
            if not rm:
                continue
            col = rm.group(1)
            tm = re.search(r'\bt="([^"]+)"', attrs)
            t = tm.group(1) if tm else None
            vm = re.search(r'<v>(.*?)</v>', body, re.S)
            if not vm:
                continue
            val = vm.group(1)
            if t == "s":
                try:
                    val = ss[int(val)]
                except (ValueError, IndexError):
                    val = None
            cells[col] = val
        hsn = cells.get("B")
        tsn = cells.get("D")
        if hsn is None or tsn is None:
            continue
        hsn = str(hsn).strip()
        tsn = str(tsn).strip()
        if not hsn or not tsn:
            continue
        if "Kraftfahrt-Bundesamt" in hsn:
            junk.append((rn, hsn, "copyright"))
            continue
        pairs.add((hsn, tsn))
    return pairs, junk


def load_committed(lane):
    import glob
    rows = []
    obs_dir = os.path.join(lane, "observations")
    for p in sorted(glob.glob(os.path.join(obs_dir, "*.jsonl"))):
        with open(p, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    o = json.loads(line)
                    rows.append((o["code_components"]["hsn"], o["code_components"]["tsn"]))
    return set(rows), len(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--xlsx", required=True)
    ap.add_argument("--lane", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    actual_sha = sha256_file(args.xlsx)
    committed_set, committed_n = load_committed(args.lane)

    z = zipfile.ZipFile(args.xlsx)
    ss = read_shared_strings(z)
    target = find_sheet_target(z)
    pairs, junk = parse_rows_regex(z, target, ss)
    z.close()

    # validation of formats
    hsn_bad = [p for p in pairs if not (len(p[0]) == 4 and p[0].isdigit())]
    tsn_bad = [p for p in pairs if not (len(p[1]) == 3 and p[1].isalnum() and p[1].isascii())]

    missing = committed_set - pairs   # in committed but not re-extracted
    extra = pairs - committed_set      # in re-extracted but not committed

    receipt = {
        "receipt_type": "rosetta-peer-check",
        "lane": "R-OC",
        "verifier": "R-CL-004 (independent regex reader)",
        "xlsx_sha256": actual_sha,
        "xlsx_sha256_expected": EXPECTED_SHA,
        "xlsx_sha_match": actual_sha == EXPECTED_SHA,
        "committed_count": committed_n,
        "independent_count": len(pairs),
        "distinct_committed": len(committed_set),
        "distinct_independent": len(pairs),
        "missing_from_independent": len(missing),
        "extra_in_independent": len(extra),
        "byte_set_equal": committed_set == pairs,
        "hsn_invalid_count": len(hsn_bad),
        "tsn_invalid_count": len(tsn_bad),
        "junk_rows_excluded": len(junk),
        "junk_rows": junk,
        "hsn_invalid_samples": hsn_bad[:10],
        "tsn_invalid_samples": tsn_bad[:10],
        "verdict": "PASS" if (committed_set == pairs and not hsn_bad and not tsn_bad and actual_sha == EXPECTED_SHA) else "FAIL",
    }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(receipt, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(json.dumps({k: receipt[k] for k in ("committed_count","independent_count","byte_set_equal","verdict")}, indent=2))


if __name__ == "__main__":
    main()
