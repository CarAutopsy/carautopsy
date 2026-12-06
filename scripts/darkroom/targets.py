"""Target family list and link discovery for DARKROOM expansion (issue #296).

- Target families: FIRST100 family ledger + catalog variants (read-only) + OPTICS submissions,
  deduplicated by (manufacturer, model family, generation-if-stated).
- Discovery: only from seed pages that were themselves submitted in NEXUS (gallery/category/press
  pages). Each seed page is fetched politely (robots.txt, per-host delay, redirect checks) and image
  links are extracted deterministically. Nothing is crawled beyond one hop from a submitted page.
"""
from __future__ import annotations

import glob
import html
import json
import re
import urllib.parse
from html.parser import HTMLParser
from pathlib import Path

from . import core

ALIASES = {"vw": "Volkswagen", "volkswagen": "Volkswagen", "skoda": "Skoda", "škoda": "Skoda", "mini": "MINI",
           "seat": "SEAT", "kgm": "KGM", "mg": "MG", "byd": "BYD", "nio": "NIO", "gac": "GAC", "omoda": "OMODA",
           "jaecoo": "JAECOO", "xpeng": "XPENG", "smart": "smart"}
NON_MAKE_PREFIX = {"mg4": ("MG", "MG4 EV"), "mgs5": ("MG", "MGS5 EV"), "mg3": ("MG", "MG3 Hybrid+"),
                   "firefly": ("Firefly", "Firefly")}


def norm(s: str) -> str:
    s = urllib.parse.unquote(s).lower().replace("š", "s").replace("ë", "e")
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def split_family(label: str) -> tuple[str, str]:
    parts = (label or "").split(None, 1)
    if not parts:
        return "", ""
    first = parts[0].lower()
    if first in NON_MAKE_PREFIX:
        return NON_MAKE_PREFIX[first]
    return ALIASES.get(first, parts[0]), (parts[1].strip() if len(parts) > 1 else "")


def build_targets(repo: Path, submission_families: list[tuple[str, str]] = ()) -> list[dict]:
    out: dict[tuple, dict] = {}

    def add(make, model, gen, source):
        if not make or not model:
            return
        key = (norm(make), norm(model), norm(gen or ""))
        t = out.setdefault(key, {"manufacturer": make, "model": model, "generation": gen or None, "sources": []})
        if source not in t["sources"]:
            t["sources"].append(source)

    ledgers = sorted(glob.glob(str(repo / "data/research/first100/first100_family_ledger_*.json")))
    if ledgers:
        led = json.loads(Path(ledgers[-1]).read_text(encoding="utf-8"))
        for f in led.get("families", []):
            mk, md = split_family(f["canonical_family"])
            add(mk, md, None, f"first100:{Path(ledgers[-1]).name}#{f.get('target_rank')}")
    for f in sorted(glob.glob(str(repo / "catalog/variants/*.json"))):
        i = json.loads(Path(f).read_text(encoding="utf-8")).get("identity", {})
        mk = ALIASES.get((i.get("make") or "").lower(), i.get("make"))
        add(mk, i.get("model"), i.get("generation"), "catalog")
    for mk, md in submission_families:
        add(mk, md, None, "optics_submission")
    # collapse generation-specific entries onto the family when a generation-less entry exists
    for key in [k for k in out if k[2]]:
        base = (key[0], key[1], "")
        if base in out:
            for s in out[key]["sources"]:
                if s not in out[base]["sources"]:
                    out[base]["sources"].append(s)
            out[base].setdefault("generations_seen", []).append(out[key]["generation"])
            del out[key]
    fams = sorted(out.values(), key=lambda t: (t["manufacturer"].lower(), t["model"].lower(), t["generation"] or ""))
    for i, t in enumerate(fams):
        t["target_id"] = f"T{i + 1:03d}"
        t["match_tokens"] = match_tokens(t)
    return fams


def match_tokens(t: dict) -> list[list[str]]:
    """Alternatives (split on '/'), each a list of tokens that must all appear."""
    make = norm(t["manufacturer"])
    alts = []
    for part in re.split(r"\s*/\s*", t["model"]):
        toks = [x for x in norm(part).split() if x not in ("ev", "hybrid", "dm", "i", "touring", "st", "sw")]
        if not toks:
            toks = norm(part).split()
        alts.append(toks)
    return [[make] + a if make not in a else a for a in alts]


def match_target(text: str, targets: list[dict]) -> str | None:
    words = set(norm(text).split())
    joined = " " + norm(text) + " "
    best, best_len = None, 0
    for t in targets:
        for alt in t["match_tokens"]:
            make_ok = alt[0] in words or (alt[0] == "volkswagen" and ("vw" in words)) or (alt[0] == "skoda" and "koda" in words)
            model = alt[1:]
            make_ok = make_ok or bool(model and model[0].startswith(alt[0]))  # e.g. "MG4" carries the make
            if make_ok and model and all(f" {m} " in joined for m in model):
                if len(" ".join(model)) > best_len:
                    best, best_len = t["target_id"], len(" ".join(model))
    return best


class _Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links: list[tuple[str, str]] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta" and a.get("property") in ("og:image", "og:image:url") and a.get("content"):
            self.links.append(("og:image", a["content"]))
        elif tag == "a" and a.get("href"):
            self.links.append(("a", a["href"]))
        elif tag == "img":
            for k in ("data-src", "src"):
                if a.get(k):
                    self.links.append(("img", a[k]))
            if a.get("srcset"):
                cands = [c.strip().split(" ")[0] for c in a["srcset"].split(",") if c.strip()]
                if cands:
                    self.links.append(("srcset-largest", cands[-1]))


def extract_image_links(page_url: str, body: str, cap: int = 300) -> list[dict]:
    p = _Links()
    p.feed(body)
    out, seen = [], set()
    for kind, href in p.links:
        u = urllib.parse.urljoin(page_url, html.unescape(href.strip())).split("#")[0]
        if not u.startswith(("http://", "https://")):
            continue
        orig = core.commons_original_url(u)
        if orig:
            u, kind = orig, "commons-file-link"
        elif not core.IMAGE_EXT_RE.search(urllib.parse.urlsplit(u).path) and kind == "a":
            continue
        if "upload.wikimedia.org" in u and "/thumb/" in u:
            continue  # Commons thumbnails: the File: link gives the original
        if u in seen:
            continue
        seen.add(u)
        out.append({"url": u, "kind": kind, "seed_page": page_url})
        if len(out) >= cap:
            break
    return out
