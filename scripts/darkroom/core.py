"""OPERATION DARKROOM core: NEXUS payload intake, URL classification and image validation.

Private internal prototype (issue #296). Deterministic, stdlib-only except optional Pillow.
No network access in this module. Nothing here approves a photo; identity fields that a
submission did not state stay ``None`` (unknown) and claimed values are kept verbatim with
their source submission.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import struct
import urllib.parse
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

try:  # optional, already installed on the owner machine; never installed by this tool
    from PIL import Image  # type: ignore

    PIL_AVAILABLE = True
except Exception:  # pragma: no cover - environment dependent
    Image = None  # type: ignore
    PIL_AVAILABLE = False

RAW_HEADING = "## Raw sanitized response"
VIEWS = ("FRONT", "FRONT_LEFT", "LEFT", "REAR_LEFT", "REAR", "REAR_RIGHT", "RIGHT", "FRONT_RIGHT")
CLASSES = (
    "DIRECT_ORIGINAL",
    "RESIZED_DERIVATIVE",
    "THUMBNAIL",
    "GALLERY_PAGE",
    "CGI",
    "BROKEN",
    "RESTRICTED",
    "DUPLICATE_CANDIDATE",
)
MAX_BYTES_DEFAULT = 60 * 1024 * 1024
THUMBNAIL_MAX_EDGE = 800
MAX_PIXELS = 120_000_000
URL_RE = re.compile(r"https?://[^\s)\]>\"'`|<]+")
IMAGE_EXT_RE = re.compile(r"\.(jpe?g|png|webp|gif|tiff?|avif)(\?|$)", re.I)


# ---------------------------------------------------------------- NEXUS contract
def nexus_payload(raw: bytes) -> bytes:
    """Return the NEXUS payload bytes: stripped section after the raw-response heading."""
    text = raw.decode("utf-8")
    idx = text.find(RAW_HEADING)
    if idx < 0:
        raise ValueError("missing '## Raw sanitized response' heading")
    return text[idx + len(RAW_HEADING):].strip().encode("utf-8")


def verify_nexus_sha(raw: bytes, declared: str) -> bool:
    return hashlib.sha256(nexus_payload(raw)).hexdigest() == declared.strip().lower()


def parse_issue_body(body: str) -> dict[str, str | None]:
    def grab(label: str) -> str | None:
        m = re.search(rf"^{re.escape(label)}:\s*(.+)$", body, re.M)
        return m.group(1).strip() if m else None

    return {
        "submission_id": grab("Submission ID"),
        "provider": grab("Provider"),
        "title": grab("Title"),
        "scope": grab("External audit scope"),
        "locator": grab("Payload locator"),
        "declared_sha256": grab("Payload SHA-256"),
    }


def scope_label(scope: str | None) -> str:
    """Anything not explicitly PUBLIC_ONLY is treated as LOCAL_ONLY (fail closed)."""
    return "PUBLIC" if (scope or "").strip().upper() == "PUBLIC_ONLY" else "LOCAL_ONLY"


# ---------------------------------------------------------------- candidates
HINT_KEYS = {
    "manufacturer": ("manufacturer", "make", "brand", "oem"),
    "model": ("model", "family", "vehicle", "model_name"),
    "generation": ("generation", "exact_body_generation", "body_generation"),
    "trim": ("trim_applicability", "trim", "variant"),
    "view": ("view", "viewing_angle", "angle", "direction"),
    "model_year": ("model_year",),
    "market": ("market",),
    "colour": ("colour", "color"),
    "creator": ("creator", "author", "photographer"),
    "license": ("rights_reference", "license", "licence", "license_name", "licence_name"),
    "claimed_asset_id": ("asset_id", "id"),
}


def _hints(obj: dict) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for name, keys in HINT_KEYS.items():
        for k in keys:
            v = obj.get(k)
            if isinstance(v, (str, int, float)) and str(v).strip() and not URL_RE.match(str(v)):
                out[name] = str(v).strip()
                break
    return out


def _json_blocks(text: str) -> Iterable[Any]:
    for m in re.finditer(r"```json\s*\n(.*?)\n```", text, re.S):
        try:
            yield json.loads(m.group(1))
        except json.JSONDecodeError:
            continue


def _walk(node: Any, path: str = ""):
    if isinstance(node, dict):
        yield node, path
        for k, v in node.items():
            yield from _walk(v, f"{path}.{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _walk(v, f"{path}[{i}]")


def clean_url(u: str) -> str:
    return u.rstrip(".,;:")


def extract_candidates(payload_text: str) -> list[dict[str, Any]]:
    """Every URL in the payload, with verbatim hints from the JSON object that holds it."""
    found: dict[str, dict[str, Any]] = {}
    for block in _json_blocks(payload_text):
        for obj, path in _walk(block):
            hints = _hints(obj)
            for k, v in obj.items():
                vals = v if isinstance(v, list) else [v]
                for s in vals:
                    if isinstance(s, str) and URL_RE.fullmatch(s.strip()):
                        u = clean_url(s.strip())
                        rec = found.setdefault(u, {"url": u, "keys": [], "hints": {}})
                        rec["keys"].append(k)
                        for hk, hv in hints.items():
                            rec["hints"].setdefault(hk, hv)
    for m in URL_RE.finditer(payload_text):
        u = clean_url(m.group(0))
        found.setdefault(u, {"url": u, "keys": ["free_text"], "hints": {}})
    return sorted(found.values(), key=lambda r: r["url"])


# ---------------------------------------------------------------- URL classification
def commons_original_url(url: str) -> str | None:
    """Map a Commons ``File:`` page to its original upload URL (Wikimedia md5 path scheme)."""
    p = urllib.parse.urlsplit(url)
    if p.netloc != "commons.wikimedia.org":
        return None
    path = urllib.parse.unquote(p.path)
    if not path.startswith("/wiki/File:"):
        return None
    name = path[len("/wiki/File:"):].replace(" ", "_")
    if not name:
        return None
    name = name[0].upper() + name[1:]
    h = hashlib.md5(name.encode("utf-8")).hexdigest()
    return f"https://upload.wikimedia.org/wikipedia/commons/{h[0]}/{h[:2]}/{urllib.parse.quote(name)}"


def canonical_url(url: str) -> str:
    p = urllib.parse.urlsplit(url)
    path = urllib.parse.quote(urllib.parse.unquote(p.path), safe="/,()%-_.~!$&'*+=:@")
    return urllib.parse.urlunsplit((p.scheme.lower(), p.netloc.lower(), path, p.query, ""))


def classify_url(url: str) -> str:
    """Pre-download classification from the URL alone."""
    p = urllib.parse.urlsplit(url)
    host, path, q = p.netloc.lower(), p.path, p.query
    low = (path + "?" + q).lower()
    if host == "thumb.wikimedia.org":
        return "THUMBNAIL"
    if host == "upload.wikimedia.org":
        return "THUMBNAIL" if "/thumb/" in path else "DIRECT_ORIGINAL"
    if host == "commons.wikimedia.org" and "/wiki/File:" in urllib.parse.unquote(path):
        return "GALLERY_PAGE"
    if any(t in low for t in ("studioproportional", "transparent_exterior", "configurator", "/render", "cgi")):
        return "CGI"
    if re.search(r"-\d{2,4}x\d{2,4}\.(jpe?g|png|webp)", low) or "-l.jpg.webp" in low or "/cache/" in low \
            or re.search(r"/(f_auto|q_auto|w_\d+|c_\w+)[,/]", low):
        return "RESIZED_DERIVATIVE"
    if re.search(r"(thumb|_tn\.|-150x|-300x|small)", low):
        return "THUMBNAIL"
    if IMAGE_EXT_RE.search(path):
        return "DIRECT_ORIGINAL"
    return "GALLERY_PAGE"


def asset_id_for(url: str) -> str:
    return "DR-" + hashlib.sha256(canonical_url(url).encode("utf-8")).hexdigest()[:12].upper()


# ---------------------------------------------------------------- image validation
def sniff(data: bytes) -> str | None:
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if data[:4] in (b"II*\x00", b"MM\x00*"):
        return "image/tiff"
    if data[4:12] in (b"ftypavif", b"ftypavis"):
        return "image/avif"
    return None


EXT = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp", "image/gif": "gif",
       "image/tiff": "tif", "image/avif": "avif"}


def looks_like_html(data: bytes) -> bool:
    head = data[:512].lstrip().lower()
    return head.startswith((b"<!doctype", b"<html", b"<?xml", b"<head", b"<body", b"{")) or b"<html" in head


def _png_dims(d: bytes):
    return struct.unpack(">II", d[16:24]) if len(d) >= 24 else None


def _jpeg_complete(d: bytes) -> bool:
    """An EOI marker must exist; vendor trailers after EOI (e.g. Samsung SEFT) are legal.
    Truncation inside the scan data is caught by the full Pillow decode."""
    return d.rfind(b"\xff\xd9") > 2


@dataclass
class Validation:
    ok: bool
    mime: str | None = None
    width: int | None = None
    height: int | None = None
    reason: str | None = None
    decoder: str = "pillow" if PIL_AVAILABLE else "stdlib"


def validate_image(data: bytes, declared_mime: str | None = None, max_bytes: int = MAX_BYTES_DEFAULT) -> Validation:
    if len(data) == 0:
        return Validation(False, reason="EMPTY")
    if len(data) > max_bytes:
        return Validation(False, reason="SIZE_CAP_EXCEEDED")
    mime = sniff(data)
    if mime is None:
        return Validation(False, reason="HTML_NOT_IMAGE" if looks_like_html(data) else "UNKNOWN_MAGIC")
    dm = (declared_mime or "").split(";")[0].strip().lower()
    dm = {"image/jpg": "image/jpeg", "image/pjpeg": "image/jpeg"}.get(dm, dm)
    if dm and dm not in ("application/octet-stream", "binary/octet-stream") and dm != mime:
        return Validation(False, mime=mime, reason=f"MIME_MISMATCH:{dm}")
    if mime == "image/jpeg" and not _jpeg_complete(data):
        return Validation(False, mime=mime, reason="TRUNCATED_JPEG")
    if PIL_AVAILABLE:
        import io
        try:
            with Image.open(io.BytesIO(data)) as im:
                if im.size[0] * im.size[1] > MAX_PIXELS:
                    return Validation(False, mime=mime, width=im.size[0], height=im.size[1],
                                      reason="PIXEL_BUDGET_EXCEEDED")
                im.verify()
            with Image.open(io.BytesIO(data)) as im:
                im.load()  # full decode catches truncated scanlines
                w, h = im.size
        except Exception as e:  # noqa: BLE001
            return Validation(False, mime=mime, reason=f"DECODE_FAILED:{type(e).__name__}")
    else:
        dims = _png_dims(data) if mime == "image/png" and data[-8:-4] == b"IEND" else None
        if not dims:
            return Validation(False, mime=mime, reason="DECODE_UNAVAILABLE")
        w, h = dims
        if w * h > MAX_PIXELS:
            return Validation(False, mime=mime, width=w, height=h, reason="PIXEL_BUDGET_EXCEEDED")
    if w < 16 or h < 16:
        return Validation(False, mime=mime, width=w, height=h, reason="DIMENSIONS_TOO_SMALL")
    return Validation(True, mime=mime, width=w, height=h)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def dhash(path_or_bytes, size: int = 8) -> str | None:
    """64-bit difference hash; None when Pillow is unavailable."""
    if not PIL_AVAILABLE:
        return None
    import io
    src = io.BytesIO(path_or_bytes) if isinstance(path_or_bytes, (bytes, bytearray)) else path_or_bytes
    with Image.open(src) as im:
        g = im.convert("L").resize((size + 1, size), Image.LANCZOS)
        px = list(g.tobytes())
    bits = 0
    for r in range(size):
        for c in range(size):
            bits = (bits << 1) | (px[r * (size + 1) + c] > px[r * (size + 1) + c + 1])
    return f"{bits:0{size * size // 4}x}"


def hamming(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1")


# ---------------------------------------------------------------- paths
def safe_join(root: Path, *parts: str) -> Path:
    root = Path(root).resolve()
    target = root.joinpath(*parts).resolve()
    if os.path.commonpath([str(root), str(target)]) != str(root):
        raise ValueError(f"path escapes workspace: {target}")
    return target


def original_filename(asset_id: str, sha256: str, mime: str) -> str:
    if not re.fullmatch(r"DR-[0-9A-F]{12}", asset_id) or not re.fullmatch(r"[0-9a-f]{64}", sha256):
        raise ValueError("non-deterministic name inputs")
    return f"{asset_id}__{sha256[:16]}.{EXT[mime]}"


# ---------------------------------------------------------------- identity / views
VIEW_PATTERNS = [
    (r"front[\s_,-]*left|left[\s_,-]*front|frontleft|front[\s_-]*3/4[\s_-]*left", "FRONT_LEFT"),
    (r"front[\s_,-]*right|right[\s_,-]*front", "FRONT_RIGHT"),
    (r"rear[\s_,-]*left|left[\s_,-]*rear|back[\s_,-]*left", "REAR_LEFT"),
    (r"rear[\s_,-]*right|right[\s_,-]*rear|back[\s_,-]*right", "REAR_RIGHT"),
    (r"left[\s_,-]*side|side[\s_,-]*left|profile[\s_,-]*left", "LEFT"),
    (r"right[\s_,-]*side|side[\s_,-]*right|profile[\s_,-]*right", "RIGHT"),
    (r"\(front\)|[\s_,-]front(\.|$|[\s_,)])", "FRONT"),
    (r"\(rear\)|[\s_,-](rear|back)(\.|$|[\s_,)])", "REAR"),
]


def normalize_view(text: str | None) -> str | None:
    if not text:
        return None
    t = text.strip().upper().replace(" ", "_").replace("-", "_")
    if t in VIEWS:
        return t
    low = " " + urllib.parse.unquote(text).lower() + " "
    for pat, v in VIEW_PATTERNS:
        if re.search(pat, low):
            return v
    return None


PILOT = {
    "TESLA_MODEL_Y_JUNIPER_STANDARD_RWD": {
        "label": "Tesla Model Y Juniper Standard RWD",
        "all": [r"tesla", r"model[\s_]*y"],
        "identity": [r"standard"],
        "exclude": [r"performance", r"premium", r"long[\s_]*range", r"\bl\b", r"awd"],
    },
    "SKODA_ELROQ_50": {
        "label": "Skoda Elroq 50",
        "all": [r"[sš]koda|elroq", r"elroq"],
        "identity": [r"elroq[\s_]*50\b"],
        "exclude": [r"\brs\b", r"_rs_", r"85x?", r"\b60\b", r"sportline"],
    },
    "KIA_EV3_AIR": {
        "label": "Kia EV3 Air",
        "all": [r"kia", r"ev3"],
        "identity": [r"\bair\b|_air[_.]"],
        "exclude": [r"gt[\s_-]*line", r"\bgt\b", r"earth"],
    },
    "RENAULT_5_ETECH_EV40": {
        "label": "Renault 5 E-Tech ev40",
        "all": [r"renault", r"\b5\b|_5_|r5"],
        "identity": [r"ev[\s_]*40|40[\s_]*kwh"],
        "exclude": [r"ev[\s_]*52|52[\s_]*kwh", r"alpine", r"turbo"],
    },
    "VW_GOLF_VIII_FL_15TSI_LIFE": {
        "label": "VW Golf VIII facelift 1.5 TSI Life",
        "all": [r"golf"],
        "identity": [r"\blife\b", r"1[.,]5[\s_]*tsi"],
        "exclude": [r"\bgti\b", r"\bgtd\b", r"\bgte\b", r"\br\b(?!-?line)", r"r[\s_-]*line", r"variant"],
    },
}


def pilot_match(text: str) -> tuple[str | None, str]:
    """Return (pilot_key, reason). Requires explicit identity evidence; never substitutes."""
    low = urllib.parse.unquote(text).lower().replace("_", " ")
    for key, rule in PILOT.items():
        if all(re.search(p, low) for p in rule["all"]):
            hit_ex = [p for p in rule["exclude"] if re.search(p, low)]
            if hit_ex:
                return None, f"{key}:EXCLUDED_VARIANT({hit_ex[0]})"
            if all(re.search(p, low) for p in rule["identity"]):
                return key, f"{key}:IDENTITY_EVIDENCE"
            return None, f"{key}:FAMILY_ONLY_NO_TRIM_EVIDENCE"
    return None, "NOT_PILOT_FAMILY"


MAKES = ["Tesla", "Skoda", "Škoda", "Kia", "Renault", "Volkswagen", "VW", "Audi", "BMW", "Mercedes-Benz", "Toyota",
         "Lexus", "Honda", "Nissan", "Hyundai", "Ford", "BYD", "Polestar", "Volvo", "Zeekr", "Leapmotor", "MG", "Dacia",
         "Cupra", "Peugeot", "Opel", "Fiat", "Citroen"]


def make_from_text(text: str) -> str | None:
    low = urllib.parse.unquote(text).lower().replace("_", " ")
    for m in MAKES:
        if re.search(rf"(^|[\s/(]){re.escape(m.lower())}([\s,)]|$)", low):
            return {"Škoda": "Skoda", "VW": "Volkswagen"}.get(m, m)
    return None


# ---------------------------------------------------------------- background / straightness
BACKGROUND_TYPES = ("TRANSPARENT", "WHITE_STUDIO", "PLAIN_GREY", "ENVIRONMENT", "UNKNOWN")


def background_type(src, band: float = 0.03, share: float = 0.92) -> str:
    """Deterministic border-pixel classification. Reads only; never alters the image."""
    if not PIL_AVAILABLE:
        return "UNKNOWN"
    import io
    try:
        fh = io.BytesIO(src) if isinstance(src, (bytes, bytearray)) else src
        with Image.open(fh) as im:
            im.thumbnail((400, 400))
            rgba = im.convert("RGBA")
    except Exception:  # noqa: BLE001
        return "UNKNOWN"
    w, h = rgba.size
    bw, bh = max(1, int(w * band)), max(1, int(h * band))
    px = rgba.load()
    border = [px[x, y] for y in range(h) for x in range(w) if x < bw or x >= w - bw or y < bh or y >= h - bh]
    n = len(border)
    if sum(1 for p in border if p[3] < 16) / n >= share:
        return "TRANSPARENT"
    opaque = [p for p in border if p[3] >= 16]
    n = max(1, len(opaque))  # shares of the opaque border (mixed alpha+white borders stay WHITE_STUDIO)
    if sum(1 for r, g, b, _ in opaque if min(r, g, b) >= 235 and max(r, g, b) - min(r, g, b) <= 12) / n >= share:
        return "WHITE_STUDIO"
    lum = [(r + g + b) / 3 for r, g, b, _ in opaque]
    if lum:
        mean = sum(lum) / len(lum)
        sd = (sum((v - mean) ** 2 for v in lum) / len(lum)) ** 0.5
        neutral = sum(1 for r, g, b, _ in opaque if max(r, g, b) - min(r, g, b) <= 14) / n
        if neutral >= share and sd <= 10 and mean >= 150:
            return "PLAIN_GREY"
    return "ENVIRONMENT"


def view_straightness(view: str | None) -> str:
    """From the view label (claimed or filename token), not a geometric measurement."""
    if view in ("FRONT", "REAR", "LEFT", "RIGHT"):
        return "ORTHOGONAL"
    if view in ("FRONT_LEFT", "FRONT_RIGHT", "REAR_LEFT", "REAR_RIGHT"):
        return "THREE_QUARTER"
    return "UNKNOWN"


def background_removal_terms(license_text: str | None, host: str) -> str:
    """Whether the claimed source terms APPEAR to permit derivatives such as background removal.
    Advisory only; removal itself still requires separate owner approval."""
    t = (license_text or "").lower()
    if re.search(r"\bnd\b|-nd\b|no ?deriv|media use only|editorial|all rights reserved|prohibited", t):
        return "NOT_PERMITTED_BY_CLAIMED_TERMS"
    if re.search(r"cc[\s-]*by|cc0|public domain|creative commons attribution", t):
        return "APPEARS_PERMITTED_UNDER_CLAIMED_LICENCE_UNVERIFIED"
    if host == "upload.wikimedia.org":
        return "UNKNOWN_CHECK_COMMONS_FILE_PAGE_LICENCE"
    return "UNKNOWN"
