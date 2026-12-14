#!/usr/bin/env python3
"""R-INT-033: consensus digest from the round-10 research answers (GAPS_R10_IDS.json).

Owner pilot rule: best available value for every field, flagged; nothing left empty
that any source or sibling can fill.

Pipeline (work order R-INT-033): normalise every research row to (make, model, trim,
engine/battery/kW tokens), map to the 224 gap config_ids, apply the source classes
(A official AT, B official DE/CH or ev.guru citing the AT list, C ADAC/press,
D no url/dealer/marketplace -> reject for price), consensus tech values (>=2 sources
within 2 % -> secondary), model "ab" prices, sibling fallbacks, historical known
facts. Output: data/inventory/rosetta_r_int_033_digest.json, consumed by
scripts/consolidate_vehicle_inventory.py r_int_033_integrate.
"""

from __future__ import annotations

import collections
import json
import re
import unicodedata
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

REPO = Path(__file__).resolve().parents[1]
INPUTS = Path(r"C:\Users\Architekt\Documents\GitHub\Projects\_worktrees\carautopsy\derive-inputs")
GAPS_PATH = INPUTS / "GAPS_R10_IDS.json"
INVENTORY_PATH = REPO / "data/inventory/consolidated_vehicle_inventory.json"
OUT_PATH = REPO / "data/inventory/rosetta_r_int_033_digest.json"

RESEARCH_FILES = [
    "RESEARCH_PROMPT_10A_GAPS_AT_GEMINI_1.md",
    "RESEARCH_PROMPT_10A_GAPS_AT_GEMINI_2.md",
    "RESEARCH_PROMPT_10A_GAPS_AT_GEMINI_3.md",
    "RESEARCH_PROMPT_10A_GAPS_AT_DEEPSEEK_1.md",
    "RESEARCH_PROMPT_10A_GAPS_AT_DEEPSEEK_2.md",
    "RESEARCH_PROMPT_10A_GAPS_AT_DEEPSEEK_3.md",
    "RESEARCH_PROMPT_10A_GAPS_AT_QWEN_1.md",
    "RESEARCH_PROMPT_10A_GAPS_AT_QWEN_2.md",
    "RESEARCH_PROMPT_10A_GAPS_AT_QWEN_3.md",
]
CLASS_RANK = {"A": 0, "B": 1, "C": 2, "D": 3}

# hidden/zero-width Unicode that breaks json parsing (work-order instruction)
INVISIBLE = "\u200b\u200c\u200d\ufeff\u200e\u200f\u2060\u2061\u2062\u2063\u00ad"

# stock/inventory, marketplace and dealer pages are never a price source (task fix 3)
DEALER_MARKERS = ("autoscout", "autouncle", "gebrauchtwagen", "marktplatz",
                  "bodner.", "laendleauto", "mobile.de", "willhaben", "kaernten",
                  "/inventory", "/shop/details", "boerse", "b\u00f6rse", "/angebote/")
OFFICIAL_AT = ("ford.at", "bmw.at", "volkswagen.at", "kia.com/at", "skoda.at",
               "jeep.at", "opel.at", "volvocars.com/at", "toyota.at",
               "mercedes-benz.at", "porsche.at", "porsche.com/de-at", "audi.at",
               "cupraofficial.at", "citroen.at", "hyundai.at", "bydauto.at",
               "nissan.at", "tesla.com/at", "business.renault.at")
OFFICIAL_DE_CH = ("citroen.de", "omodajaecoo-auto.de", "nissan.de", "byd.com")


def classify_url(url: Any) -> str:
    """A official AT maker site/PDF, B official DE/CH maker or ev.guru citing the
    AT list, C ADAC/press, D no url / dealer / marketplace."""
    if not url or str(url).strip().upper() == "NOT_FOUND":
        return "D"
    u = str(url).strip().lower()
    if any(m in u for m in DEALER_MARKERS):
        return "D"
    if "ev.guru/de-at" in u:
        return "B"
    if "ev.guru" in u:          # ev.guru not citing the AT price list -> press/DB
        return "C"
    if any(d in u for d in OFFICIAL_AT):
        return "A"
    if any(d in u for d in OFFICIAL_DE_CH):
        return "B"
    if "adac" in u:
        return "C"
    if any(m in u for m in ("industriemagazin", "automobile.at", "media.stellantis")):
        return "C"
    return "D"


def url_is_offer_page(url: Any) -> bool:
    if not url:
        return False
    u = str(url).strip().lower()
    return ("/angebote" in u or "aktionen" in u or "/d/" in u)


def real_url(url: Any) -> bool:
    """A real http(s) source URL - not '', 'NOT_FOUND', null or a bare word."""
    if not isinstance(url, str):
        return False
    u = url.strip()
    if not u or u.upper() == "NOT_FOUND":
        return False
    return u.lower().startswith(("http://", "https://"))


def is_bare_domain(url: Any) -> bool:
    """https://www.toyota.at (path '' or '/') can never carry a list price."""
    if not real_url(url):
        return False
    try:
        parts = urlsplit(str(url).strip())
    except ValueError:
        return False
    return parts.path in ("", "/") and not parts.query


def list_basis_for_url(basis: str, url: Any) -> str:
    """A bare-domain URL is at most a from price: never keep 'list' for it.

    Shared by pick_price and the addendum path so both apply the same rule.
    """
    if basis == "list" and is_bare_domain(url):
        return "ab"
    return basis


# a source page that names another trim may not settle a price
# (the Macan 4S page quotes the Turbo price in the same research row)
URL_TRIM_TOKENS = ("4s", "turbo", "gts", "gti", "gse", "vz", "amg", "m70", "rs")


def url_names_other_trim(url: Any, cfg: dict[str, Any]) -> str | None:
    """Trim token named by the URL path that the config itself does not carry."""
    if not real_url(url):
        return None
    try:
        path = urlsplit(str(url).strip()).path
    except ValueError:
        return None
    toks = set(re.findall(r"[a-z0-9]+", norm_text(path)))
    blob = norm_text(" ".join([str(cfg.get("trim") or ""),
                              str(cfg.get("variant") or ""),
                              str(cfg.get("config_id") or "")]))
    for token in URL_TRIM_TOKENS:
        if token in toks and not re.search(
                r"(?<![a-z0-9])" + re.escape(token) + r"(?![a-z0-9])", blob):
            return token
    return None


def flag_trim_mismatch(po: dict[str, Any] | None, cfg: dict[str, Any]) -> None:
    """Never settle a price whose source page names a different trim."""
    if not po:
        return
    mismatch = url_names_other_trim(po.get("source_url"), cfg)
    if not mismatch:
        return
    po["needs_research"] = True
    po["note"] = ((str(po.get("note") or "").replace("needs_research=False",
                                                     "needs_research=True"))
                  + f"; source page is the {cfg.get('model')} {mismatch.upper()} page; "
                    "the price is quoted in the same research row")


def strip_invisible(text: str) -> str:
    return "".join(ch for ch in text if ch not in INVISIBLE)


def load_rows() -> list[dict[str, Any]]:
    """Parse every research file: first JSON array, hidden Unicode stripped."""
    rows: list[dict[str, Any]] = []
    for name in RESEARCH_FILES:
        raw = (INPUTS / name).read_text(encoding="utf-8", errors="replace")
        cleaned = strip_invisible(raw)
        start = cleaned.find("[")
        if start < 0:
            raise SystemExit(f"no JSON array in {name}")
        arr, _end = json.JSONDecoder().raw_decode(cleaned[start:])
        part = name.split("_AT_")[1].split(".")[0]           # e.g. GEMINI_1
        for idx, r in enumerate(arr):
            rows.append({"key": f"{part}#{idx}", "file": name,
                         "prefix": part.split("_")[0], "idx": idx, "row": r})
    return rows


def deaccent(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text)
                   if not unicodedata.combining(c))


