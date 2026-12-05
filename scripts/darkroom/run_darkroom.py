"""OPERATION DARKROOM CLI (private internal prototype, issue #296).

    python -m scripts.darkroom.run_darkroom intake   --nexus PATH --issues 256-266
    python -m scripts.darkroom.run_darkroom plan
    python -m scripts.darkroom.run_darkroom download --limit 10        # bounded trial
    python -m scripts.darkroom.run_darkroom download --pilot-first     # FIRST LIGHT then the rest
    python -m scripts.darkroom.run_darkroom register                   # manifests + gallery

Workspace defaults to %USERPROFILE%\\Documents\\CarAutopsy-OPTICS (outside every repository).
LOCAL_ONLY payload content never leaves this machine: this tool calls no model of any kind.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
from collections import defaultdict
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    __package__ = "scripts.darkroom"

from . import core  # noqa: E402
from . import targets as tg  # noqa: E402
from .fetch import Downloader, fetch_html  # noqa: E402
from .gallery import build_gallery  # noqa: E402

DEFAULT_WS = Path(os.environ.get("DARKROOM_WORKSPACE", Path.home() / "Documents" / "CarAutopsy-OPTICS"))
SUBDIRS = ["00_Manifests", "01_Originals", "02_Quarantine", "03_Restricted", "04_Normalized/master_2400x1600",
           "04_Normalized/webp_1600x1067", "04_Normalized/webp_1200x800", "04_Normalized/webp_600x400",
           "05_Review", "06_Calibration", "07_Audit_Reports", "08_Missing_Assets", "09_For_Adobe", "10_Adobe_Returns"]
DOWNLOADABLE = {"DIRECT_ORIGINAL", "RESIZED_DERIVATIVE", "CGI"}  # thumbnails: originals are preferred
# Hosts whose discovered links may be downloaded. Wikimedia: licence per file, robots allow /wikipedia/.
# Every other discovered host stays DISCOVERED_TERMS_NOT_VERIFIED (recorded, not downloaded).
# OEM press hosts are NOT enabled: absence of an anti-automation clause is not permission (round-2 review).
# Enabling one needs an affirmative clause or explicit owner sign-off recorded here with date and URL.
DISCOVERY_DOWNLOAD_HOSTS = {"upload.wikimedia.org": "Wikimedia Commons (per-file licence on the File: page)"}
NOT_OEM_HOSTS = {"assets.adac.de", "www.adac.de"}
NEAR_DUP_BITS = 6
REPO = Path(__file__).resolve().parents[2]
MAX_WORKSPACE_BYTES = 20 * 1024 ** 3
MIN_FREE_BYTES = 30 * 1024 ** 3


def disk_status(ws: Path) -> dict:
    used = sum(f.stat().st_size for f in Path(ws).rglob("*") if f.is_file())
    free = shutil.disk_usage(ws).free
    return {"workspace_bytes": used, "free_bytes": free,
            "pause": used > MAX_WORKSPACE_BYTES or free < MIN_FREE_BYTES}


def _inside_git_worktree(path: Path) -> bool:
    p = Path(path).resolve()
    return any((q / ".git").exists() for q in [p, *p.parents])


def ws_paths(ws: Path) -> dict[str, Path]:
    ws = Path(ws)
    if _inside_git_worktree(ws):
        raise SystemExit(f"refusing workspace inside a git repository: {ws}")
    for s in SUBDIRS:
        (ws / s).mkdir(parents=True, exist_ok=True)
    m = ws / "00_Manifests"
    return {"ws": ws, "m": m, "orig": ws / "01_Originals", "quar": ws / "02_Quarantine", "aud": ws / "07_Audit_Reports",
            "miss": ws / "08_Missing_Assets", "payloads": m / "payloads"}


def dump(path: Path, obj) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1, ensure_ascii=False, sort_keys=False), encoding="utf-8")
    for i in range(10):
        try:
            tmp.replace(path)
            break
        except PermissionError:
            if i == 9:
                raise
            time.sleep(0.2 * (i + 1))


# ------------------------------------------------------------------ intake
def cmd_intake(a) -> None:
    P = ws_paths(a.workspace)
    P["payloads"].mkdir(exist_ok=True)
    lo, hi = (int(x) for x in a.issues.split("-"))
    subs = []
    for n in range(lo, hi + 1):
        if n in (101, 105, 110):
            continue  # never touched
        body = json.loads(subprocess.run(["gh", "issue", "view", str(n), "-R", "FareGraph/nexus", "--json", "body,title"],
                                         capture_output=True, check=True).stdout)["body"]
        meta = core.parse_issue_body(body)
        m = re.match(r"https://github.com/FareGraph/nexus/blob/([0-9a-f]{40})/(\S+)$", meta["locator"] or "")
        rec = {"issue": n, **{k: meta[k] for k in ("submission_id", "provider", "title", "scope", "declared_sha256")},
               "label": core.scope_label(meta["scope"]), "commit": m.group(1) if m else None,
               "path": m.group(2) if m else None}
        try:
            raw = subprocess.run(["git", "-C", str(a.nexus), "show", f"{rec['commit']}:{rec['path']}"],
                                 capture_output=True, check=True).stdout
            (P["payloads"] / f"{n}.md").write_bytes(raw)
            rec["sha256_verified"] = core.verify_nexus_sha(raw, meta["declared_sha256"] or "")
            rec["file_bytes"] = len(raw)
        except Exception as e:  # noqa: BLE001
            rec["sha256_verified"] = False
            rec["error"] = f"{type(e).__name__}"
        subs.append(rec)
        print(n, rec["label"], "sha_ok" if rec["sha256_verified"] else "SHA_FAIL", rec["title"])
    dump(P["m"] / "SUBMISSIONS.json", subs)


# ------------------------------------------------------------------ plan
def build_plan(subs: list[dict], payload_dir: Path) -> list[dict]:
    groups: dict[str, dict] = {}
    for s in subs:
        if not s.get("sha256_verified"):
            continue  # unverified payloads are not used
        text = core.nexus_payload((payload_dir / f"{s['issue']}.md").read_bytes()).decode("utf-8")
        for c in core.extract_candidates(text):
            url = c["url"]
            cls = core.classify_url(url)
            dl = url
            if cls == "GALLERY_PAGE":
                resolved = core.commons_original_url(url)
                if resolved:
                    dl, cls = resolved, "DIRECT_ORIGINAL"
                    resolved_from = url
                else:
                    resolved_from = None
            else:
                resolved_from = None
            key = core.canonical_url(dl)
            g = groups.setdefault(key, {"asset_id": core.asset_id_for(dl), "download_url": dl, "classification": cls,
                                        "candidate_urls": [], "submissions": [], "scopes": set(), "hints": {},
                                        "hint_sources": {}, "keys": set(), "public_urls": [], "public_hints": {}})
            if url not in g["candidate_urls"]:
                g["candidate_urls"].append(url)
            if s["label"] == "PUBLIC":
                if url not in g["public_urls"]:
                    g["public_urls"].append(url)
                for hk, hv in c["hints"].items():
                    g["public_hints"].setdefault(hk, hv)
            if resolved_from:
                g["resolved_from_commons_page"] = resolved_from
            if s["issue"] not in g["submissions"]:
                g["submissions"].append(s["issue"])
            g["scopes"].add(s["label"])
            g["keys"].update(c["keys"])
            for hk, hv in c["hints"].items():
                if hk not in g["hints"]:
                    g["hints"][hk] = hv
                    g["hint_sources"][hk] = f"nexus#{s['issue']} (claimed, unverified)"
    disc = payload_dir.parent / "DISCOVERED.json"
    if disc.exists():
        for d in json.loads(disc.read_text(encoding="utf-8"))["links"]:
            url = d["url"]
            cls = core.classify_url(url)
            key = core.canonical_url(url)
            g = groups.setdefault(key, {"asset_id": core.asset_id_for(url), "download_url": url, "classification": cls,
                                        "candidate_urls": [], "submissions": [], "scopes": set(), "hints": {},
                                        "hint_sources": {}, "keys": set(), "public_urls": [], "public_hints": {}})
            if url not in g["candidate_urls"]:
                g["candidate_urls"].append(url)
            g.setdefault("discovered_from", [])
            if d["seed_page"] not in g["discovered_from"]:
                g["discovered_from"].append(d["seed_page"])
            for n in d["seed_submissions"]:
                if n not in g["submissions"]:
                    g["submissions"].append(n)
            g["scopes"].add(d["seed_scope"])
            if d["seed_scope"] == "PUBLIC" and url not in g["public_urls"]:
                g["public_urls"].append(url)
            g["keys"].add("discovered:" + d["kind"])
    tf = payload_dir.parent / "TARGET_FAMILIES.json"
    T = json.loads(tf.read_text(encoding="utf-8"))["targets"] if tf.exists() else []
    plan = []
    for g in groups.values():
        g["scope"] = "PUBLIC" if "PUBLIC" in g["scopes"] else "LOCAL_ONLY"
        g["scopes"] = sorted(g["scopes"])
        g["keys"] = sorted(g["keys"])
        fname = urllib.parse.unquote(urllib.parse.urlsplit(g["download_url"]).path.rsplit("/", 1)[-1])
        g["filename_hint"] = fname
        text = " ".join([fname, g["hints"].get("model", ""), g["hints"].get("trim", "")])
        g["pilot_slot"], g["pilot_reason"] = core.pilot_match(text)
        g["download_eligible"] = g["classification"] in DOWNLOADABLE and bool(core.IMAGE_EXT_RE.search(
            urllib.parse.urlsplit(g["download_url"]).path) or g["classification"] in ("CGI", "RESIZED_DERIVATIVE"))
        g["target_id"] = tg.match_target(" ".join([fname, g["hints"].get("manufacturer", ""), g["hints"].get("model", "")]), T) if T else None
        submitted = any(not u.startswith("discovered:") for u in g["keys"])
        if g.get("discovered_from") and not submitted:
            host = urllib.parse.urlsplit(g["download_url"]).netloc
            if host in NOT_OEM_HOSTS:
                g["discovery_policy"], g["download_eligible"] = "NOT_OEM_SKIPPED", False
            elif host not in DISCOVERY_DOWNLOAD_HOSTS:
                g["discovery_policy"], g["download_eligible"] = "DISCOVERED_TERMS_NOT_VERIFIED", False
            elif not g["target_id"] and not g["pilot_slot"]:
                g["discovery_policy"], g["download_eligible"] = "DISCOVERED_NO_TARGET_MATCH", False
            else:
                g["discovery_policy"] = "DISCOVERED_ELIGIBLE"
                g["rights_reference"] = DISCOVERY_DOWNLOAD_HOSTS[host]
        plan.append(g)
    plan.sort(key=lambda g: (g["pilot_slot"] is None, g["asset_id"]))
    return plan


def cmd_plan(a) -> None:
    P = ws_paths(a.workspace)
    subs = json.loads((P["m"] / "SUBMISSIONS.json").read_text(encoding="utf-8"))
    plan = build_plan(subs, P["payloads"])
    dump(P["m"] / "CANDIDATE_PLAN.json", plan)
    by = defaultdict(int)
    for g in plan:
        by[g["classification"]] += 1
    print(len(plan), "unique candidate targets;", dict(by), "eligible:", sum(g["download_eligible"] for g in plan))


# ------------------------------------------------------------------ download
def cmd_download(a) -> None:
    P = ws_paths(a.workspace)
    plan = json.loads((P["m"] / "CANDIDATE_PLAN.json").read_text(encoding="utf-8"))
    elig = [g for g in plan if g["download_eligible"]]
    # pilot first, then batches by manufacturer (filename/claim token; unknown last)
    elig.sort(key=lambda g: (g["pilot_slot"] is None,
                             (g["hints"].get("manufacturer") or core.make_from_text(g["filename_hint"]) or "~"),
                             g["asset_id"]))
    items = [(g["asset_id"], g["download_url"]) for g in elig]
    if a.limit:
        items = items[: a.limit]
    d = Downloader(P["orig"], P["quar"], P["m"] / "DOWNLOAD_CHECKPOINT.json", host_delay=max(1.0, a.delay),
                   max_workers=a.workers)
    t0 = time.time()
    res = []
    for i in range(0, len(items), 20):
        ds = disk_status(P["ws"])
        if ds["pause"]:
            print("PAUSED: disk guard", ds)
            break
        res += d.run(items[i:i + 20])
    ds = disk_status(P["ws"])
    print(f"disk workspace={ds['workspace_bytes'] / 1024 ** 3:.2f} GB free={ds['free_bytes'] / 1024 ** 3:.1f} GB pause={ds['pause']}")
    by = defaultdict(int)
    for r in res:
        by[r["status"]] += 1
    print(f"{len(items)} attempted in {time.time() - t0:.1f}s peak_concurrency={d.peak_active}", dict(by))


# ------------------------------------------------------------------ register
def cmd_targets(a) -> None:
    P = ws_paths(a.workspace)
    plan = json.loads((P["m"] / "CANDIDATE_PLAN.json").read_text(encoding="utf-8"))
    subfams = sorted({(g["hints"].get("manufacturer"), g["hints"].get("model")) for g in plan
                      if g["hints"].get("manufacturer") and g["hints"].get("model")})
    t = tg.build_targets(REPO, subfams)
    dump(P["m"] / "TARGET_FAMILIES.json", {"count": len(t), "sources": ["first100 ledger", "catalog/variants",
                                                                        "OPTICS submissions"], "targets": t})
    print(len(t), "target families")


def cmd_discover(a) -> None:
    """One hop from submitted gallery/category/press pages; robots-checked and rate-limited."""
    P = ws_paths(a.workspace)
    plan = json.loads((P["m"] / "CANDIDATE_PLAN.json").read_text(encoding="utf-8"))
    out_path = P["m"] / "DISCOVERED.json"
    prev = json.loads(out_path.read_text(encoding="utf-8")) if out_path.exists() else {"seeds": {}, "links": []}
    seeds = [g for g in plan if g["classification"] == "GALLERY_PAGE" and not g.get("discovered_from")
             and not re.search(r"\.(pdf|xlsx?|zip)$", urllib.parse.urlsplit(g["download_url"]).path, re.I)]
    d = Downloader(P["orig"], P["quar"], P["m"] / "DISCOVERY_CHECKPOINT.json", host_delay=max(1.0, a.delay))
    known = {x["url"] for x in prev["links"]}
    for g in seeds:
        url = g["download_url"]
        if url in prev["seeds"]:
            continue
        status, body, why = fetch_html(d, url)
        links = tg.extract_image_links(url, body) if body else []
        prev["seeds"][url] = {"status": status, "reason": why, "links": len(links), "scope": g["scope"],
                              "submissions": g["submissions"], "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        for l in links:
            if l["url"] not in known:
                known.add(l["url"])
                prev["links"].append({**l, "seed_scope": g["scope"], "seed_submissions": g["submissions"]})
        dump(out_path, prev)  # checkpoint per seed
        print(status, len(links), url[:100] if g["scope"] == "PUBLIC" else g["asset_id"])
    print(len(prev["links"]), "discovered links from", len(prev["seeds"]), "seed pages")


def cmd_reconcile(a) -> None:
    """Rebuild checkpoint records for originals already on disk (e.g. after a corrupt checkpoint was reset).
    Only files whose name matches DR-<id>__<sha16> and whose bytes re-hash and re-validate are restored."""
    P = ws_paths(a.workspace)
    plan = {g["asset_id"]: g for g in json.loads((P["m"] / "CANDIDATE_PLAN.json").read_text(encoding="utf-8"))}
    from .fetch import Checkpoint
    cp = Checkpoint(P["m"] / "DOWNLOAD_CHECKPOINT.json")
    n = 0
    for f in sorted(P["orig"].iterdir()):
        m = re.fullmatch(r"(DR-[0-9A-F]{12})__([0-9a-f]{16})\.(\w+)", f.name)
        if not m or m.group(1) not in plan:
            continue
        prev = cp.data.get(m.group(1), {}).get("status")
        if prev not in (None, "DEFERRED", "PENDING"):
            continue  # only fill records that were lost; never override DOWNLOADED/RESTRICTED/BROKEN/HELD
        g = plan[m.group(1)]
        if not g["download_eligible"]:
            continue  # host policy no longer allows this file; register shows it as HELD_POLICY_WITHDRAWN
        data = f.read_bytes()
        sha = core.sha256_bytes(data)
        v = core.validate_image(data)
        if not sha.startswith(m.group(2)) or not v.ok:
            continue
        cp.put(m.group(1), {"key": m.group(1), "url": plan[m.group(1)]["download_url"], "status": "DOWNLOADED",
                            "sha256": sha, "bytes": len(data), "mime": v.mime, "width": v.width, "height": v.height,
                            "local_path": str(f), "final": True, "decoder": v.decoder, "attempts": None,
                            "retrieved_utc": None,
                            "reconstructed_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                            "reason": "reconstructed_from_disk (checkpoint reset); bytes re-hashed and re-validated"})
        n += 1
    print("restored", n, "records")


def family_key(x: dict) -> str:
    """Folder-safe family label from claimed manufacturer/model, else the filename (never invented)."""
    make = x.get("manufacturer") or "UnknownMake"
    model = x.get("model")
    if not model:
        stem = re.sub(r"\.[a-z]+$", "", urllib.parse.unquote(x["download_url"].rsplit("/", 1)[-1]), flags=re.I)
        model = "UNVERIFIED-" + stem[:40]
    s = f"{make}_{model}"
    return re.sub(r"[^A-Za-z0-9.-]+", "-", s).strip("-")[:80]


def cmd_register(a) -> None:
    P = ws_paths(a.workspace)
    plan = json.loads((P["m"] / "CANDIDATE_PLAN.json").read_text(encoding="utf-8"))
    cp = json.loads((P["m"] / "DOWNLOAD_CHECKPOINT.json").read_text(encoding="utf-8")) \
        if (P["m"] / "DOWNLOAD_CHECKPOINT.json").exists() else {}
    assets, receipt, restricted = [], [], []
    for g in plan:
        r = cp.get(g["asset_id"])
        status = r["status"] if r else ("NOT_DOWNLOADED_" + g["classification"] if not g["download_eligible"] else "PENDING")
        h = g["hints"]
        rec = {
            "asset_id": g["asset_id"], "manufacturer": h.get("manufacturer") or core.make_from_text(g["filename_hint"]),
            "manufacturer_source": "claimed" if h.get("manufacturer") else "filename_token",
            "model": h.get("model"), "family": h.get("model"), "generation": h.get("generation"),
            "market": h.get("market"), "model_year": h.get("model_year"), "trim": h.get("trim"),
            "trim_applicability": h.get("trim"), "view": core.normalize_view(h.get("view")) or core.normalize_view(g["filename_hint"]),
            "view_source": "claimed" if core.normalize_view(h.get("view")) else ("filename_token" if core.normalize_view(g["filename_hint"]) else None),
            "colour": h.get("colour"), "creator": h.get("creator"), "license_claimed": h.get("license"),
            "rights_status": "UNVERIFIED_PRIVATE_REVIEW_ONLY", "identity_claim_sources": g["hint_sources"],
            "source_url": g.get("resolved_from_commons_page") or g["candidate_urls"][0], "download_url": g["download_url"],
            "candidate_urls": g["candidate_urls"], "public_urls": g["public_urls"],
            "public_hints": g["public_hints"], "classification": g["classification"], "scope": g["scope"],
            "submissions": g["submissions"], "pilot_slot": g["pilot_slot"], "pilot_reason": g["pilot_reason"],
            "status": status, "reason": (r or {}).get("reason"), "retrieved_on": (r or {}).get("retrieved_utc"),
            "original_sha256": (r or {}).get("sha256"), "sha256": (r or {}).get("sha256"), "derivative_sha256": None,
            "native_width_px": (r or {}).get("width"), "native_height_px": (r or {}).get("height"),
            "width": (r or {}).get("width"), "height": (r or {}).get("height"), "bytes": (r or {}).get("bytes"),
            "mime": (r or {}).get("mime"), "local_path": (r or {}).get("local_path"), "http_status": (r or {}).get("http_status"),
            "attempts": (r or {}).get("attempts"), "calibration": None, "owner_decision": None,
            "evidence_grade": "OBSERVED" if r and r["status"] == "DOWNLOADED" else "CLAIMED_ONLY",
        }
        if rec["status"] == "DOWNLOADED" and max(rec["width"], rec["height"]) < core.THUMBNAIL_MAX_EDGE:
            rec["classification"] = "THUMBNAIL"
        rec["url_classification"] = g["classification"]
        if rec["status"] == "DOWNLOADED" and g.get("discovery_policy", "DISCOVERED_ELIGIBLE") != "DISCOVERED_ELIGIBLE":
            # fetched under a host policy that was later withdrawn: kept on disk, excluded from review/export
            rec["status"] = "HELD_POLICY_WITHDRAWN"
            rec["reason"] = f"downloaded before policy change; now {g.get('discovery_policy')}; owner decides"
        if rec["status"] in ("RESTRICTED", "BROKEN"):
            rec["classification"] = rec["status"]
        if rec["status"] == "RESTRICTED":
            restricted.append({"asset_id": rec["asset_id"], "url": rec["download_url"], "reason": rec["reason"], "scope": rec["scope"]})
        if r:
            receipt.append({k: r.get(k) for k in ("key", "url", "status", "reason", "http_status", "attempts", "sha256",
                                                    "bytes", "mime", "width", "height", "retrieved_utc", "local_path")})
        assets.append(rec)

    ok = [x for x in assets if x["status"] == "DOWNLOADED"]
    # owner-assigned view tags exported from the gallery (05_Review/OWNER_DECISIONS.json), bound to asset_id:sha256
    tags_file = P["ws"] / "05_Review" / "OWNER_DECISIONS.json"
    try:
        tags = json.loads(tags_file.read_text(encoding="utf-8")).get("view_tags", {}) if tags_file.exists() else {}
    except (json.JSONDecodeError, OSError, AttributeError):
        print("WARNING: 05_Review/OWNER_DECISIONS.json unreadable; owner view tags ignored", file=sys.stderr)
        tags = {}
    if not isinstance(tags, dict):
        tags = {}
    for x in ok:
        t = tags.get(f"{x['asset_id']}:{x['sha256']}")
        if t in core.VIEWS:
            x["view"], x["view_source"] = t, "owner_tag"
    # exact duplicates by sha256
    by_sha = defaultdict(list)
    for x in ok:
        by_sha[x["sha256"]].append(x["asset_id"])
    exact = [{"sha256": s, "assets": ids} for s, ids in by_sha.items() if len(ids) > 1]
    for grp in exact:
        for aid in grp["assets"][1:]:
            nxt = next(x for x in ok if x["asset_id"] == aid)
            nxt["duplicate_of"] = grp["assets"][0]
            nxt["classification"] = "DUPLICATE_CANDIDATE"
    # near duplicates by dHash; background and straightness (deterministic, read-only)
    for x in ok:
        x["dhash"] = core.dhash(x["local_path"]) if core.PIL_AVAILABLE else None
        x["near_duplicates"] = []
        x["background_type"] = core.background_type(x["local_path"])
        x["background_method"] = "border-pixel sampling (3% band, 92% share) on a 400px proxy"
    for x in assets:
        x["view_straightness"] = core.view_straightness(x["view"])
        x["background_removal_terms"] = core.background_removal_terms(
            x["license_claimed"], urllib.parse.urlsplit(x["download_url"]).netloc)
        x.setdefault("background_type", None)
        x["uniform_look_candidate"] = x["background_type"] in ("TRANSPARENT", "WHITE_STUDIO") \
            and x["view_straightness"] == "ORTHOGONAL"
    near = []
    for i, x in enumerate(ok):
        for y in ok[i + 1:]:
            if x["dhash"] and y["dhash"] and x["sha256"] != y["sha256"]:
                dist = core.hamming(x["dhash"], y["dhash"])
                if dist <= NEAR_DUP_BITS:
                    near.append({"a": x["asset_id"], "b": y["asset_id"], "hamming": dist})
                    x["near_duplicates"].append(y["asset_id"])
                    y["near_duplicates"].append(x["asset_id"])
    dup_reg = {"method": {"exact": "sha256 of original bytes",
                          "near": f"dHash 64-bit, hamming <= {NEAR_DUP_BITS}" if core.PIL_AVAILABLE else "UNAVAILABLE (Pillow missing)"},
               "exact_duplicates": exact, "near_duplicates": near, "policy": "no file deleted; owner decides"}

    # pilot slot coverage (candidate only; never approval)
    pilot_views = {k: {v: [] for v in core.VIEWS} for k in core.PILOT}
    for x in ok:
        if x["pilot_slot"] and x["view"] in core.VIEWS:
            pilot_views[x["pilot_slot"]][x["view"]].append(x["asset_id"])
    clean = {}
    for k, vs in pilot_views.items():
        for v, ids in vs.items():
            ids.sort(key=lambda i: next(y["background_type"] not in ("TRANSPARENT", "WHITE_STUDIO") for y in ok
                                        if y["asset_id"] == i))  # white/transparent first; others kept as alternatives
            clean[f"{k}:{v}"] = any(y["asset_id"] in ids and y["background_type"] in ("TRANSPARENT", "WHITE_STUDIO")
                                    for y in ok)
    missing = {core.PILOT[k]["label"]: [v for v, ids in vs.items() if not ids] for k, vs in pilot_views.items()}
    filled = sum(1 for vs in pilot_views.values() for ids in vs.values() if ids)
    clean_filled = sum(clean.values())
    family_near = defaultdict(list)
    for x in assets:
        if x["pilot_reason"] and x["pilot_reason"] != "NOT_PILOT_FAMILY":
            family_near[x["pilot_reason"].split(":")[0]].append(
                {"asset_id": x["asset_id"], "reason": x["pilot_reason"], "status": x["status"], "view": x["view"]})
    miss_reg = {"pilot_total_slots": 40, "pilot_candidate_filled": filled,
                "pilot_slots_with_white_or_transparent_original": clean_filled,
                "pilot_slots_filled_only_by_environment_shots_would_need_background_removal": filled - clean_filled,
                "pilot_slots_with_no_candidate": 40 - filled, "slots": pilot_views, "missing": missing,
                "family_candidates_rejected_for_identity": family_near,
                "note": "A filled slot means an identity-evidenced candidate exists; nothing is approved."}

    # family x view coverage and the Adobe hand-off (copies only; originals untouched)
    fam_views: dict[str, dict[str, list]] = defaultdict(lambda: {v: [] for v in core.VIEWS})
    for x in ok:
        if x.get("duplicate_of"):
            continue
        fam = family_key(x)
        if x["view"] in core.VIEWS:
            fam_views[fam][x["view"]].append(x)
        else:
            fam_views[fam]  # register the family even with no known view
    adobe = []
    for fam, vs in sorted(fam_views.items()):
        for v, xs in vs.items():
            if not xs:
                continue
            best = max(xs, key=lambda y: ((y["width"] or 0) * (y["height"] or 0),
                                         y["background_type"] in ("TRANSPARENT", "WHITE_STUDIO"), y["asset_id"]))
            src = Path(best["local_path"])
            dst = core.safe_join(P["ws"] / "09_For_Adobe", fam, f"{v}_{best['asset_id']}{src.suffix}")
            dst.parent.mkdir(parents=True, exist_ok=True)
            if not dst.exists() or core.sha256_bytes(dst.read_bytes()) != best["sha256"]:
                shutil.copyfile(src, dst)
            if core.sha256_bytes(dst.read_bytes()) != best["sha256"]:
                raise RuntimeError(f"copy hash mismatch {dst}")
            adobe.append({"family": fam, "view": v, "asset_id": best["asset_id"], "sha256": best["sha256"],
                          "native": f"{best['width']}x{best['height']}", "copy": str(dst),
                          "alternatives": [y["asset_id"] for y in xs if y is not best]})
    family_missing = {fam: [v for v, xs in vs.items() if not xs] for fam, vs in sorted(fam_views.items())}
    # coverage against the full target list (TARGET_FAMILIES.json)
    tf = P["m"] / "TARGET_FAMILIES.json"
    target_cov = []
    if tf.exists():
        T = json.loads(tf.read_text(encoding="utf-8"))["targets"]
        cand_by_t = defaultdict(list)
        for x in assets:
            tid = tg.match_target(" ".join(filter(None, [x["download_url"].rsplit("/", 1)[-1], x.get("manufacturer"),
                                                         x.get("model")])), T)
            x["target_id"] = tid
            if tid:
                cand_by_t[tid].append(x)
        for t in T:
            xs = cand_by_t.get(t["target_id"], [])
            dl = [x for x in xs if x["status"] == "DOWNLOADED"]
            views = sorted({x["view"] for x in dl if x["view"] in core.VIEWS})
            status = ("NEEDS_SOURCE" if not xs else "SOURCES_NOT_DOWNLOADED" if not dl
                      else "COMPLETE_8_VIEWS" if len(views) == 8 else "PARTIAL")
            target_cov.append({"target_id": t["target_id"], "family": f"{t['manufacturer']} {t['model']}",
                               "generation": t["generation"], "candidates": len(xs), "downloaded": len(dl),
                               "views_known": views, "views_missing": [v for v in core.VIEWS if v not in views],
                               "unknown_view_downloads": sum(1 for x in dl if x["view"] not in core.VIEWS),
                               "status": status})
    dump(P["m"] / "ADOBE_EXPORT_MANIFEST.json", {
        "note": "Copies of the best original per family/view (highest native pixels; white/transparent as tie-break). "
                "Originals in 01_Originals are untouched. Owner removes backgrounds manually in Adobe.",
        "returns": "Save cut-out PNGs to 10_Adobe_Returns/<family>/<VIEW>_<asset_id>.png; a later ingest hashes "
                   "them and links each to its asset_id as an owner-made derivative (derivative_sha256).",
        "items": adobe, "family_missing_views": family_missing})

    # gallery
    review = sorted(ok, key=lambda x: (not x["uniform_look_candidate"],
                                       x["background_type"] not in ("TRANSPARENT", "WHITE_STUDIO"),
                                       x["view_straightness"] != "ORTHOGONAL", x["asset_id"]))
    for x in review:
        x["local_href"] = Path(os.path.relpath(x["local_path"], P["ws"])).as_posix()
    (P["ws"] / "Review_Gallery.html").write_text(
        build_gallery([{k: v for k, v in x.items() if k != "owner_decision"} for x in review], missing, filled, 40,
                      family_missing),
        encoding="utf-8")
    queue = [{"asset_id": x["asset_id"], "sha256": x["sha256"], "local_path": x["local_path"], "pilot_slot": x["pilot_slot"],
              "view": x["view"], "classification": x["classification"], "decision": None} for x in review]
    quarantined = [x for x in assets if x["status"] == "QUARANTINED"]

    dump(P["m"] / "PHOTO_ASSET_MANIFEST.json", {"generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                                 "privacy": "PRIVATE INTERNAL - contains LOCAL_ONLY derived URLs; never commit",
                                                 "assets": assets})
    dump(P["m"] / "DOWNLOAD_RECEIPT.json", {"items": receipt, "restricted": restricted})
    dump(P["m"] / "DUPLICATE_REGISTER.json", dup_reg)
    dump(P["m"] / "OWNER_REVIEW_QUEUE.json", {"pre_approved": 0, "queue": queue})
    dump(P["m"] / "MISSING_VIEWS_REGISTER.json", miss_reg)
    miss_reg["families"] = family_missing
    miss_reg["target_families"] = target_cov
    miss_reg["target_status_counts"] = {s: sum(1 for t in target_cov if t["status"] == s) for s in
                                        ("COMPLETE_8_VIEWS", "PARTIAL", "SOURCES_NOT_DOWNLOADED", "NEEDS_SOURCE")}
    dump(P["m"] / "MISSING_VIEWS_REGISTER.json", miss_reg)
    dump(P["miss"] / "MISSING_VIEWS_REGISTER.json", miss_reg)
    stats = {
        "candidate_targets": len(assets), "candidate_urls": sum(len(x["candidate_urls"]) for x in assets),
        "attempted": len(receipt), "downloaded": len(ok), "quarantined": len(quarantined), "restricted": len(restricted),
        "broken": sum(x["status"] == "BROKEN" for x in assets),
        "not_downloaded_gallery_pages": sum(x["status"].startswith("NOT_DOWNLOADED") for x in assets),
        "exact_duplicate_groups": len(exact), "exact_duplicate_files": sum(len(g["assets"]) - 1 for g in exact),
        "near_duplicate_pairs": len(near), "unique_photos": len(by_sha),
        "bytes_originals": sum(x["bytes"] for x in ok), "pilot_filled": filled, "pilot_clean_filled": clean_filled,
        "background_types": {b: sum(1 for x in ok if x["background_type"] == b) for b in core.BACKGROUND_TYPES},
        "straightness": {s: sum(1 for x in ok if x["view_straightness"] == s)
                         for s in ("ORTHOGONAL", "THREE_QUARTER", "UNKNOWN")},
        "uniform_look_candidates": sum(1 for x in ok if x["uniform_look_candidate"]),
        "target_families": len(target_cov),
        "target_status_counts": {s: sum(1 for t in target_cov if t["status"] == s) for s in
                                 ("COMPLETE_8_VIEWS", "PARTIAL", "SOURCES_NOT_DOWNLOADED", "NEEDS_SOURCE")},
        "disk": disk_status(P["ws"]),
        "adobe_copies": len(adobe), "families_with_downloads": len(fam_views),
        "family_view_slots_covered": sum(1 for vs in fam_views.values() for xs in vs.values() if xs),
        "families": sorted({f"{x['manufacturer']} | {x['model']}" for x in ok}),
        "views": dict(sorted(defaultdict(int, {v: sum(1 for x in ok if x["view"] == v) for v in list(core.VIEWS) + [None]}).items(), key=str)),
        "classes": {c: sum(1 for x in assets if x["classification"] == c) for c in core.CLASSES},
    }
    dump(P["m"] / "RUN_STATS.json", stats)
    print(json.dumps({k: v for k, v in stats.items() if k != "families"}, indent=1, default=str))


def sanitize(manifest: dict, stats: dict, subs: list[dict]) -> dict:
    """Repository-safe summary.

    Only material observed in PUBLIC submissions is exported: URLs and claims that appeared in a PUBLIC
    payload, plus observed download facts (hash, size, dimensions). Anything that came only from a
    LOCAL_ONLY payload (other URL variants, hints, submission numbers) is dropped; LOCAL_ONLY-only assets
    appear as aggregate counts."""
    public_issues = {s["issue"] for s in subs if s.get("label") == "PUBLIC"}
    observed = ("asset_id", "classification", "status", "reason", "sha256", "native_width_px", "native_height_px",
                "bytes", "mime", "download_url", "background_type", "view_straightness")
    pub = []
    for x in manifest["assets"]:
        if x["scope"] != "PUBLIC" or x["status"].startswith("NOT_DOWNLOADED") or x["status"] == "HELD_POLICY_WITHDRAWN":
            continue  # not-attempted and held assets are summarised as counts only
        e = {k: x.get(k) for k in observed}
        public_urls = list(x.get("public_urls") or [])
        if e.get("reason"):
            e["reason"] = re.sub(r"https?://\S+", "<url>", str(e["reason"]))[:160]
        if x.get("download_url") not in public_urls:
            e["download_url"] = None  # first URL of the group may come from a LOCAL_ONLY payload
        e["public_source_urls"] = x.get("public_urls", [])
        e["public_claims"] = x.get("public_hints", {})
        e["public_submissions"] = [n for n in x["submissions"] if n in public_issues]
        pub.append(e)
    local = [x for x in manifest["assets"] if x["scope"] != "PUBLIC"]
    by = defaultdict(int)
    for x in local:
        by[x["status"]] += 1
    return {
        "operation": "DARKROOM", "issue": 296, "privacy": "sanitized: no LOCAL_ONLY-derived URLs, ids or filenames",
        "submissions": [{k: s.get(k) for k in ("issue", "label", "sha256_verified", "title")} for s in subs],
        "totals": {k: stats[k] for k in ("candidate_targets", "attempted", "downloaded", "quarantined", "restricted",
                                         "broken", "exact_duplicate_files", "near_duplicate_pairs", "unique_photos",
                                         "pilot_filled")},
        "local_only_status_counts": dict(by),
        "public_held_policy_withdrawn": sum(1 for x in manifest["assets"]
                                            if x["scope"] == "PUBLIC" and x["status"] == "HELD_POLICY_WITHDRAWN"),
        "public_not_attempted_counts": {s: sum(1 for x in manifest["assets"] if x["scope"] == "PUBLIC" and x["status"] == s)
                                        for s in sorted({x["status"] for x in manifest["assets"]}) if s.startswith("NOT_DOWNLOADED")},
        "public_assets": pub,
    }


def cmd_sanitize(a) -> None:
    P = ws_paths(a.workspace)
    man = json.loads((P["m"] / "PHOTO_ASSET_MANIFEST.json").read_text(encoding="utf-8"))
    stats = json.loads((P["m"] / "RUN_STATS.json").read_text(encoding="utf-8"))
    subs = json.loads((P["m"] / "SUBMISSIONS.json").read_text(encoding="utf-8"))
    a.out.parent.mkdir(parents=True, exist_ok=True)
    dump(a.out, sanitize(man, stats, subs))
    print("wrote", a.out)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workspace", type=Path, default=DEFAULT_WS)
    sp = ap.add_subparsers(dest="cmd", required=True)
    i = sp.add_parser("intake")
    i.add_argument("--nexus", type=Path, required=True)
    i.add_argument("--issues", default="256-266")
    sp.add_parser("plan")
    d = sp.add_parser("download")
    d.add_argument("--limit", type=int, default=0)
    d.add_argument("--delay", type=float, default=1.5, help="per-host delay in seconds (minimum 1.0)")
    d.add_argument("--workers", type=int, default=4)
    d.add_argument("--pilot-first", action="store_true", help="plan order already puts pilot matches first")
    sp.add_parser("register")
    sp.add_parser("targets")
    sp.add_parser("reconcile")
    dc = sp.add_parser("discover")
    dc.add_argument("--delay", type=float, default=2.0)
    z = sp.add_parser("sanitize")
    z.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    {"intake": cmd_intake, "plan": cmd_plan, "download": cmd_download, "register": cmd_register,
     "sanitize": cmd_sanitize, "targets": cmd_targets, "reconcile": cmd_reconcile, "discover": cmd_discover}[a.cmd](a)


if __name__ == "__main__":
    main()