def norm_text(text: Any) -> str:
    t = deaccent(str(text or "")).lower().replace("\u00df", "ss")
    t = re.sub(r"[^a-z0-9.+\-/ ]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def eur(value: Any) -> float | None:
    """Parse a German/Austrian formatted euro amount ('39.830,00' / '46390')."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip().upper()
    if s in ("", "NOT_FOUND", "NULL", "-"):
        return None
    s = re.sub(r"[^\d.,]", "", s)
    if not s:
        return None
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        frac = s.split(",")[-1]
        if len(frac) in (1, 2):        # 19,5 / 39.830,00-style decimal comma
            s = s.replace(".", "").replace(",", ".")
        else:                           # 39,830 thousands
            s = s.replace(",", "")
    try:
        return float(s)
    except ValueError:
        return None


def tokens_of(text: str) -> dict[str, Any]:
    """kW / kWh / PS / drivetrain tokens of a trim or engine string."""
    t = norm_text(text)
    out: dict[str, Any] = {"kw": [], "kwh": [], "ps": [], "dt": set()}
    for m in re.finditer(r"(\d{2,3}(?:[.,]\d+)?)\s*(?:kw|kilowatt)\b", t):
        v = eur(m.group(1))
        if v and 20 <= v <= 900:
            out["kw"].append(round(v, 1))
    for m in re.finditer(r"([\d.,]+(?:\s*/\s*[\d.,]+)*)\s*kwh", t):
        for part in re.split(r"/", m.group(1)):
            v = eur(part)
            if v and 5 <= v <= 130:
                out["kwh"].append(round(v, 1))
    for m in re.finditer(r"(\d{2,3})\s*ps\b", t):
        v = eur(m.group(1))
        if v and 30 <= v <= 900:
            out["ps"].append(v)
    if re.search(r"\b(quattro|4matic|awd|4x4|4drive|allrad|dual|twin)\b", t):
        out["dt"].add("AWD")
    if re.search(r"\b(heckantrieb|heck|rwd|hinterrad)\b", t):
        out["dt"].add("RWD")
    if re.search(r"\b(frontantrieb|fwd|vorderrad)\b", t):
        out["dt"].add("FWD")
    rng = set(re.findall(r"(standard|urban|extended|komfort|long|comfort)\s*-?\s*range", t))
    out["ranges"] = {"long" if x in ("extended", "long") else
                     "comfort" if x in ("komfort", "comfort") else x for x in rng}
    out["kw"] = list(dict.fromkeys(out["kw"]))
    out["kwh"] = list(dict.fromkeys(out["kwh"]))
    out["ps"] = list(dict.fromkeys(out["ps"]))
    out["multi"] = (bool(re.search(r"\d\s*/\s*\d", t)) or len(out["kw"]) > 1
                    or len(out["kwh"]) > 1 or len(out["ps"]) > 1)
    return out


TRIM_STOP = {"elektro", "elektrisch", "elektrische", "bev", "automatik", "getriebe",
             "automatikgetriebe", "kwh", "kw", "ps", "heckantrieb", "heck", "front",
             "frontantrieb", "allrad", "quattro", "netto", "brutto", "nutzbar",
             "batterie", "elektromotor", "motor", "elektromotoren", "und", "oder",
             "mit", "lang", "standard", "range", "extended", "long", "comfort",
             "urban", "komfort", "my26", "my27", "new", "neuer", "der", "die",
             "electric", "ev", "the"}


def trim_words(text: str) -> set[str]:
    """Significant trim words of a research trim string ('YOU / PLUS / MAX')."""
    words: set[str] = set()
    for part in re.split(r"[/,;]|\band\b", norm_text(text)):
        for w in part.split():
            if len(w) < 3 or w in TRIM_STOP or re.fullmatch(r"\d+", w):
                continue
            if re.search(r"\d", w) and not re.fullmatch(r"[a-z]*-?\d+[a-z]*", w):
                continue          # 1-gang-automatik, my27.2, 108,9 ... not trim words
            if w.startswith("my"):
                continue
            words.add(w)
    return words


def is_lumped(trim: str) -> bool:
    t = norm_text(trim)
    t = re.sub(r"\d+(?:[.,]\d+)?\s*/\s*\d+(?:[.,]\d+)?", " ", t)   # 58/61
    t = re.sub(r"[a-z]{1,4}\s*/\s*\d+", " ", t)                     # kW/190
    return bool(re.search(r"[/,;]|\bvarious\b|\betc\b", t))


# --------------------------------------------------------------- model mapping
# research model string -> canonical model key per make (after norm_text).
MODEL_REWRITE: dict[str, list[tuple[str, str]]] = {
    "citroen": [("c3 / e-c3", "c3"), ("e-c3", "c3"), ("c3", "c3"),
                ("c3 aircross", "c3 aircross"), ("c4 / e-c4", "c4"), ("e-c4", "c4"),
                ("c5 aircross", "c5 aircross"), ("berlingo", "berlingo"),
                ("e-berlingo", "berlingo")],
    "peugeot": [("e-208", "208"), ("e-2008", "2008"), ("e-3008", "3008"),
                ("e-308", "308"), ("e-5008", "5008"), ("e-308 sw", "308 sw"),
                ("e-408", "408"),
                ("208 / e-208", "208"), ("2008 / e-2008", "2008"),
                ("3008 / e-3008", "3008"), ("308 / e-308", "308"),
                ("5008 / e-5008", "5008")],
    "opel": [("corsa electric", "corsa"), ("mokka electric", "mokka"),
             ("astra", "astra"), ("corsa", "corsa"), ("frontera", "frontera"),
             ("grandland", "grandland"), ("mokka", "mokka")],
    "ford": [("capri (ev)", "capri"), ("capri", "capri"), ("explorer ev", "explorer"),
             ("explorer", "explorer"),
             ("e-tourneo courier (v769, m1 passenger)", "e-tourneo courier"),
             ("e-tourneo courier", "e-tourneo courier"),
             ("e-tourneo custom (v710, m1 passenger up to 9 seats)", "e-tourneo custom"),
             ("e-tourneo custom", "e-tourneo custom"),
             ("puma gen-e (bx726)", "puma gen-e"), ("puma gen-e", "puma gen-e")],
    "volkswagen": [("id. polo", "id polo"), ("id.3", "id3"), ("id.4", "id4"),
                   ("id.7", "id7"), ("e-transporter", "e-transporter"),
                   ("polo", "polo")],
    "audi": [("q4 e-tron", "q4 e-tron"), ("q6 e-tron", "q6 e-tron"),
             ("e-tron gt", "e-tron gt")],
    "bmw": [("i4", "i4"), ("ix", "ix")],
    "porsche": [("macan electric", "macan"), ("cayenne electric", "cayenne"),
                ("macan", "macan"), ("cayenne", "cayenne"), ("taycan", "taycan")],
    "cupra": [("born", "born"), ("tavascan", "tavascan")],
    "skoda": [("enyaq coupe", "enyaq coupe"), ("enyaq", "enyaq"),
               ("elroq", "elroq"), ("citigo-e iv", "citigo-e iv"), ("rs", "rs")],
    "mercedes-benz": [("cla (elektrisch)", "cla"), ("cla elektrisch", "cla"),
                      ("eqe limousine", "eqe"), ("eqs limousine", "eqs"),
                      ("gla elektrisch", "gla"),
                      ("glb electric (200 / 250+ / 350 4matic, replaces eqb)", "glb"),
                      ("glc electric (250 / 300 4matic / 400 4matic)", "glc"),
                      ("glc elektrisch", "glc"), ("g-class", "g-class"),
                      ("v-class", "v-class"), ("citan", "citan"),
                      ("sprinter", "sprinter")],
    "hyundai": [("inster", "inster"), ("ioniq 5", "ioniq 5"), ("kona", "kona")],
    "kia": [("ev6", "ev6"), ("niro", "niro")],
    "volvo": [("ex30", "ex30"), ("ex40", "ex40")],
    "xpeng": [("g9 first generation (pre-facelift)", "g9"), ("g9l", "g9l"),
               ("g9", "g9"), ("p7", "p7")],
    "jeep": [("avenger", "avenger"), ("compass", "compass")],
    "tesla": [("model 3", "model 3"), ("model s", "model s"),
               ("model x", "model x"), ("model y", "model y")],
    "toyota": [("proace", "proace")],
    "mg": [("im5", "im5")],
    "nissan": [("leaf", "leaf")],
    "byd": [("seal", "seal")],
    "omoda": [("5 ev", "5 ev")],
    "renault": [("kangoo", "kangoo")],
}

MAKE_FIX = {"skoda": "Skoda", "koda": "Skoda"}

# config model keys that share one research family (the row names the short model)
FAMILY_MERGE = {
    "cla 200 elektrisch": "cla", "cla 250 elektrisch": "cla",
    "cla 350 4matic elektrisch": "cla", "cla elektrisch": "cla",
    "cla 200 elektrisch mma 800v": "cla", "cla 250 elektrisch mma 800v": "cla",
    "cla 350 4matic elektrisch mma 800v": "cla",
    "glc electric 250 300 4matic 400 4matic": "glc", "glc elektrisch": "glc",
    "gla elektrisch": "gla", "enyaq coupe": "enyaq",
}


def make_key(raw: Any) -> str:
    t = norm_text(raw).strip()
    t = re.sub(r"^koda\b", "skoda", t)      # mojibake of 'Skoda'
    return {"skoda": "Skoda", "mercedes-benz": "Mercedes-Benz", "citroen": "Citroen",
            "ford": "Ford", "opel": "Opel", "tesla": "Tesla", "porsche": "Porsche",
            "volkswagen": "Volkswagen", "audi": "Audi", "cupra": "Cupra",
            "bmw": "BMW", "volvo": "Volvo", "xpeng": "XPeng", "hyundai": "Hyundai",
            "kia": "Kia", "toyota": "Toyota", "mg": "MG", "nissan": "Nissan",
            "byd": "BYD", "omoda": "OMODA", "renault": "Renault", "jeep": "Jeep",
            "peugeot": "Peugeot"}.get(t, str(raw or "").strip())


def model_key(make: str, raw: Any) -> str:
    """Canonical model key of a research model string (one part)."""
    t = norm_text(raw)
    t = re.sub(r"\(.*?\)", " ", t)          # drop parenthesised qualifiers
    t = re.sub(r"\s+", " ", t).strip(" -")
    rules = MODEL_REWRITE.get(make_key(make).lower(), [])
    # longest rule first so 'c3 aircross' wins over 'c3'
    for pat, key in sorted(rules, key=lambda p: -len(p[0])):
        if t == pat or t.startswith(pat + " "):
            return key
    return t


# --------------------------------------------------------------- config corpus
GROSS_BASIS_SET = {"uvp_gross", "uvp_incl_mwst", "oem_list_price_brutto_eur",
                   "canonical_list_price"}
PROMO_MARKERS = ("superseded", "promo", "observed", "netto", "net_", "leasing",
                 "lager", "dealer")


def list_price_basis(basis: Any) -> str | None:
    """Gateway semantics (shadow_pack.list_price_basis)."""
    if not basis:
        return None
    b = str(basis).strip()
    lb = b.lower()
    if b in GROSS_BASIS_SET:
        return b
    if any(t in lb for t in PROMO_MARKERS):
        return None
    if lb in ("ab", "starting_from") or lb.startswith("ab "):
        return "from_price"
    if lb == "list" or any(t in lb for t in ("uvp", "upe", "richtpreis",
                                             "listenpreis", "list_price",
                                             "listprice", "kaufpreis")):
        return b
    return None


def at_price_state(row: dict[str, Any]) -> str | None:
    """'list' / 'ab' when the config already has a promotable AT observation."""
    best: str | None = None
    for o in row.get("market_observations") or []:
        if o.get("market") != "AT":
            continue
        if str(o.get("price_basis") or "").startswith("superseded"):
            continue
        if o.get("kind") == "historical" or o.get("price_basis") == "historical_list_price":
            continue
        t = list_price_basis(o.get("price_basis"))
        if t and t != "from_price":
            return "list"
        if t == "from_price" and best is None:
            best = "ab"
    return best


def load_corpus() -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    """Current inventory rows of the 224 gap configs, keyed by config_id."""
    gaps = json.loads(strip_invisible(GAPS_PATH.read_text(encoding="utf-8")))
    inv = json.loads(INVENTORY_PATH.read_text(encoding="utf-8"))
    by_id = {c["config_id"]: c for c in inv["configurations"]}
    corpus: dict[str, dict[str, Any]] = {}
    for g in gaps:
        row = by_id.get(g["config_id"])
        if row is None:
            raise SystemExit("gap config not in inventory: " + g["config_id"])
        specs = row.get("specs") or {}
        bat = specs.get("battery_usable_kwh")
        if bat is None:
            bat = specs.get("battery_gross_kwh")
        if bat is None:
            bat = specs.get("battery_unspecified_kwh")
        gap_missing = {FIELD_OF_GAP[m] for m in g["missing"] if m in FIELD_OF_GAP}
        corpus[g["config_id"]] = {
            "config_id": g["config_id"], "make": row.get("make"),
            "make_l": norm_text(row.get("make")), "model": row.get("model"),
            "model_l": norm_text(row.get("model")), "variant": row.get("variant") or "",
            "trim": row.get("trim"), "drivetrain": row.get("drivetrain"),
            "kw": specs.get("electric_peak_power_kw"), "kwh": bat,
            # the five gap fields are authoritative by the gap list, so the digest is
            # reproducible against an already-integrated inventory as well; the bonus
            # fields (battery, range) stay live-inventory checks
            "have": {"W": "W" not in gap_missing,
                     "G": "G" not in gap_missing,
                     "C": "C" not in gap_missing,
                     "K": "K" not in gap_missing,
                     "battery": bat is not None,
                     "range": specs.get("wltp_range_km") is not None,
                     "P": "P" not in gap_missing},
            "row": row, "gap": g,
            "model_key": model_key(row.get("make"), row.get("model")),
            "match_key": FAMILY_MERGE.get(
                model_key(row.get("make"), row.get("model")),
                model_key(row.get("make"), row.get("model"))),
        }
    return corpus, gaps


FIELD_OF_GAP = {"own weight (statutory)": "W", "maximum permissible mass": "G",
                "WLTP consumption": "C", "gross price": "P", "continuous power": "K"}
SPEC_OF_FIELD = {"W": "at_own_weight_kg", "G": "gross_vehicle_weight_kg",
                 "C": "wltp_consumption_kwh_100km", "K": "electric_continuous_power_kw"}


# ------------------------------------------------- per-row value extraction
# research values fields -> internal candidate kinds
VALUE_MAP = {
    "at_eigengewicht_kg": "eigen", "eu_running_order_mass_kg": "eu_mass",
    "gross_vehicle_weight_kg": "gvw", "wltp_consumption": "wltp",
    "wltp_range_km": "range", "continuous_power_kw": "cont",
    "peak_power_kw": "peak", "battery_usable_kwh": "battery",
    "price_gross_eur": "price", "price_net_eur": "price_net",
}

# targeted exclusions: research values that are internally inconsistent or belong
# to another vehicle; recorded as contradictions instead of being applied.
VALUE_EXCLUSIONS = {
    ("GEMINI_1", 1): ["wltp", "range"],   # C3 row mixes Urban-Range hardware with
    # ICE-style range numbers (441-456 km) - cross-contaminated, not BEV data
}

# rows excluded entirely (wrong vehicle generation etc.) - recorded, never applied
ROW_EXCLUSIONS = {
    ("QWEN_3", 4): "Qwen describes the previous 40 kWh Leaf generation, not the "
                   "MY2026 Engage+ 75 kWh (battery 40 vs 75 kWh)",
}

# hard price rejections from the work order
HARD_PRICE_REJECT = {
    ("DEEPSEEK_3", 9): "VW ID.3 Neo 28.990 is a Richtpreis after bonuses (Angebote page)",
    ("DEEPSEEK_3", 10): "VW ID.7 46.990 is a Richtpreis after bonuses (Angebote page)",
    ("DEEPSEEK_3", 4): "Opel Combo price list PDF - the price is the Combo Electric base, not the Corsa",
}


def value_date(v: dict[str, Any], row: dict[str, Any]) -> str | None:
    d = v.get("date")
    if isinstance(d, str) and re.fullmatch(r"\d{4}-\d{2}", d):
        return d
    blob = " ".join(str(v.get(k) or "") for k in ("quote", "label"))
    blob += " " + str(row.get("notes") or "")
    m = re.search(r"[Gg]ueltig ab:?\s*(\d{2})\.(\d{2})\.(\d{4})", deaccent(blob))
    if m:
        return f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
    m = re.search(r"Preisstand:?\s*(\d{2})/(\d{4})", deaccent(blob))
    if m:
        return f"{m.group(2)}-{m.group(1)}"
    return None


def extract_candidates(entry: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """Candidate values of one research row, keyed by internal kind.
    Each candidate: value, cls, url, date, quote, label, row_key, exact(bool).
    Price candidates from the notes are added by the note parsers below."""
    row = entry["row"]
    out: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    part = entry["file"].split("_AT_")[1].split(".")[0]
    excl = set(VALUE_EXCLUSIONS.get((part, entry["idx"]), []))
    for f, v in (row.get("values") or {}).items():
        kind = VALUE_MAP.get(f)
        if kind is None or not isinstance(v, dict):
            continue
        if kind in excl:
            continue
        val = v.get("value")
        if val in (None, "NOT_FOUND", "", "-"):
            continue
        url = v.get("url")
        cls = classify_url(url)
        cand = {"value": val, "cls": cls, "url": (url if isinstance(url, str) else None),
                "date": value_date(v, row), "quote": v.get("quote"),
                "label": v.get("label"), "row_key": entry["key"], "exact": True,
                "bare_domain": is_bare_domain(url)}
        if kind == "price":
            cand["row_text"] = norm_text(
                str(row.get("trim") or "") + " " + str(row.get("engine") or "") + " "
                + str(row.get("model") or "") + " " + str(row.get("notes") or ""))
            cand["line_text"] = norm_text(
                str(v.get("quote") or "") + " " + str(v.get("label") or "") + " "
                + ("" if is_lumped(str(row.get("trim") or ""))
                   else str(row.get("trim") or "")))
        if isinstance(val, (int, float)):
            cand["value"] = float(val)
        out[kind].append(cand)
    out["_notes_prices"] = note_values(entry)["price"]
    return out


def _price_cand(value: float, entry: dict[str, Any], url: str | None, quote: str,
                trim: str | None = None, kw: float | None = None,
                kwh: float | None = None, exact: bool = False) -> dict[str, Any]:
    row = entry["row"]
    cls = classify_url(url)
    return {"value": float(value), "cls": cls, "url": url, "quote": quote,
            "label": None, "date": value_date({}, row), "row_key": entry["key"],
            "trim": trim, "kw": kw, "kwh": kwh, "exact": exact,
            "bare_domain": is_bare_domain(url),
            "row_text": norm_text(str(row.get("trim") or "") + " "
                                  + str(row.get("engine") or "") + " "
                                  + str(row.get("model") or "") + " "
                                  + str(row.get("notes") or "")),
            # what the price itself names: a lumped trim list names no single line
            "line_text": norm_text(str(quote) + " " + str(trim or "") + " "
                                   + ("" if is_lumped(str(row.get("trim") or ""))
                                      else str(row.get("trim") or "")))}


def _eur_in(text: str, pattern: str) -> float | None:
    m = re.search(pattern, text)
    if not m:
        return None
    return eur(m.group(1))


def note_values(entry: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """Row-specific values that only exist in the notes/quote text (per-trim prices,
    per-engine WLTP). Candidates carry trim/kw/kwh ties so the matcher binds them to
    the right config."""
    out: dict[str, list[dict[str, Any]]] = {"price": [], "wltp": [], "battery": [],
                                            "range": []}
    row = entry["row"]
    notes = str(row.get("notes") or "")
    vals = row.get("values") or {}
    quote_of = lambda f: str((vals.get(f) or {}).get("quote") or "")  # noqa: E731
    url_of = lambda f: (vals.get(f) or {}).get("url")  # noqa: E731
    part = entry["file"].split("_AT_")[1].split(".")[0]
    key = (part, entry["idx"])
    url_price = url_of("price_gross_eur")

    # generic per-trim price pattern: '<Trim> <NN> kW - <NN> kWh (ab € X)'
    for m in re.finditer(
            r"([A-Za-z\u00c0-\u017f ]{2,20}?)\s+(\d{2,3})\s*kW\s*-\s*([\d.,]+)\s*kWh\s*"
            r"\((?:ab\s*)?\u20ac\s*([\d.,]+)", notes):
        trim, kw, kwh, price = (m.group(1).strip().split()[-1], eur(m.group(2)),
                                eur(m.group(3)), eur(m.group(4)))
        if price:
            out["price"].append(_price_cand(price, entry, url_price, m.group(0),
                                            trim=trim, kw=kw, kwh=kwh))

    if key == ("GEMINI_1", 1):
        # the C3 battery value (29.3 kWh netto) belongs to the Urban-Range only
        out["battery"].append({"value": 29.3, "cls": "B",
                               "url": url_of("battery_usable_kwh"),
                               "quote": "Batteriekapazitaet netto (brutto) 29,3 (30,3) - Urban-Range",
                               "label": None, "date": value_date({}, row),
                               "row_key": entry["key"], "kwh": 29.3})

    if key == ("GEMINI_1", 0):
        # Berlingo price list rows: PLUS/MAX in length M, XL variants
        for trim, price in (("PLUS", 39830.0), ("MAX", 42180.0),
                            ("PLUS XL", 40830.0), ("MAX XL", 43180.0)):
            out["price"].append(_price_cand(price, entry, url_price,
                                            f"{trim} {price:,.0f}", trim=trim, kw=100.0))

    if key == ("GEMINI_1", 3):
        # C4 Produktblatt rows per engine: 136PS 36.865 / 156PS 39.265 + 40.265
        out["price"].append(_price_cand(36865.0, entry, url_price,
                                        "Elektro 136PS at 36.865 (Produktblatt)", kw=100.0))
        for p in (39265.0, 40265.0):
            out["price"].append(_price_cand(p, entry, url_price,
                                            f"Elektro 156PS at {p:,.0f} (Produktblatt)", kw=115.0))

    if key == ("GEMINI_1", 9):
        # Jeep Compass compass-my26 list: 96 kWh 170 kW FWD (17,8-19,1, 50.800/54.300),
        # 96 kWh 276 kW AWD (53.800/57.300)
        out["wltp"].append({"value": [17.8, 19.1], "cls": "A",
                            "url": url_of("price_gross_eur"),
                            "quote": "96 kWh 170 kW FWD 17,8-19,1 kWh/100km",
                            "label": None, "date": value_date({}, row),
                            "row_key": entry["key"], "kw": 170.0, "kwh": 96.0})
        for p in (50800.0, 54300.0):
            out["price"].append(_price_cand(p, entry, url_price,
                                            f"96 kWh 170 kW FWD {p:,.0f}", kw=170.0, kwh=96.0))
        for p in (53800.0, 57300.0):
            out["price"].append(_price_cand(p, entry, url_price,
                                            f"96 kWh 276 kW AWD {p:,.0f}", kw=276.0, kwh=96.0))

    if key == ("GEMINI_2", 5):
        # Audi Q4 price list: per-engine ab prices in the quote; model ab prices on
        # the audi.at model page (SUV / Sportback)
        q = quote_of("price_gross_eur")
        for m in re.finditer(r"(\d{3})\s*kW(?:\s*\(\d+\s*PS\))?.{0,40}?ab\s*\u20ac\s*([\d.,]+)", q):
            kw, price = eur(m.group(1)), eur(m.group(2))
            if kw and price:
                out["price"].append(_price_cand(price, entry, url_of("price_gross_eur"),
                                                m.group(0), kw=kw))
        qp = quote_of("peak_power_kw")
        m = re.search(r"Q4 SUV e-tron\.\s*ab\s*\u20ac\s*([\d.,]+).*?"
                      r"Q4 Sportback e-tron\.\s*ab\s*\u20ac\s*([\d.,]+)", qp)
        if m:
            c_suv = _price_cand(eur(m.group(1)), entry, url_of("peak_power_kw"),
                                "Q4 SUV e-tron ab " + m.group(1), trim=None)
            c_suv["model_ab"] = True
            out["price"].append(c_suv)
            c_spb = _price_cand(eur(m.group(2)), entry, url_of("peak_power_kw"),
                                "Q4 Sportback e-tron ab " + m.group(2), trim="Sportback")
            c_spb["model_ab"] = True
            out["price"].append(c_spb)

    if key == ("GEMINI_2", 5):
        # Audi Q4 price list: per-engine consumption/range rows in the quote
        q = quote_of("wltp_consumption")
        for m in re.finditer(r"(\d{3})\s*kW.{0,170}?([\d.,]+)\s*-\s*([\d.,]+)\s*kWh/100km", q):
            kw, lo, hi = eur(m.group(1)), eur(m.group(2)), eur(m.group(3))
            if kw and lo and hi:
                out["wltp"].append({"value": [lo, hi], "cls": "A",
                                    "url": url_of("wltp_consumption"), "quote": m.group(0),
                                    "label": None, "date": value_date({}, row),
                                    "row_key": entry["key"], "kw": kw})
        qr = quote_of("wltp_range_km")
        for m in re.finditer(r"(\d{3})\s*kW.{0,170}?([\d.,]+)\s*-\s*([\d.,]+)\s*km", qr):
            kw, lo, hi = eur(m.group(1)), eur(m.group(2)), eur(m.group(3))
            if kw and lo and hi:
                out["range"].append({"value": [lo, hi], "cls": "A",
                                     "url": url_of("wltp_range_km"), "quote": m.group(0),
                                     "label": None, "date": value_date({}, row),
                                     "row_key": entry["key"], "kw": kw})

    if key == ("GEMINI_2", 6):
        # Audi Q6 price list: per-engine consumption/range rows in the quote
        q = quote_of("wltp_consumption")
        for m in re.finditer(r"(\d{3})\s*kW.{0,170}?([\d.,]+)\s*-\s*([\d.,]+)\s*kWh/100km", q):
            kw, lo, hi = eur(m.group(1)), eur(m.group(2)), eur(m.group(3))
            if kw and lo and hi:
                out["wltp"].append({"value": [lo, hi], "cls": "A",
                                    "url": url_of("wltp_consumption"), "quote": m.group(0),
                                    "label": None, "date": value_date({}, row),
                                    "row_key": entry["key"], "kw": kw})
        qr = quote_of("wltp_range_km")
        for m in re.finditer(r"(\d{3})\s*kW.{0,170}?([\d.,]+)\s*-\s*([\d.,]+)\s*km", qr):
            kw, lo, hi = eur(m.group(1)), eur(m.group(2)), eur(m.group(3))
            if kw and lo and hi:
                out["range"].append({"value": [lo, hi], "cls": "A",
                                     "url": url_of("wltp_range_km"), "quote": m.group(0),
                                     "label": None, "date": value_date({}, row),
                                     "row_key": entry["key"], "kw": kw})

    if key == ("GEMINI_2", 8):
        # Porsche AT model pages: Macan 4S Electric 94.856,16 / Turbo Electric 108.873,12
        q = quote_of("price_gross_eur")
        for trim, pat in (("4S", r"Macan 4S Electric\.\s*Elektro\.\s*\u20ac\s*([\d.,]+)"),
                          ("Turbo", r"Macan Turbo Electric\.\s*Elektro\.\s*\u20ac\s*([\d.,]+)")):
            m = re.search(pat, q)
            if m:
                out["price"].append(_price_cand(eur(m.group(1)), entry,
                                                url_of("price_gross_eur"), m.group(0),
                                                trim=trim))

    if key == ("GEMINI_2", 6):
        # Audi Q6 price list: 185 kW -> 59.365, performance -> 66.973, quattro -> 69.963
        q = quote_of("price_gross_eur")
        m185 = re.search(r"185\s*kW.{0,40}?ab\s*\u20ac\s*([\d.,]+)", q)
        if m185:
            out["price"].append(_price_cand(eur(m185.group(1)), entry, url_price,
                                            m185.group(0), kw=185.0))
        mperf = re.search(r"performance.{0,40}?ab\s*\u20ac\s*([\d.,]+)", q)
        if mperf:
            out["price"].append(_price_cand(eur(mperf.group(1)), entry, url_price,
                                            "Q6 e-tron performance ab " + mperf.group(1),
                                            trim="performance", kw=225.0))
        mqua = re.search(r"quattro.{0,40}?ab\s*\u20ac\s*([\d.,]+)", q)
        if mqua:
            out["price"].append(_price_cand(eur(mqua.group(1)), entry, url_price,
                                            "Q6 e-tron quattro ab " + mqua.group(1)
                                            + " (decimals cut in snippet)",
                                            trim="quattro", kw=315.0))

    if key == ("DEEPSEEK_2", 9):
        # Kia EV6: model entry price in the notes
        m = re.search(r"range starts at \u20ac?\s*([\d.,]+)", notes)
        if m:
            out["price"].append(_price_cand(eur(m.group(1)), entry,
                                            "https://industriemagazin.at", m.group(0),
                                            trim=None))

    if key == ("DEEPSEEK_2", 5):
        m = re.search(r"Ultra is listed at \u20ac?\s*([\d.,]+)", notes)
        if m:
            out["price"].append(_price_cand(eur(m.group(1)), entry, url_price,
                                            m.group(0), trim="Ultra"))
    if key == ("DEEPSEEK_2", 6):
        m = re.search(r"Black Edition Plus is \u20ac?\s*([\d.,]+)", notes)
        if m:
            out["price"].append(_price_cand(eur(m.group(1)), entry, url_price,
                                            m.group(0), trim="Black Edition Plus"))

    return out


# ------------------------------------------------------------------- matching
def row_tokens(entry: dict[str, Any]) -> dict[str, Any]:
    row = entry["row"]
    return tokens_of(str(row.get("trim") or "") + " " + str(row.get("engine") or ""))


def row_model_parts(entry: dict[str, Any]) -> list[str]:
    """Split a (possibly multi-model) research model string into model keys."""
    raw = str(entry["row"].get("model") or "")
    parts = re.split(r"\s*/\s*", raw)
    make = make_key(entry["row"].get("make"))
    keys: list[str] = []
    for p in parts:
        k = model_key(make, p)
        if k and k not in keys:
            keys.append(k)
    return keys or [norm_text(raw)]


def dt_ok(row_dt: set[str], cfg_dt: str | None) -> bool:
    if not row_dt or not cfg_dt:
        return True
    return cfg_dt.upper() in row_dt


def kw_ok(row_kws: list[float], row_ps: list[float], cfg_kw: float | None) -> bool:
    if cfg_kw is None or (not row_kws and not row_ps):
        return True          # the row names no power: no constraint
    for v in row_kws:
        if abs(v - cfg_kw) <= max(2.0, 0.02 * cfg_kw):
            return True
    for p in row_ps:
        if abs(p * 0.7355 - cfg_kw) <= max(2.0, 0.02 * cfg_kw):
            return True
    return False


def kwh_ok(row_kwhs: list[float], cand_kwh: float | None, cfg_kwh: float | None,
           cfg_text: str = "") -> bool:
    if cand_kwh is not None and cfg_kwh is not None:
        return abs(cand_kwh - cfg_kwh) <= 1.6
    if not row_kwhs or cfg_kwh is None:
        return True
    for v in row_kwhs:
        if abs(v - cfg_kwh) <= 1.6:
            return True
        badge = re.sub(r"\.0$", "", f"{v:g}") + " kwh"
        if badge in norm_text(cfg_text):     # named battery badge (e.g. '100 kWh')
            return True
    return False


def model_words(cfg: dict[str, Any]) -> set[str]:
    """Words that belong to the model/make naming, never to a trim."""
    words = trim_words(str(cfg["model"] or ""))
    words |= trim_words(str(cfg["make"] or ""))
    if "neo" in norm_text(str(cfg["variant"] or "")) or "neo" in norm_text(str(cfg["model"] or "")):
        words.add("neo")
    return words


def cfg_words_eff(cfg: dict[str, Any]) -> set[str]:
    """Trim-designating words of a config (model/make/boilerplate removed)."""
    words = trim_words(str(cfg["trim"] or "") + " " + str(cfg["variant"] or ""))
    return words - model_words(cfg)


def tied_configs(cands_pool: list[dict[str, Any]], kw: float | None, kwh: float | None,
                 toks: dict[str, Any], entry: dict[str, Any],
                 corpus: dict[str, dict[str, Any]],
                 cand_trim: str | None = None) -> list[dict[str, Any]]:
    """Configs a candidate/row binds to (engine + drivetrain + trim-words rules)."""
    lumped = (is_lumped(str(cand_trim or entry["row"].get("trim") or ""))
              or toks.get("multi", False))
    twords = trim_words(str(cand_trim or entry["row"].get("trim") or ""))
    hits: list[dict[str, Any]] = []
    for c in cands_pool:
        if kw is not None and c["kw"] is not None and abs(kw - c["kw"]) > max(2.0, 0.02 * c["kw"]):
            continue
        if kwh is not None and c["kwh"] is not None and abs(kwh - c["kwh"]) > 1.6:
            continue
        row_kw = [kw] if kw is not None else toks["kw"]
        row_ps = [] if kw is not None else toks["ps"]
        row_kwh = toks["kwh"] if kwh is None else ([] if kwh is not None else toks["kwh"])
        if not kw_ok(row_kw, row_ps, c["kw"]):
            continue
        if not kwh_ok(row_kwh, kwh, c["kwh"], str(c["trim"] or "") + " " + str(c["variant"] or "")):
            continue
        if not lumped and not dt_ok(toks["dt"], c["drivetrain"]):
            continue
        cw = cfg_words_eff(c)
        if not lumped and twords and cw and not (twords & cw):
            continue
        row_badges = set(re.findall(r"(?:e-?|electric\s*)(\d{2,3})\b",
                                    norm_text(str(entry["row"].get("trim") or "") + " "
                                              + str(entry["row"].get("engine") or ""))))
        cfg_badges = set(re.findall(r"(?:e-?|electric\s*)(\d{2,3})\b",
                                    norm_text(str(c["trim"] or "") + " " + str(c["variant"] or ""))))
        if row_badges and cfg_badges and not (row_badges & cfg_badges):
            continue
        hits.append(c)
    # engine-tie restriction (single-engine rows only): when the row names a power/
    # battery that some config of the model carries, configs without that hardware
    # are not described by the row
    if not lumped and kw is None and kwh is None:
        for key, get in (("kw", lambda c: c["kw"]), ("kwh", lambda c: c["kwh"])):
            vals = toks[key] if key == "kw" else toks["kwh"]
            if vals:
                match = [c for c in hits if (lambda v: v is not None and any(
                    abs(x - v) <= (max(2.0, 0.02 * v) if key == "kw" else 1.6) for x in vals))(get(c))]
                if match and len(match) < len(hits):
                    hits = match
    # a non-lumped row whose drivetrain token matches nothing: accept a unique
    # hardware match (the research row may name the wrong drivetrain, e.g. Qwen)
    if not hits and not lumped and (toks["kw"] or toks["kwh"]):
        loose: list[dict[str, Any]] = []
        for c in cands_pool:
            if not kw_ok(toks["kw"], toks["ps"], c["kw"]):
                continue
            if not kwh_ok(toks["kwh"], None, c["kwh"]):
                continue
            loose.append(c)
        if len(loose) == 1:
            hits = loose
    return hits


def match_configs(entry: dict[str, Any], corpus: dict[str, dict[str, Any]],
                  toks: dict[str, Any], cand: dict[str, Any] | None = None,
                  relaxed: bool = False, cand_trim: str | None = None
                  ) -> list[dict[str, Any]]:
    make = make_key(entry["row"].get("make"))
    parts = row_model_parts(entry)
    cands = [c for c in corpus.values() if c["make"] == make]
    model_hit = [c for c in cands if c["match_key"] in parts]
    if not model_hit:
        model_hit = [c for c in cands
                     if any(set(p.split()) & set(norm_text(c["variant"]).split())
                            for p in parts if len(p) > 2)
                     or any(p.replace(" ", "").replace(".", "")
                            in norm_text(c["variant"]).replace(" ", "").replace(".", "")
                            for p in parts if " " not in p and len(p) >= 4)]
    pool = model_hit or cands
    kw = (cand or {}).get("kw")
    kwh = (cand or {}).get("kwh")
    if relaxed:
        return list(pool)      # model-level candidate: every trim of the model
    return tied_configs(pool, kw, kwh, toks, entry, corpus, cand_trim=cand_trim)


# ---------------------------------------------------------------- assembly
FIELD_CAND = {"W": ("eigen", "eu_mass"), "G": ("gvw",), "C": ("wltp",),
              "K": ("cont",), "battery": ("battery",), "range": ("range",)}


def within_2pct(a: float, b: float) -> bool:
    lo = min(abs(a), abs(b))
    return lo > 0 and abs(a - b) / lo <= 0.02


def collapse_range(kind: str, val: Any) -> tuple[float | None, str]:
    """Rule 1: arrays/ranges - WLTP consumption -> upper value, range -> lower.
    Returns (value, note about the range text)."""
    if isinstance(val, (list, tuple)) and len(val) == 2:
        a, b = eur(val[0]), eur(val[1])
        if a is not None and b is not None:
            lo, hi = (a, b) if a <= b else (b, a)
            pick = hi if kind == "wltp" else lo
            return pick, f"range {val[0]}-{val[1]} ({'upper' if kind == 'wltp' else 'lower'} value used)"
    return eur(val), ""


def pick_best(cands: list[dict[str, Any]], kind: str) -> tuple[dict[str, Any] | None, str, list[dict[str, Any]]]:
    """Rule 4: consensus of >=2 sources within 2 % -> secondary; else best class.
    Returns (candidate, confidence, contradicting candidates)."""
    if not cands:
        return None, "", []
    vals = []
    for c in cands:
        v, note = collapse_range(kind, c["value"])
        if v is not None:
            vals.append((v, c, note))
    if not vals:
        return None, "", []
    # consensus: two INDEPENDENT research rows (distinct row_key) within 2 %
    for i in range(len(vals)):
        for j in range(i + 1, len(vals)):
            if not within_2pct(vals[i][0], vals[j][0]):
                continue
            if vals[i][1]["row_key"] == vals[j][1]["row_key"]:
                continue
            pair = (vals[i], vals[j])
            best = min(pair, key=lambda t: (CLASS_RANK[t[1]["cls"]],))
            v, c, note = best[0], best[1], best[2]
            c = dict(c)
            # a settled value needs at least one real http(s) URL among the agreeing rows
            c["consensus"] = True
            c["pair_has_url"] = any(real_url(x[1].get("url")) for x in pair)
            c["has_url"] = real_url(c.get("url"))
            if note:
                c["quote"] = (str(c.get("quote") or "") + " | " + note).strip(" |")
            return c, "secondary", []
    # no consensus: best class wins (earlier file breaks class ties)
    vals.sort(key=lambda t: (CLASS_RANK[t[1]["cls"]], t[1]["row_key"]))
    v, c, note = vals[0]
    c = dict(c)
    c["has_url"] = real_url(c.get("url"))
    if note:
        c["quote"] = (str(c.get("quote") or "") + " | " + note).strip(" |")
    conflicts = [{"value": vv, "cls": cc["cls"], "row_key": cc["row_key"], "url": cc.get("url")}
                 for vv, cc, _ in vals[1:]]
    return c, ("secondary-official" if c["cls"] == "A" else "secondary"), conflicts


def own_weight_from(cands: dict[str, list[dict[str, Any]]]) -> tuple[dict[str, Any] | None, str, list[dict[str, Any]]]:
    """Rule 4 + R-INT-030: Eigengewicht as is; EU running-order mass - 75."""
    eig = pick_best(cands.get("eigen", []), "eigen")[0]
    if eig is not None:
        v, _ = collapse_range("eigen", eig["value"])
        if v is not None:
            c = dict(eig)
            c["value"] = v
            c["derived"] = None
            return c, "secondary-official" if eig["cls"] == "A" else "secondary", []
    eu = pick_best(cands.get("eu_mass", []), "eu_mass")[0]
    if eu is not None:
        v, _ = collapse_range("eu_mass", eu["value"])
        if v is not None:
            c = dict(eu)
            c["value"] = round(v - 75.0, 1)
            c["derived"] = f"eu_running_order_minus_75 ({v:g} kg incl. 75 kg driver)"
            return c, "derived", []
    return None, "", []


# row-own prices that are really the model "ab" price (not the exact trim price)
PRICE_IS_MODEL_AB = {
    ("GEMINI_2", 3), ("GEMINI_2", 4), ("GEMINI_2", 5), ("GEMINI_2", 6),
    ("GEMINI_3", 25),
    ("DEEPSEEK_2", 4), ("DEEPSEEK_2", 5), ("DEEPSEEK_2", 6), ("DEEPSEEK_2", 10),
    ("DEEPSEEK_2", 12), ("DEEPSEEK_2", 9),
    ("DEEPSEEK_3", 0), ("DEEPSEEK_3", 2), ("DEEPSEEK_3", 5), ("DEEPSEEK_3", 7),
    ("DEEPSEEK_3", 8), ("DEEPSEEK_3", 12),
    ("QWEN_3", 8),
}
# rows whose price belongs to a trim the ledger does not carry (report only)
PRICE_BLOCKED_ROWS = {
    ("GEMINI_3", 18): "Ford Puma Gen-E Top Edition is not a configuration in the ledger",
}

# explicit per-row price bindings where the automatic tie is ambiguous
PRICE_EXPLICIT = {
    ("DEEPSEEK_2", 11): {"configs": ["toyota.proace.electric-50-kwh-100-kw-136-ps-bev-1-gang-reduktionsgetriebe-fwd.bev",
                                     "toyota.proace.electric-75-kwh-100-kw-136-ps-bev-1-gang-reduktionsgetriebe-fwd.bev"],
                         "basis": "list", "reason": "toyota.at: Proace Electric 50 and 75 kWh at the same list price"},
    ("DEEPSEEK_2", 12): {"configs": ["mg.im5.100-kwh-premium.rwd.bev",
                                     "mg.im5.100-kwh-premium-awd.bev"],
                         "basis": "ab", "reason": "MG IM5 exists; automobile.at ab 53.990 (class C, work-order known fact)"},
}
FAMILY_ALIAS = {"id polo": "polo"}

REJECT_MARKER = re.compile(r"aktionspreis|\baktion\b|\brichtpreis\b|nach bonus", re.I)
LIST_MARKER = re.compile(r"listenpreis|uvp\b|unverbindliche preisempfehlung", re.I)


def reject_reason(entry: dict[str, Any], cand: dict[str, Any]) -> str | None:
    """Rule 2/3 price rejections; None when the price is acceptable."""
    part = entry["file"].split("_AT_")[1].split(".")[0]
    hard = HARD_PRICE_REJECT.get((part, entry["idx"]))
    if hard:
        return hard
    url = str(cand.get("url") or "")
    quote = str(cand.get("quote") or "")
    both = quote + " " + str(cand.get("label") or "")
    if cand["cls"] == "D":
        return "class D source (dealer/marketplace/no url) - not a list price"
    if LIST_MARKER.search(deaccent(both)):
        return None          # the source itself names a list price (UVP/Listenpreis)
    if "ev.guru/de-de" in url.lower():
        return "DE list price (ev.guru/de-de), not an Austrian gross price"
    if url_is_offer_page(url):
        return "offer/action page (Angebote/Aktionen) without a list-price label"
    if REJECT_MARKER.search(deaccent(quote)):
        return "Aktion/Angebot/Richtpreis-after-bonus/financing price"
    trim = str(cand.get("trim") or "")
    if "higher trim row" in norm_text(trim):
        return "Gemini Higher Trim Row without a matchable trim name"
    return None


def build() -> dict[str, Any]:
    corpus, gaps = load_corpus()
    rows = load_rows()
    tech: dict[str, dict[str, list[dict[str, Any]]]] = {
        cid: collections.defaultdict(list) for cid in corpus}
    price_cands: dict[str, list[dict[str, Any]]] = {cid: [] for cid in corpus}
    rejected: list[dict[str, Any]] = []
    contradictions: list[dict[str, Any]] = []
    unmatched: list[dict[str, Any]] = []
    mapped_rows: dict[str, set[str]] = {cid: set() for cid in corpus}

    def bind(kind: str, cand: dict[str, Any], cfg: dict[str, Any], entry: dict[str, Any]) -> None:
        if kind in ("eigen", "eu_mass", "gvw", "wltp", "cont", "battery", "range"):
            v, note = collapse_range(kind, cand["value"])
            if v is None:
                return
            c = dict(cand)
            c["value"] = v
            if note:
                c["quote"] = (str(c.get("quote") or "") + " | " + note).strip(" |")
            tech[cfg["config_id"]][kind].append(c)
            mapped_rows[cfg["config_id"]].add(entry["key"])

    part0 = lambda e: e["file"].split("_AT_")[1].split(".")[0]  # noqa: E731
    for entry in rows:
        row = entry["row"]
        if (part0(entry), entry["idx"]) in ROW_EXCLUSIONS:
            contradictions.append({"row_key": entry["key"], "note":
                                   "row excluded: " + ROW_EXCLUSIONS[(part0(entry), entry["idx"])]})
            continue
        toks = row_tokens(entry)
        cands = extract_candidates(entry)
        nv_early = note_values(entry)
        note_bound: set[tuple[str, str]] = set()
        hits = match_configs(entry, corpus, toks)
        for ncand in nv_early.get("wltp", []):
            for cfg in match_configs(entry, corpus, toks,
                                     cand={"kw": ncand.get("kw"), "kwh": ncand.get("kwh")}):
                note_bound.add((cfg["config_id"], "wltp"))
        for ncand in nv_early.get("range", []):
            for cfg in match_configs(entry, corpus, toks,
                                     cand={"kw": ncand.get("kw"), "kwh": ncand.get("kwh")}):
                note_bound.add((cfg["config_id"], "range"))
        for cfg in hits:
            for kind in ("eigen", "eu_mass", "gvw", "wltp", "cont", "battery", "range"):
                if (cfg["config_id"], kind) in note_bound:
                    continue          # the per-engine note value replaces the model-wide one
                for cand in cands.get(kind, []):
                    bind(kind, cand, cfg, entry)
        # note-parsed prices carry their own trim/kW/kWh ties
        for ncand in cands.get("_notes_prices", []):
            model_level = ncand.get("trim") is None and ncand.get("kw") is None \
                and ncand.get("kwh") is None
            ncfgs = match_configs(entry, corpus, toks, cand={"kw": ncand.get("kw"), "kwh": ncand.get("kwh")},
                                  relaxed=model_level, cand_trim=ncand.get("trim"))
            if ncand.get("trim"):
                tr = str(ncand["trim"]).strip()
                tw = trim_words(tr)
                if tw:
                    ncfgs = [c for c in ncfgs
                             if not cfg_words_eff(c) or (tw & cfg_words_eff(c))]
                else:
                    # short trim codes (4S, VZ, ...): raw substring match
                    ncfgs = [c for c in ncfgs
                             if tr.upper() in (str(c["trim"] or "") + " " + str(c["variant"] or "")).upper()]
            for cfg in ncfgs:
                c2 = dict(ncand)
                if model_level:
                    c2["model_ab"] = True
                if ncand.get("trim"):
                    tw2 = trim_words(ncand["trim"]) - model_words(cfg)
                    c2["exact"] = bool(not tw2 or (tw2 & cfg_words_eff(cfg)))
                price_cands[cfg["config_id"]].append(c2)
                mapped_rows[cfg["config_id"]].add(entry["key"])
            if not ncfgs and ncand.get("value") is not None:
                unmatched.append({"row_key": entry["key"], "kind": "note-price",
                                  "value": ncand.get("value"), "trim": ncand.get("trim"),
                                  "reason": "no config carries this trim/engine row"})
        # note WLTP / battery candidates (more specific than the row-own values)
        nv = nv_early
        for ncand in nv.get("wltp", []):
            for cfg in match_configs(entry, corpus, toks,
                                     cand={"kw": ncand.get("kw"), "kwh": ncand.get("kwh")}):
                bind("wltp", ncand, cfg, entry)
                note_bound.add((cfg["config_id"], "wltp"))
        for ncand in nv.get("range", []):
            for cfg in match_configs(entry, corpus, toks,
                                     cand={"kw": ncand.get("kw"), "kwh": ncand.get("kwh")}):
                bind("range", ncand, cfg, entry)
                note_bound.add((cfg["config_id"], "range"))
        for ncand in nv.get("battery", []):
            for cfg in match_configs(entry, corpus, toks,
                                     cand={"kw": ncand.get("kw"), "kwh": ncand.get("kwh")}):
                bind("battery", ncand, cfg, entry)
        # row-own price
        part = part0(entry)
        explicit = PRICE_EXPLICIT.get((part, entry["idx"]))
        model_ab_row = (part, entry["idx"]) in PRICE_IS_MODEL_AB
        prim_toks = tokens_of(str(row.get("trim") or "").split("/")[0] + " "
                              + str(row.get("engine") or "").split("/")[0])
        prim_kw = prim_toks["kw"] or None
        prim_kw = prim_kw[0] if prim_kw else None
        if prim_kw is None and prim_toks["ps"]:
            prim_kw = round(prim_toks["ps"][0] * 0.7355, 1)
        prim_kwh = prim_toks["kwh"] or None
        prim_kwh = prim_kwh[0] if prim_kwh else None
        if (part, entry["idx"]) in PRICE_BLOCKED_ROWS:
            rejected.append({"row_key": entry["key"],
                             "value": (cands.get("price") or [{}])[0].get("value"),
                             "url": None, "reason": PRICE_BLOCKED_ROWS[(part, entry["idx"])]})
            cands["price"] = []
        for pc in cands.get("price", []):
            if "higher trim row" in norm_text(str(row.get("trim") or "")):
                rejected.append({"row_key": entry["key"], "value": pc["value"],
                                 "url": pc.get("url"),
                                 "reason": "Gemini Higher Trim Row without a matchable trim name"})
                continue
            reason = reject_reason(entry, pc)
            if reason:
                rejected.append({"row_key": entry["key"], "value": pc["value"],
                                 "url": pc.get("url"), "reason": reason})
                continue
            pc = dict(pc)
            pc["model_ab"] = model_ab_row
            if not model_ab_row:
                pc["kw"] = pc.get("kw") if pc.get("kw") is not None else prim_kw
                pc["kwh"] = pc.get("kwh") if pc.get("kwh") is not None else prim_kwh
            if explicit:
                for cid in explicit["configs"]:
                    c = dict(pc)
                    c["exact"] = explicit["basis"] == "list"
                    c["forced_basis"] = explicit["basis"]
                    price_cands[cid].append(c)
                    mapped_rows[cid].add(entry["key"])
                continue
            if model_ab_row:
                bound = match_configs(entry, corpus, toks, relaxed=True)
            elif prim_kw is None and prim_kwh is None:
                bound = hits
            else:
                bound = [c for c in hits
                         if (prim_kw is None or (c["kw"] is not None and abs(prim_kw - c["kw"]) <= max(2.0, 0.02 * c["kw"])))
                         and (prim_kwh is None or (c["kwh"] is not None and abs(prim_kwh - c["kwh"]) <= 1.6))]
            tw = trim_words(str(row.get("trim") or ""))
            lumped = is_lumped(str(row.get("trim") or "")) or toks.get("multi", False)
            for cfg in bound:
                c = dict(pc)
                twe = tw - model_words(cfg)
                cwe = cfg_words_eff(cfg)
                c["exact"] = (not model_ab_row) and ((not lumped) and (not twe or bool(twe & cwe)))
                price_cands[cfg["config_id"]].append(c)
                mapped_rows[cfg["config_id"]].add(entry["key"])
            if not bound:
                for cfg in hits:
                    c = dict(pc)
                    c["exact"] = False
                    price_cands[cfg["config_id"]].append(c)
                    mapped_rows[cfg["config_id"]].add(entry["key"])
                if not hits:
                    unmatched.append({"row_key": entry["key"], "kind": "row",
                                      "value": pc.get("value"),
                                      "reason": "no config of this make/model matches"})
    return {"corpus": corpus, "gaps": gaps, "rows": rows, "tech": tech,
            "price_cands": price_cands, "rejected": rejected,
            "contradictions": contradictions, "unmatched": unmatched,
            "mapped_rows": mapped_rows}


HISTORICAL = {
    "skoda.citigo-e-iv.gen1-2019.bev.fwd.hatchback.my2019.bev":
        "Skoda Citigo-e iV discontinued - not sold new in Austria 2026 (vetted known fact)",
    "bmw.ix.xdrive40-240-kw-326-ps-bev-74-1-kwh-awd-1-gang-vorfacelift-07-2021-01-2025-run-out.bev":
        "BMW iX xDrive40 pre-facelift run-out 07/2021-01/2025, no longer orderable (vetted known fact)",
    "tesla.model-s.facelift-2016.75d.awd.bev": "Tesla Model S 75D historical generation (vetted known fact)",
    "tesla.model-s.facelift-2016.100d.awd.bev": "Tesla Model S 100D historical generation (vetted known fact)",
    "tesla.model-s.facelift-2016.p100d.awd.bev": "Tesla Model S P100D historical generation (vetted known fact)",
    "tesla.model-x.original-2016.75d.awd.bev": "Tesla Model X 75D historical generation (vetted known fact)",
    "tesla.model-x.original-2016.100d.awd.bev": "Tesla Model X 100D historical generation (vetted known fact)",
    "tesla.model-x.original-2016.p100d.awd.bev": "Tesla Model X P100D historical generation (vetted known fact)",
    "skoda.rs.live-page-undated.bev":
        "unparseable label ('RS | live page, undated') - no such Skoda model (round-10 vetting)",
    "mercedes-benz.v-class.eqv-300-lang-90-kwh-bev-150-kw-204-ps-01-2024-07-2026-ausgelaufen.fwd.my2024.bev":
        "Mercedes EQV 300 production ended 07/2026 (vetted known fact, round-10 addendum)",
}

SIBLING_FIELDS = ("W", "G", "C")          # 30-min power gets no sibling fallback

# fix 2: no from ("ab") price on old model years or ended generations
OLD_GEN_MARKERS = ("gen1-2021", "model-period-01-2025-04-2026", "vorfacelift",
                   "run-out", "auslau")          # 'auslau' covers the truncated 'auslauf'


def old_generation(cfg: dict[str, Any]) -> str | None:
    """Reason string when the config is an old model year / ended generation."""
    my = cfg["row"].get("model_year")
    try:
        if my is not None and int(my) <= 2024:
            return f"model year {int(my)}"
    except (TypeError, ValueError):
        pass
    blob = (cfg["config_id"] + " " + str(cfg["variant"] or "")).lower()
    for marker in OLD_GEN_MARKERS:
        if marker in blob:
            return marker
    return None


# fix 5: separate performance lines never inherit a base "ab" price
PERF_WORDS = ("gti", "rs", "m70", "turbo", "gts", "amg", "vz", "gse")


def perf_line(cfg: dict[str, Any]) -> str | None:
    blob = " " + norm_text(str(cfg["variant"] or "") + " " + str(cfg["trim"] or "") + " "
                          + cfg["config_id"].replace(".", " ").replace("-", " ")) + " "
    for word in PERF_WORDS:
        if re.search(r"(?<![a-z0-9])" + re.escape(word) + r"(?![a-z0-9])", blob):
            return word
    if (cfg["make"] == "Hyundai" and "ioniq 5" in norm_text(str(cfg["model"]))
            and re.search(r"(?<![a-z0-9])n(?![a-z0-9])", blob)):
        return "n"
    return None


def names_line(text: Any, marker: str) -> bool:
    t = norm_text(str(text or ""))
    return bool(re.search(r"(?<![a-z0-9])" + re.escape(marker) + r"(?![a-z0-9])", t))


def perf_price_ok(cand: dict[str, Any], basis: str, cfg: dict[str, Any]) -> bool:
    """A base ab price may not land on a performance line the row does not name."""
    if basis != "ab":
        return True
    marker = perf_line(cfg)
    if not marker:
        return True
    return names_line(cand.get("line_text"), marker)




import datetime as _dt

Counter = collections.Counter
def _spec_meta(cand: dict[str, Any], conf: str, value: float) -> dict[str, Any]:
    prov = (f"derived:{cand['derived']}" if cand.get("derived")
            else f"R-INT-033:{cand['cls']}:{cand.get('url') or 'no-url'}")
    label = str(cand.get("quote") or cand.get("label") or "").strip()
    if label.upper() in ("", "NOT_FOUND"):
        label = "EU type-approval specification (no quote in the research extract)"
    # fix 1: needs_research=false only for a consensus of >=2 independent rows with a URL
    has_url = bool(cand.get("has_url", real_url(cand.get("url"))))
    # a derived value (EU running-order mass - 75) is never settled
    settled = (conf != "derived" and bool(cand.get("consensus"))
               and bool(cand.get("pair_has_url")))
    if not settled and not has_url:
        conf = "low"
    return {"value": value, "confidence": conf, "needs_research": not settled,
            "provenance": prov,
            "basis": {"label": label[:300],
                      "market": "AT", "date": cand.get("date")},
            "row_key": cand["row_key"], "cls": cand["cls"]}


def pick_price(cands: list[dict[str, Any]], cfg: dict[str, Any],
               tie_uniqueness: dict[tuple, int] | None = None
               ) -> tuple[dict[str, Any] | None, str]:
    """Rule 3 price selection.
    exact trim price (class A) -> basis "list"; model "ab" price or a non-A exact
    price -> basis "ab". An engine-row price with a unique kW/kWh tie and a single
    class-A value counts as the trim's list price (the AT price-list row of that
    engine). A better-class model price beats a weaker exact row; a hardware-tied
    engine-row price beats an equally-good model-ab price."""
    if not cands:
        return None, ""
    exact = [c for c in cands if c.get("exact")]
    nonexact = [c for c in cands if not c.get("exact")]

    def best_of(pool: list[dict[str, Any]]) -> dict[str, Any] | None:
        if not pool:
            return None
        return min(pool, key=lambda c: (CLASS_RANK[c["cls"]], c["value"]))

    labeled = [c for c in nonexact if c.get("model_ab")]
    tied = [c for c in nonexact if _tied(c, cfg)]
    tied_best, labeled_best = best_of(tied), best_of(labeled)
    if tied_best is not None and (labeled_best is None or
                                  CLASS_RANK[tied_best["cls"]]
                                  <= CLASS_RANK[labeled_best["cls"]]):
        pool = tied
    elif labeled_best is not None:
        pool = labeled
    else:
        pool = nonexact
    best_non = best_of(pool)
    best_exact = best_of(exact)
    if best_exact is not None and (best_non is None or
                                   CLASS_RANK[best_exact["cls"]]
                                   <= CLASS_RANK[best_non["cls"]]):
        basis = (best_exact["forced_basis"] if best_exact.get("forced_basis")
                 else ("list" if best_exact["cls"] == "A" else "ab"))
        # fix 4: a bare-domain URL can never be a list price
        basis = list_basis_for_url(basis, best_exact.get("url"))
        if not perf_price_ok(best_exact, basis, cfg):
            return None, ""
        return best_exact, basis
    if best_non is None:
        return None, ""
    cls = best_non["cls"]
    pool = [c for c in pool if c["cls"] == cls]
    best = min(pool, key=lambda c: c["value"])
    basis = "ab"
    if cls == "A" and tied:
        supported = any(round(c["value"], 2) == round(best["value"], 2)
                        and not c.get("model_ab") and _tied(c, cfg) for c in tied)
        values = {round(c["value"], 2) for c in tied if c["cls"] == "A"}
        uniq = True
        if tie_uniqueness is not None:
            uniq = tie_uniqueness.get(_tie_key(best, cfg), 99) == 1
        if supported and len(values) == 1 and uniq:
            basis = "list"
    if basis == "list":
        basis = list_basis_for_url(basis, best.get("url"))
    if not perf_price_ok(best, basis, cfg):
        return None, ""
    return best, basis


def _tied(c: dict[str, Any], cfg: dict[str, Any]) -> bool:
    if c.get("kw") is not None and cfg["kw"] is not None:
        return abs(c["kw"] - cfg["kw"]) <= max(2.0, 0.02 * cfg["kw"])
    if c.get("kwh") is not None and cfg["kwh"] is not None:
        return abs(c["kwh"] - cfg["kwh"]) <= 1.6
    return False


def _tie_key(c: dict[str, Any], cfg: dict[str, Any] | None = None) -> tuple:
    model = cfg["model_key"] if cfg else ""
    return (model, round(c.get("kw") or -1, 1), round(c.get("kwh") or -1, 1),
            str(c.get("trim") or "").lower())


def finalize(b: dict[str, Any]) -> dict[str, Any]:
    corpus, tech = b["corpus"], b["tech"]
    stats: Counter = collections.Counter()
    # how many configs share each candidate tie (unique ties may carry a list price)
    tie_uniqueness: dict[tuple, int] = collections.Counter()
    for cid, cfg in corpus.items():
        seen: set[tuple] = set()
        for c in price_cands_b(b)[cid]:
            k = _tie_key(c, cfg)
            if k not in seen:
                seen.add(k)
                tie_uniqueness[k] += 1
    overlay: dict[str, dict[str, Any]] = {}
    for cid, cfg in corpus.items():
        fills: dict[str, Any] = {}
        contradictions: list[dict[str, Any]] = []
        cand, conf, _c = own_weight_from(tech[cid])
        if cand is not None:
            if not cfg["have"]["W"]:
                fills["at_own_weight_kg"] = _spec_meta(cand, conf, cand["value"])
                stats[f"own_weight_{conf}"] += 1
            else:
                contradictions.append({
                    "field": "at_own_weight_kg",
                    "note": ("own weight already present; research value "
                             f"{cand['value']:g} ({cand['row_key']}) not applied")})
        for kind, spec, have_key in (("gvw", "gross_vehicle_weight_kg", "G"),
                                     ("wltp", "wltp_consumption_kwh_100km", "C"),
                                     ("cont", "electric_continuous_power_kw", "K"),
                                     ("battery", "battery_usable_kwh", "battery"),
                                     ("range", "wltp_range_km", "range")):
            cand, conf, confl = pick_best(tech[cid].get(kind, []), kind)
            if cand is None or cand.get("value") is None:
                continue
            v, _n = collapse_range(kind, cand["value"])
            if v is None:
                continue
            if cfg["have"].get(have_key):
                contradictions.append({
                    "field": spec,
                    "note": (f"field already present; research value {v:g} "
                             f"({cand['row_key']}) not applied")})
                continue
            fills[spec] = _spec_meta(cand, conf, v)
            if conf == "secondary":
                stats[f"consensus_{spec}"] += 1
            else:
                stats[f"single_{cand['cls']}_{spec}"] += 1
            for x in confl:
                contradictions.append({
                    "field": spec,
                    "note": (f"{x['row_key']} ({x['cls']}) gives {x['value']:g} vs "
                             f"applied {v:g} ({cand['row_key']})")})
        pc, pbasis = pick_price(price_cands_b(b)[cid], cfg, tie_uniqueness)
        overlay[cid] = {"fills": fills, "contradictions": contradictions,
                        "price": (pc, pbasis) if pc is not None else None,
                        "price_cands": price_cands_b(b)[cid]}
    return {"overlay": overlay, "stats": stats}


def price_cands_b(b: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    return b["price_cands"]


def apply_prices_and_siblings(b: dict[str, Any], fin: dict[str, Any]) -> None:
    """Price metadata, sibling fallbacks and historical facts on top of the tech
    overlay. Mutates fin['overlay'][cid] in place."""
    corpus = b["corpus"]
    overlay = fin["overlay"]
    stats: Counter = fin["stats"]
    # effective values per config after the research fills (for sibling ranking)
    eff: dict[str, dict[str, Any]] = {}
    for cid, cfg in corpus.items():
        specs = dict(cfg["row"].get("specs") or {})
        prov = cfg["row"].get("spec_provenance") or {}
        basis = cfg["row"].get("spec_basis") or {}
        # fix 5: a sibling source may never be another R-INT-033 sibling inference
        # (that produced circular provenance when the digest was regenerated against
        # an already-integrated inventory). Values from before R-INT-033 stay usable.
        for field in list(specs):
            if (str(prov.get(field) or "").startswith("inferred:sibling_hardware:")
                    and str((basis.get(field) or {}).get("label") or "").startswith("sibling:")):
                del specs[field]
        specs.update({k: m["value"] for k, m in overlay[cid]["fills"].items()})
        eff[cid] = specs
    # pass 2: price metadata (never onto a config that already has an AT list price)
    for cid in corpus:
        p = overlay[cid].get("price")
        if not p:
            continue
        cand, basis = p
        # fix 2: no from ("ab") price on an old model year / ended generation
        old = old_generation(corpus[cid])
        if basis == "ab" and old:
            overlay[cid]["price_out"] = None
            overlay[cid]["price_skip"] = f"older generation ({old}): no from (ab) price"
            continue
        if corpus[cid]["have"]["P"]:
            overlay[cid]["price_out"] = None
            overlay[cid]["price_skip"] = (
                "config already carried an AT price when the gap list was cut; "
                f"research value {cand['value']:,.2f} ({cand['row_key']}) not applied")
            overlay[cid]["contradictions"].append({
                "field": "gross price",
                "note": overlay[cid]["price_skip"]})
            continue
        cand, basis = p
        cid_hist = cid in HISTORICAL
        entry_note = str(cand.get("quote") or cand.get("label") or "")[:200]
        note = (f"R-INT-033: AT gross {'list' if basis == 'list' else 'ab'} price "
                f"{cand['value']:,.2f} EUR ({basis}) from {cand['row_key']} "
                f"(class {cand['cls']}): {entry_note}; "
                f"confidence {'secondary-official' if cand['cls'] == 'A' else 'secondary'}, "
                f"needs_research={basis != 'list'}")
        overlay[cid]["price_out"] = {
            "gross_eur": round(float(cand["value"]), 2),
            "basis": basis,
            "price_date": cand.get("date"),
            "source_url": cand.get("url") or "",
            "confidence": "secondary-official" if cand["cls"] == "A" else "secondary",
            "needs_research": basis != "list",
            "note": note, "row_key": cand["row_key"], "cls": cand["cls"]}
        if cid_hist:
            overlay[cid]["price_out"] = None
            overlay[cid]["price_skip"] = "config is marked historical"
        flag_trim_mismatch(overlay[cid].get("price_out"), corpus[cid])
        stats[f"price_{basis}"] += 1
    # pass 2b: model ab fallback from the model's lowest known exact list price
    for cid, cfg in corpus.items():
        if overlay[cid].get("price_out") or overlay[cid].get("price_skip"):
            continue
        if cid in HISTORICAL or corpus[cid]["have"]["P"]:
            continue
        # fix 2: the fallback is a from price, never on an old generation
        if old_generation(cfg):
            continue
        # fix 5: the model-wide fallback never names a separate performance line
        if perf_line(cfg):
            continue
        lowest = None
        existing_at = []
        for o in cfg["row"].get("market_observations") or []:
            if o.get("market") != "AT":
                continue
            t = list_price_basis(o.get("price_basis"))
            if t and t != "from_price" and not str(o.get("price_basis") or "").startswith("superseded"):
                existing_at.append(float(o["price_value"]))
        def post_key(oc: dict[str, Any]) -> str:
            k = oc["model_key"]
            if "city" in norm_text(str(oc["variant"] or "")):
                k += "-city"
            return k
        for oid, oc in corpus.items():
            if oc["make"] != cfg["make"] or post_key(oc) != post_key(cfg):
                continue
            for o in oc["row"].get("market_observations") or []:
                if o.get("market") != "AT":
                    continue
                t = list_price_basis(o.get("price_basis"))
                if t and t != "from_price" and not str(o.get("price_basis") or "").startswith("superseded"):
                    # fix 3/4: no stock/dealer page and no missing URL as a price source
                    if classify_url(o.get("source_url")) == "D":
                        continue
                    v = float(o["price_value"])
                    if lowest is None or v < lowest[0]:
                        lowest = (v, oid, {"price_date": o.get("price_date"),
                                           "source_url": o.get("source_url") or ""})
            po = overlay[oid].get("price_out")
            if (po and po["basis"] == "list" and classify_url(po.get("source_url")) != "D"
                    and (lowest is None or po["gross_eur"] < lowest[0])):
                lowest = (po["gross_eur"], oid, po)
        if lowest is None:
            continue
        value, src_id, src_po = lowest
        overlay[cid]["price_out"] = {
            "gross_eur": round(float(value), 2), "basis": "ab",
            "price_date": src_po.get("price_date"), "source_url": src_po.get("source_url"),
            "confidence": "secondary", "needs_research": True,
            "note": (f"R-INT-033: AT gross ab price {value:,.2f} EUR - the model's lowest "
                     f"known AT list price ({src_id}) applied as the ab tier; "
                     "needs_research=true"),
            "row_key": "model-ab:" + src_id, "cls": "A"}
        stats["price_ab"] += 1

    # pass 3: sibling fallback for still-missing tech fields (W/G/C only)
    for cid, cfg in corpus.items():
        o = overlay[cid]
        sib_pick: dict[str, str] = {}
        for field, spec, have_key in (("W", "at_own_weight_kg", "W"),
                                      ("G", "gross_vehicle_weight_kg", "G"),
                                      ("C", "wltp_consumption_kwh_100km", "C")):
            if o["fills"].get(spec) is not None or cfg["have"].get(have_key):
                continue
            cands = []
            fam = FAMILY_ALIAS.get(cfg["model_key"], cfg["model_key"])
            for oid, oc in corpus.items():
                if oid == cid or oc["make"] != cfg["make"]:
                    continue
                if FAMILY_ALIAS.get(oc["model_key"], oc["model_key"]) != fam:
                    continue
                v = eff.get(oid, {}).get(spec)
                if v is None:
                    continue
                same_kw = (oc["kw"] is not None and cfg["kw"] is not None
                           and abs(oc["kw"] - cfg["kw"]) <= 2)
                same_bat = (oc["kwh"] is not None and cfg["kwh"] is not None
                            and abs(oc["kwh"] - cfg["kwh"]) <= 1.6)
                cands.append((0 if (same_kw and same_bat) else 1 if same_bat else 2,
                              -float(oc["row"].get("completeness_score") or 0), oid, v))
            if not cands:
                continue
            cands.sort()
            _, _, sid, sv = cands[0]
            origin = str((corpus[sid]["row"].get("spec_provenance") or {}).get(spec) or "")
            o["fills"][spec] = {
                "value": float(sv), "confidence": "inferred", "needs_research": True,
                "provenance": (f"inferred:sibling_hardware:{sid}"
                               + (f" (origin: {origin})" if origin else "")),
                "basis": {"label": f"sibling:{sid}", "market": "AT", "date": None},
                "row_key": "sibling", "cls": "S"}
            sib_pick[spec] = sid
            stats["sibling_fills"] += 1
        if sib_pick:
            o["sibling"] = sib_pick
    # pass 4: historical known facts
    for cid in HISTORICAL:
        if cid in overlay:
            overlay[cid]["market_status"] = {"status": "historical",
                                             "reason": HISTORICAL[cid]}


# fix 6: the accepted values of RESEARCH_ROUND10_PARTS4-5_VETTING_2026-12-14.md.
# Match by make, model, kW and trim words; anything that matches no config is
# recorded in unmatched. An existing value is never overwritten.
ADDENDUM: list[dict[str, Any]] = [
    {"label": "Audi Q6 SUV e-tron base", "make": "Audi", "model": "Q6 e-tron",
     "kw": 185.0, "price": 59365.0, "basis": "ab", "needs_research": True, "cls": "A",
     "url": "https://www.audi.at/q6-e-tron/q6-suv-e-tron/preisliste", "date": "2026-07"},
    {"label": "Audi Q4 SUV e-tron 150 kW", "make": "Audi", "model": "Q4 e-tron",
     "kw": 150.0, "price": 48676.0, "basis": "ab", "needs_research": True, "cls": "A",
     "url": "https://www.audi.at/q4-e-tron/q4-suv-e-tron/preisliste", "date": "2026-04"},
    {"label": "Audi Q4 Sportback e-tron base", "make": "Audi", "model": "Q4 e-tron",
     "must": ["sportback"], "price": 50596.0, "basis": "ab", "needs_research": True,
     "cls": "A", "url": "https://www.audi.at/q4-e-tron", "date": "2026-04"},
    {"label": "VW ID.3 Neo Trend", "make": "Volkswagen", "model": "ID.3",
     "must": ["trend"], "price": 34490.0, "basis": "list", "needs_research": True,
     "cls": "A", "url": "https://www.volkswagen.at/id3-neo/id3-neo/preisliste",
     "date": "2026-05"},
    {"label": "Mercedes EQE 350 Limousine Oesterreich-Edition",
     "make": "Mercedes-Benz", "model": "EQE", "must": ["350", "limousine"],
     "not_": ["4matic"], "price": 59760.0, "basis": "ab", "needs_research": True,
     "cls": "A", "url": "https://www.mercedes-benz.at", "date": "2026-09"},
    {"label": "BMW iX xDrive45 base", "make": "BMW", "model": "iX",
     "must": ["xdrive45"], "price": 82950.0, "basis": "ab", "needs_research": True,
     "cls": "A", "url": "https://www.bmw.at/content/dam/bmw/marketAT/bmw_at/topics/"
     "pricelists-brochures/pricelists/BMW_iX.pdf", "date": "2026-11"},
    {"label": "BMW iX M70", "make": "BMW", "model": "iX", "must": ["m70"],
     "price": 124950.0, "basis": "ab", "needs_research": True, "cls": "A",
     "url": "https://www.bmw.at/content/dam/bmw/marketAT/bmw_at/topics/"
     "pricelists-brochures/pricelists/BMW_iX.pdf", "date": "2026-11"},
    {"label": "Cupra Born Plus", "make": "Cupra", "model": "Born", "must": ["plus"],
     "price": 38400.0, "basis": "list", "needs_research": True, "cls": "C",
     "url": "https://kurier.at", "date": "2026-04"},
    {"label": "Cupra Born Endurance", "make": "Cupra", "model": "Born",
     "must": ["endurance"], "price": 44500.0, "basis": "list",
     "needs_research": True, "cls": "C", "url": "https://kurier.at", "date": "2026-04"},
    {"label": "Cupra Born VZ", "make": "Cupra", "model": "Born", "must": ["vz"],
     "price": 49500.0, "basis": "list", "needs_research": True, "cls": "C",
     "url": "https://kurier.at", "date": "2026-04"},
    {"label": "Tesla Model 3 RWD", "make": "Tesla", "model": "Model 3",
     "must": ["standard"], "not_": ["pre-highland"], "price": 37970.0, "basis": "list",
     "needs_research": True, "cls": "C", "url": "https://indexoto.com", "date": "2026-10"},
    {"label": "Tesla Model Y RWD", "make": "Tesla", "model": "Model Y",
     "must": ["standard"], "not_": ["pre-juniper", "2021-2023"], "price": 40990.0,
     "basis": "ab", "needs_research": True, "cls": "C",
     "url": "https://ev.guru/de-at/elektroautos/tesla/", "date": "2026-11"},
]


def addendum_match(corpus: dict[str, dict[str, Any]],
                   e: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for cfg in corpus.values():
        if cfg["make"] != e["make"]:
            continue
        if norm_text(str(cfg["model"])) != norm_text(e["model"]):
            continue
        if e.get("kw") is not None:
            if cfg["kw"] is None or abs(cfg["kw"] - e["kw"]) > max(2.0, 0.02 * e["kw"]):
                continue
        blob = norm_text(str(cfg["trim"]) + " " + str(cfg["variant"]) + " "
                         + cfg["config_id"])
        if any(w not in blob for w in e.get("must", [])):
            continue
        if any(w in blob for w in e.get("not_", [])):
            continue
        out.append(cfg)
    return out


def apply_addendum(b: dict[str, Any], fin: dict[str, Any]) -> None:
    overlay, stats = fin["overlay"], fin["stats"]
    inventory = json.loads(INVENTORY_PATH.read_text(encoding="utf-8"))
    inv_rows = inventory.get("configurations") or []
    for e in ADDENDUM:
        matches = addendum_match(b["corpus"], e)
        if not matches:
            # the named config may live outside the 224 gap set and already carry it
            already = any(
                c.get("make") == e["make"]
                and norm_text(str(c.get("model"))) == norm_text(e["model"])
                and any(o.get("market") == "AT"
                        and abs(float(o.get("price_value") or 0) - e["price"]) <= 0.005
                        for o in c.get("market_observations") or [])
                for c in inv_rows)
            if already:
                stats["addendum_kept"] += 1
            else:
                b["unmatched"].append({
                    "row_key": "addendum:" + e["label"], "kind": "addendum-price",
                    "value": e["price"],
                    "reason": "no config carries this make/model/kW/trim"})
            continue
        for cfg in matches:
            cid = cfg["config_id"]
            o = overlay[cid]
            # fix 2: the same bare-domain rule as pick_price - at most a from price
            basis = list_basis_for_url(e["basis"], e["url"])
            needs = bool(e["needs_research"] or basis != e["basis"])
            old = old_generation(cfg)
            if basis == "ab" and old:
                o["contradictions"].append({
                    "field": "gross price",
                    "note": (f"addendum {e['price']:g} ab not applied: older "
                             f"generation ({old})")})
                continue
            marker = perf_line(cfg)
            if basis == "ab" and marker and not names_line(e["label"], marker):
                o["contradictions"].append({
                    "field": "gross price",
                    "note": (f"addendum {e['price']:g} ab not applied: performance "
                             f"line {marker} not named by the source")})
                continue
            po = o.get("price_out")
            if po and not str(po.get("row_key") or "").startswith("model-ab:"):
                if abs(float(po["gross_eur"]) - e["price"]) <= 0.005:
                    stats["addendum_kept"] += 1
                else:
                    o["contradictions"].append({
                        "field": "gross price",
                        "note": (f"addendum {e['price']:g} ({basis}) differs "
                                 f"from kept {po['gross_eur']:g} ({po['basis']})")})
                    stats["addendum_conflicts"] += 1
                continue
            o["price_out"] = {
                "gross_eur": round(float(e["price"]), 2), "basis": basis,
                "price_date": e.get("date"), "source_url": e["url"],
                "confidence": "secondary-official" if e["cls"] == "A" else "secondary",
                "needs_research": needs,
                "note": (f"R-INT-033 addendum: {e['label']} {e['price']:,.2f} EUR "
                         f"({basis}); needs_research="
                         f"{str(needs).lower()}"),
                "row_key": "addendum:" + e["label"], "cls": e["cls"]}
            flag_trim_mismatch(o["price_out"], cfg)
            stats[f"addendum_price_{basis}"] += 1


def emit_digest(b: dict[str, Any], fin: dict[str, Any]) -> dict[str, Any]:
    corpus, overlay, stats = b["corpus"], fin["overlay"], fin["stats"]
    configs_out: list[dict[str, Any]] = []
    for cid in sorted(corpus):
        cfg = corpus[cid]
        o = overlay[cid]
        gap_fields = [FIELD_OF_GAP.get(m, m) for m in cfg["gap"]["missing"]]
        still = []
        for f in gap_fields:
            spec = {"W": "at_own_weight_kg", "G": "gross_vehicle_weight_kg",
                    "C": "wltp_consumption_kwh_100km",
                    "K": "electric_continuous_power_kw"}.get(f)
            if spec and o["fills"].get(spec) is None:
                still.append(f)
            elif f == "P" and not o.get("price_out") \
                    and cid not in HISTORICAL and at_price_state(cfg["row"]) is None:
                still.append("P")
        entry = {
            "config_id": cid, "make": cfg["make"], "model": cfg["model"],
            "variant": cfg["variant"], "trim": cfg["trim"],
            "drivetrain": cfg["drivetrain"],
            "fills": {k: {kk: vv for kk, vv in m.items() if kk not in ("row_key", "cls")}
                      for k, m in o["fills"].items()},
            "price": o.get("price_out"),
            "price_skip": o.get("price_skip"),
            "market_status": o.get("market_status"),
            "sibling": o.get("sibling"),
            "mapped_rows": sorted(b["mapped_rows"].get(cid, [])),
            "still_missing": still,
            "contradictions": o["contradictions"],
        }
        if cid in HISTORICAL:
            entry["still_missing"] = []
        configs_out.append(entry)
        if o.get("price_out"):
            stats["configs_priced"] += 1
        if o["fills"]:
            stats["configs_with_fills"] += 1
        if o.get("sibling"):
            stats["configs_with_sibling"] += 1
        if o.get("market_status"):
            stats["configs_historical"] += 1
        if still:
            stats["configs_still_missing"] += 1
    # gaps after (per field), historical configs count as resolved
    by_field: Counter = collections.Counter()
    for e in configs_out:
        if e.get("market_status"):
            continue
        for f in e["still_missing"]:
            by_field[f] += 1
    digest = {
        "work_order": "R-INT-033",
        "title": "Round-10 consensus fills for the 224 app-gap configs (Austria)",
        "generated_at": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "independent_of_submitter": True,
        "inputs": list(RESEARCH_FILES) + ["GAPS_R10_IDS.json"],
        "gap_baseline": {"configs": len(corpus), "missing_fields": sum(
            len(c["gap"]["missing"]) for c in corpus.values())},
        "gaps_after_by_field": dict(by_field),
        "summary": {k: v for k, v in sorted(stats.items())},
        "historical": [{"config_id": cid, "reason": reason}
                       for cid, reason in sorted(HISTORICAL.items())],
        "rejected_prices": b["rejected"],
        "unmatched": b["unmatched"],
        "configs": configs_out,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(digest, indent=2, ensure_ascii=False), encoding="utf-8")
    return digest


def main() -> None:
    b = build()
    fin = finalize(b)
    apply_prices_and_siblings(b, fin)
    apply_addendum(b, fin)
    digest = emit_digest(b, fin)
    print("R-INT-033 digest written:", OUT_PATH)
    print("summary:", json.dumps(digest["summary"], sort_keys=True))
    print("gaps_after_by_field:", digest["gaps_after_by_field"])
    print("rejected prices:", len(digest["rejected_prices"]))
    print("unmatched:", len(digest["unmatched"]))
    for u in digest["unmatched"][:40]:
        print("   ", u)
    # mapping review dump
    for e in digest["configs"]:
        if e["mapped_rows"] or e["fills"] or e["price"] or e["market_status"]:
            print(f"M {e['config_id'][:70]:70s} rows={','.join(e['mapped_rows']) or '-'}"
                  f" fills={','.join(e['fills']) or '-'}"
                  f" price={(e['price'] or {}).get('gross_eur')}"
                  f"/{(e['price'] or {}).get('basis')}"
                  f" sib={e.get('sibling')} miss={','.join(e['still_missing']) or '-'}")


if __name__ == "__main__":
    main()
