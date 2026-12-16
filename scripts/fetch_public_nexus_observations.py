"""Extract ALL eligible PUBLIC_ONLY NEXUS research observations into a uniform JSON dataset.

Queries all issues from NEXUS-Intel-Hub/nexus, excludes retracted/held S024 issues
(data/research/RETRACTED_EVIDENCE_MANIFEST.json + #224 retraction notice) and any
LOCAL_ONLY material, reads each immutable <commit>:<path> blob directly from the
local NEXUS-Intel-Hub/nexus git mirror (falling back to inline body), and writes
data/inventory/nexus_public_observations.json.

Never fabricates missing fields, never coerces null to 0, and preserves strict
separation between usable/gross battery, continuous/peak/system/combustion power,
WLTP/measured consumption, and AT Eigengewicht vs EU curb weight.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
NEXUS_LOCAL_REPO = Path(r"C:\Users\Architekt\Documents\GitHub\Projects\nexus-intel-hub")
CURATED_5_PATH = ROOT / "data/research/first100/public_nexus_vehicle_observations_20261207.json"
RETRACTED_PATH = ROOT / "data/research/RETRACTED_EVIDENCE_MANIFEST.json"
ALL_ISSUES_CACHE_PATH = ROOT / "data/inventory/nexus_all_issues_cache.json"
PAYLOAD_CACHE_PATH = ROOT / "data/inventory/nexus_payload_cache.json"
OUT_PATH = ROOT / "data/inventory/nexus_public_observations.json"

KNOWN_MAKES = [
    "Alfa Romeo", "Alpine", "Aston Martin", "Audi", "BMW", "BYD", "Cadillac",
    "Chery", "Citroen", "Citroën", "Cupra", "Dacia", "Dongfeng", "DS", "Fiat",
    "Firefly", "Ford", "Forthing", "GAC", "Geely", "Honda", "Hyundai", "JAECOO",
    "Jaguar", "Jeep", "KGM", "Kia", "Lancia", "Land Rover", "Leapmotor", "Lexus",
    "Lotus", "Lucid", "Lynk & Co", "Maxus", "Mazda", "Mercedes-Benz", "Mercedes",
    "MG", "MINI", "Mini", "Mitsubishi", "NIO", "Nissan", "OMODA", "Opel",
    "Peugeot", "Polestar", "Porsche", "Renault", "SEAT", "Seat", "Skoda", "Škoda",
    "smart", "Smart", "SsangYong", "Subaru", "Suzuki", "Tesla", "Toyota",
    "Vauxhall", "Volkswagen", "VW", "Volvo", "XPeng", "Xpeng", "Zeekr",
]

MAKE_ALIASES = {
    "vw": "Volkswagen",
    "volkswagen": "Volkswagen",
    "skoda": "Skoda",
    "škoda": "Skoda",
    "citroen": "Citroen",
    "citroën": "Citroen",
    "mercedes": "Mercedes-Benz",
    "mercedes-benz": "Mercedes-Benz",
    "cupra": "Cupra",
    "seat": "SEAT",
    "mini": "MINI",
    "mg": "MG",
    "byd": "BYD",
    "bmw": "BMW",
    "kgm": "KGM",
    "xpeng": "XPeng",
    "smart": "smart",
    "ds": "DS Automobiles",
    "ds automobiles": "DS Automobiles",
    "nio": "NIO",
    "lynk & co": "Lynk & Co",
    "gac": "GAC",
    "jaecoo": "JAECOO",
    "omoda": "OMODA",
}


def norm_make(raw: Any) -> str | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    s = re.sub(r"\s+", " ", raw.strip())
    return MAKE_ALIASES.get(s.lower(), s)


def infer_make_from_text(text: str) -> str | None:
    low = text.lower()
    for m in sorted(KNOWN_MAKES, key=len, reverse=True):
        if re.search(rf"(?:^|\b){re.escape(m.lower())}(?:\b|$)", low):
            return norm_make(m)
    return None


def split_family(family_str: str | None) -> tuple[str | None, str | None]:
    if not isinstance(family_str, str) or not family_str.strip():
        return None, None
    s = re.sub(r"\s+", " ", family_str.strip())
    for m in sorted(KNOWN_MAKES, key=len, reverse=True):
        if s.lower().startswith(m.lower() + " "):
            return norm_make(m), s[len(m):].strip()
    parts = s.split(" ", 1)
    if len(parts) == 2:
        return norm_make(parts[0]), parts[1].strip()
    return norm_make(s), None


def normalize_tesla_model_and_variant(model: str | None, variant: str | None) -> tuple[str | None, str | None]:
    if not model:
        return model, variant
    m_low = model.lower()
    for canonical in ("Model 3", "Model Y", "Model S", "Model X"):
        if canonical.lower() in m_low:
            remainder = re.sub(rf"(?i)\b(?:tesla\s+)?{re.escape(canonical)}\b", "", model).strip(" -–—")
            if remainder and (not variant or variant == model):
                variant = remainder
            return canonical, variant
    return model, variant


def to_float(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return float(val) if val >= 0 else None
    if isinstance(val, str):
        s = val.strip().replace(",", ".")
        m = re.match(r"^(\d+(?:\.\d+)?)$", s)
        if m:
            return float(m.group(1))
    return None


def positive_float(val: Any) -> float | None:
    v = to_float(val)
    return v if v is not None and v > 0 else None


def parse_first_kw(val: Any) -> float | None:
    """Parse '165 / 224' -> 165.0 or numeric directly."""
    pf = positive_float(val)
    if pf is not None:
        return pf
    if isinstance(val, str):
        m = re.match(r"^\s*(\d+(?:[.,]\d+)?)\s*/\s*\d+", val)
        if m:
            return positive_float(m.group(1))
    return None


def scaled(val: Any, div: float) -> float | None:
    v = positive_float(val)
    return round(v / div, 4) if v is not None else None


def clean_str(val: Any) -> str | None:
    if isinstance(val, str):
        s = re.sub(r"\s+", " ", val.strip())
        return s if s else None
    return None


def extract_json_objects(text: str) -> list[Any]:
    """Extract JSON objects/arrays from ```json blocks and JSON-formatted ```text blocks."""
    objs: list[Any] = []
    decoder = json.JSONDecoder()
    blocks: list[str] = re.findall(r"```json\s*\n(.*?)```", text, flags=re.S)
    # Also pick up bare JSON inside ```text blocks (e.g. #221) without swallowing outer ````text wrappers
    for body in re.findall(r"```text\s*\n(\s*[\{\[].*?)```", text, flags=re.S):
        if body.lstrip().startswith(("{", "[")):
            blocks.append(body)

    for block in blocks:
        idx = 0
        n = len(block)
        while idx < n:
            while idx < n and block[idx].isspace():
                idx += 1
            if idx >= n:
                break
            try:
                obj, end = decoder.raw_decode(block, idx)
                objs.append(obj)
                idx = end
            except json.JSONDecodeError:
                next_brace = min(
                    [p for p in (block.find("{", idx + 1), block.find("[", idx + 1)) if p != -1],
                    default=-1,
                )
                if next_brace == -1:
                    break
                idx = next_brace
    return objs


def verify_payload_digest(issue_body: str, payload_text: str) -> tuple[bool, str]:
    """R03: Verify retrieved payload matches the immutable Payload SHA-256 recorded in the NEXUS receipt."""
    m = re.search(r"Payload SHA-256:\s*([0-9a-f]{64})", issue_body or "", flags=re.I)
    if not m:
        return False, "MISSING_RECEIPT_SHA256"
    expected = m.group(1).lower()
    raw_bytes = payload_text.encode("utf-8")
    candidates = {
        hashlib.sha256(raw_bytes).hexdigest(),
        hashlib.sha256(raw_bytes.rstrip(b"\n")).hexdigest(),
        hashlib.sha256(raw_bytes.replace(b"\r\n", b"\n")).hexdigest(),
    }
    fm = re.search(r"## Raw sanitized response\s*\r?\n(`{3,4}[^\r\n]*\r?\n.*)", payload_text, flags=re.S)
    if fm:
        fb = fm.group(1).encode("utf-8")
        candidates.add(hashlib.sha256(fb).hexdigest())
        if len(fb) > 1:
            candidates.add(hashlib.sha256(fb[:-1]).hexdigest())
        fm_inner = re.search(r"## Raw sanitized response\s*\r?\n`{3,4}[^\r\n]*\r?\n(.*?)\r?\n`{3,4}\s*$", payload_text, flags=re.S)
        if fm_inner:
            ib = fm_inner.group(1).encode("utf-8")
            candidates.add(hashlib.sha256(ib).hexdigest())
            candidates.add(hashlib.sha256(ib + b"\n").hexdigest())
    if expected in candidates:
        return True, expected
    return False, f"MISMATCH(expected={expected})"


def fetch_or_load_all_issues(
    blocked: set[int],
    refresh: bool,
) -> tuple[list[int], dict[str, Any], dict[int, str]]:
    ALL_ISSUES_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    if ALL_ISSUES_CACHE_PATH.exists() and not refresh:
        issues = json.loads(ALL_ISSUES_CACHE_PATH.read_text(encoding="utf-8"))
    else:
        res = subprocess.run(
            ["gh", "issue", "list", "-R", "NEXUS-Intel-Hub/nexus", "--state", "all", "--limit", "300", "--json", "number,title,body,createdAt,url"],
            capture_output=True, text=True, encoding="utf-8",
        )
        if res.returncode != 0:
            raise RuntimeError(f"gh issue list failed: {res.stderr}")
        issues = json.loads(res.stdout)
        ALL_ISSUES_CACHE_PATH.write_text(json.dumps(issues, indent=2, ensure_ascii=False), encoding="utf-8")

    payload_cache = json.loads(PAYLOAD_CACHE_PATH.read_text(encoding="utf-8")) if (PAYLOAD_CACHE_PATH.exists() and not refresh) else {}
    eligible_nums: list[int] = []
    issue_bodies: dict[int, str] = {}

    for iss in sorted(issues, key=lambda x: x["number"]):
        num = iss["number"]
        body = iss.get("body") or ""
        if num in blocked:
            continue
        # F07: Parse authoritative External audit scope header field rather than substring matching
        m_scope = re.search(r"(?mi)^External audit scope:\s*([A-Za-z0-9_]+)\s*$", body)
        if not m_scope or m_scope.group(1).upper() != "PUBLIC_ONLY":
            continue
        if re.search(r"\bLOCAL_ONLY\b", body):
            continue
        eligible_nums.append(num)
        issue_bodies[num] = body
        k = str(num)
        if k in payload_cache:
            continue
        m = re.search(r"Payload locator:\s*https://github\.com/[^/]+/[^/]+/blob/([0-9a-f]{40})/([^\s\r\n]+)", body)
        if m:
            commit, rel_path = m.group(1), m.group(2)
            res = subprocess.run(
                ["git", "-C", str(NEXUS_LOCAL_REPO), "show", f"{commit}:{rel_path}"],
                capture_output=True, text=True, encoding="utf-8",
            )
            if res.returncode == 0:
                text = res.stdout
                payload_cache[k] = {
                    "issue": num,
                    "title": iss.get("title"),
                    "commit": commit,
                    "path": rel_path,
                    "file_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                    "content": text,
                }
        else:
            payload_cache[k] = {
                "issue": num,
                "title": iss.get("title"),
                "commit": None,
                "path": "inline",
                "file_sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
                "content": body,
            }

    PAYLOAD_CACHE_PATH.write_text(json.dumps(payload_cache, indent=2, ensure_ascii=False), encoding="utf-8")
    return eligible_nums, payload_cache, issue_bodies


def extract_record(
    rec: dict[str, Any],
    issue_num: int,
    ctx: dict[str, Any],
    idx: int,
) -> list[dict[str, Any]]:
    if not isinstance(rec, dict):
        return []

    status_str = str(rec.get("status") or rec.get("conflict_disposition") or rec.get("verification_status") or "").upper()
    if any(tok in status_str for tok in ("RETRACT", "QUARANTIN", "WITHHELD", "OUT_OF_SCOPE", "FABRICAT")):
        return []
    if rec.get("retracted") is True or rec.get("quarantined") is True:
        return []
    if any(k in rec for k in ("scenario_id", "conflict_id", "original_conflict_id", "failure_mode", "tax_type", "claim")) and not (
        rec.get("model") or rec.get("variant") or rec.get("identity") or rec.get("configuration") or rec.get("model_family")
    ):
        return []

    raw_ident = rec.get("identity")
    ident_obj = raw_ident if isinstance(raw_ident, dict) else {}
    ident_str = raw_ident if isinstance(raw_ident, str) else clean_str(rec.get("vehicle_identity"))

    make = norm_make(
        ident_obj.get("make")
        or rec.get("make")
        or rec.get("manufacturer")
        or rec.get("brand")
        or ctx.get("make")
    )
    model = clean_str(
        ident_obj.get("model")
        or rec.get("model")
        or ctx.get("model")
    )
    if (not make or not model) and ident_str:
        im, imod = split_family(ident_str)
        make = make or im
        model = model or imod
    if not model and (rec.get("model_family") or rec.get("family") or rec.get("canonical_model_family")):
        f_make, f_model = split_family(rec.get("model_family") or rec.get("family") or rec.get("canonical_model_family"))
        make = make or f_make
        model = model or f_model
    if not make and isinstance(rec.get("vehicle"), str):
        make, model = split_family(rec.get("vehicle"))
    if not make and model:
        make = infer_make_from_text(model)

    variant = clean_str(
        ident_obj.get("variant_name")
        or ident_obj.get("variant")
        or rec.get("variant")
        or rec.get("variant_label")
        or rec.get("edition")
        or rec.get("trim")
        or rec.get("configuration")
        or rec.get("model_variant")
        or rec.get("name")
        or ctx.get("variant")
    )
    trim = clean_str(ident_obj.get("trim") or rec.get("trim"))
    generation = clean_str(ident_obj.get("generation") or rec.get("generation") or ctx.get("generation"))

    if not make or not model:
        return []

    if model.lower().startswith(make.lower() + " "):
        model = model[len(make):].strip()
    if make == "Tesla":
        model, variant = normalize_tesla_model_and_variant(model, variant)

    powertrain = clean_str(
        ident_obj.get("powertrain")
        or rec.get("powertrain")
        or rec.get("powertrain_class")
        or rec.get("fuel")
        or ctx.get("powertrain")
    )
    drivetrain = clean_str(ident_obj.get("drivetrain") or rec.get("drivetrain") or rec.get("drive") or ctx.get("drivetrain"))
    model_year = (
        rec.get("model_year")
        or rec.get("model_year_from")
        or ident_obj.get("model_year_from")
        or ident_obj.get("model_year")
        or ctx.get("model_year")
    )
    if isinstance(model_year, str) and model_year.isdigit():
        model_year = int(model_year)
    elif not isinstance(model_year, int):
        model_year = None
    body_style = clean_str(ident_obj.get("body_style") or rec.get("body_style") or ctx.get("body_style"))

    perf = rec.get("performance") if isinstance(rec.get("performance"), dict) else {}
    energy = rec.get("energy") if isinstance(rec.get("energy"), dict) else {}
    dims = rec.get("dimensions") if isinstance(rec.get("dimensions"), dict) else {}
    pricing = rec.get("pricing") if isinstance(rec.get("pricing"), dict) else {}
    prices_dict = rec.get("prices") if isinstance(rec.get("prices"), dict) else {}
    stat_mass = rec.get("statutory_mass") if isinstance(rec.get("statutory_mass"), dict) else {}
    stat_pm = rec.get("statutory_power_and_mass") if isinstance(rec.get("statutory_power_and_mass"), dict) else {}
    stat_ev = rec.get("statutory_evidence") if isinstance(rec.get("statutory_evidence"), dict) else {}
    at_pricing = rec.get("austrian_pricing") if isinstance(rec.get("austrian_pricing"), dict) else {}
    wltp_blk = rec.get("wltp_and_range") if isinstance(rec.get("wltp_and_range"), dict) else {}
    rw_blk = rec.get("real_world_consumption") if isinstance(rec.get("real_world_consumption"), dict) else {}
    tech_blk = rec.get("technical_specs") if isinstance(rec.get("technical_specs"), dict) else {}
    tax_inp = rec.get("tax_inputs") if isinstance(rec.get("tax_inputs"), dict) else {}

    def pick_pos(*vals: Any) -> float | None:
        for v in vals:
            pf = positive_float(v)
            if pf is not None:
                return pf
        return None

    def nested_val(d: dict[str, Any], k: str) -> Any:
        sub = d.get(k)
        if isinstance(sub, dict):
            return sub.get("value") if sub.get("value") is not None else sub.get("value_oeamtc")
        return sub

    # F04: Determine powertrain semantics before mapping generic power_kw
    pt_hint = " ".join(
        str(x or "") for x in (powertrain, variant, trim, rec.get("fuel"), rec.get("configuration"))
    ).lower()
    is_bev = bool(
        make == "Tesla"
        or re.search(r"\b(bev|electric|battery-electric|elektro)\b", pt_hint)
        or (
            not re.search(r"\b(petrol|benzin|diesel|tsi|tdi|tce|mpi|hybrid|hev|mhev|phev|ehybrid|e-tsi)\b", pt_hint)
            and (rec.get("electric_motor_peak_power_kw") or rec.get("electric_peak_kw") or scaled(perf.get("electric_motor_peak_power_w"), 1000))
        )
    )
    is_hybrid = bool(re.search(r"\b(hybrid|hev|mhev|phev|plug-in|ehybrid|e-tsi|gse|ibrida)\b", pt_hint))
    is_ice = bool(
        not is_bev
        and not is_hybrid
        and re.search(r"\b(petrol|benzin|diesel|ice|ice_petrol|ice_diesel|tsi|tdi|tce|mpi|gdi|t-gdi)\b", pt_hint)
    )

    elec_cont_kw = pick_pos(
        rec.get("dauerleistung_30min_kw"),
        rec.get("statutory_30min_power_kw"),
        rec.get("statutory_30min_kw"),
        rec.get("continuous_power_kw"),
        rec.get("electric_motor_continuous_power_kw"),
        stat_pm.get("statutory_30min_power_kw"),
        nested_val(stat_ev, "continuous_30min_power_kw"),
        tech_blk.get("continuous_power_kw"),
        tech_blk.get("statutory_30min_power_kw"),
        tax_inp.get("bev_30min_kw"),
        tax_inp.get("dauerleistung_30min_kw"),
        scaled(perf.get("electric_motor_continuous_power_w"), 1000),
        ctx.get("electric_continuous_power_kw"),
    ) if (is_bev or is_hybrid) else None

    explicit_elec_peak = pick_pos(
        rec.get("electric_peak_kw"),
        rec.get("electric_motor_peak_power_kw"),
        scaled(perf.get("electric_motor_peak_power_w"), 1000),
    )
    generic_peak = pick_pos(
        rec.get("peak_power_kw"),
        rec.get("power_kw"),
        parse_first_kw(rec.get("peak_power_kw_ps")),
        tech_blk.get("peak_power_kw"),
    )
    elec_peak_kw = explicit_elec_peak if explicit_elec_peak is not None else (generic_peak if is_bev else None)

    sys_kw = pick_pos(
        rec.get("system_power_kw"),
        tech_blk.get("system_power_kw"),
        scaled(perf.get("system_power_w"), 1000),
        generic_peak if is_hybrid else None,
    )
    comb_kw = pick_pos(
        rec.get("combustion_output_kw"),
        rec.get("combustion_power_kw"),
        tax_inp.get("ice_kw"),
        scaled(perf.get("combustion_engine_power_w"), 1000),
        generic_peak if is_ice else None,
    )

    bat_usable = pick_pos(
        rec.get("battery_capacity_usable_kwh"),
        rec.get("battery_usable_kwh"),
        rec.get("usable_battery_kwh"),
        tech_blk.get("battery_usable_kwh"),
        scaled(energy.get("battery_usable_wh"), 1000),
    )
    bat_gross = pick_pos(
        rec.get("battery_capacity_gross_kwh"),
        rec.get("battery_gross_kwh"),
        rec.get("gross_battery_kwh"),
        tech_blk.get("battery_gross_kwh"),
        scaled(energy.get("battery_gross_wh"), 1000),
    )
    bat_unspec = pick_pos(
        rec.get("battery_kwh"),
        rec.get("battery_kwh_stated"),
        rec.get("battery_capacity_kwh"),
    )

    cons_wltp_kwh = pick_pos(
        rec.get("wltp_consumption_kwh_100km"),
        rec.get("measured_consumption_kwh_100km_wltp"),
        rec.get("wltp_kwh_100km"),
        wltp_blk.get("wltp_consumption_kwh_100km"),
        scaled((energy.get("consumption_wh_km") or {}).get("wltp_combined") if isinstance(energy.get("consumption_wh_km"), dict) else None, 10),
    )
    cons_meas_kwh = pick_pos(
        rec.get("measured_consumption_kwh_100km_ecotest"),
        rec.get("adac_consumption_kwh_100km"),
        rec.get("measured_consumption_kwh_100km"),
        rw_blk.get("adac_consumption_kwh_100km"),
        rw_blk.get("measured_consumption_kwh_100km"),
        scaled((energy.get("consumption_wh_km") or {}).get("real_world") if isinstance(energy.get("consumption_wh_km"), dict) else None, 10),
    )
    wltp_range = pick_pos(
        rec.get("wltp_range_km"),
        wltp_blk.get("wltp_range_km"),
        scaled((energy.get("range_m") or {}).get("wltp") if isinstance(energy.get("range_m"), dict) else None, 1000),
    )
    meas_range = pick_pos(
        rec.get("measured_range_km"),
        rec.get("adac_range_km"),
        rw_blk.get("adac_range_km"),
        scaled((energy.get("range_m") or {}).get("real_world") if isinstance(energy.get("range_m"), dict) else None, 1000),
    )

    at_own_kg = pick_pos(
        rec.get("eigengewicht_kg"),
        rec.get("statutory_eigengewicht_kg"),
        rec.get("at_homologated_eigengewicht_kg"),
        dims.get("own_weight_kg"),
        stat_mass.get("at_homologated_eigengewicht_kg"),
        stat_pm.get("eigengewicht_kg"),
        nested_val(stat_ev, "statutory_eigengewicht_kg"),
        tax_inp.get("eigengewicht_kg"),
        ctx.get("at_own_weight_kg"),
    )
    curb_kg = pick_pos(
        rec.get("mass_in_running_order_kg"),
        rec.get("curb_weight_kg"),
        rec.get("leergewicht_eu_kg"),
        rec.get("eu_leergewicht_kg"),
        dims.get("mass_in_running_order_kg"),
        dims.get("curb_mass_kg"),
    )
    gvw_kg = pick_pos(
        rec.get("max_permissible_mass_kg"),
        dims.get("max_permissible_mass_kg"),
    )

    # Support S033 field-level observations: {"field_name": "...", "value": ..., "unit": "..."}
    if isinstance(rec.get("field_name"), str) and rec.get("value") is not None:
        fn = rec["field_name"].lower()
        fv = positive_float(rec["value"])
        if fv is not None:
            if "30min" in fn or "continuous" in fn:
                elec_cont_kw = elec_cont_kw or fv
            elif "peak" in fn:
                elec_peak_kw = elec_peak_kw or fv
            elif "eigengewicht" in fn:
                at_own_kg = at_own_kg or fv
            elif "usable" in fn and "battery" in fn:
                bat_usable = bat_usable or fv
            elif "gross" in fn and "battery" in fn:
                bat_gross = bat_gross or fv
            elif "wltp" in fn and "range" in fn:
                wltp_range = wltp_range or fv

    # Prices (handle direct price fields + prices:{at_eur, de_eur})
    price_date = clean_str(
        rec.get("publication_date")
        or rec.get("document_date")
        or rec.get("kosten_stand")
        or rec.get("herstellerangaben_stand")
        or ctx.get("date")
    )
    market_obs_list: list[dict[str, Any]] = []
    if isinstance(rec.get("market_prices"), list):
        for mp in rec["market_prices"]:
            if not isinstance(mp, dict):
                continue
            pv = positive_float(mp.get("price_value_eur") or mp.get("price_value"))
            if pv is not None:
                market_obs_list.append({
                    "market": clean_str(mp.get("market")) or "AT",
                    "price_value": pv,
                    "currency": clean_str(mp.get("currency")) or "EUR",
                    "price_basis": clean_str(mp.get("price_basis")) or "observed_gross",
                    "price_date": clean_str(mp.get("price_date")) or price_date,
                    "source_id": f"NEXUS #{issue_num}",
                })
    if prices_dict:
        for mk_key, mk_code in (("at_eur", "AT"), ("de_eur", "DE"), ("ch_chf", "CH")):
            pv = positive_float(prices_dict.get(mk_key))
            if pv is not None:
                market_obs_list.append({
                    "market": mk_code,
                    "price_value": pv,
                    "currency": "CHF" if mk_code == "CH" else "EUR",
                    "price_basis": "observed_gross",
                    "price_date": price_date,
                    "source_id": f"NEXUS #{issue_num}",
                })

    market = clean_str(rec.get("market") or ctx.get("market") or "AT")
    price_val = pick_pos(
        rec.get("acquisition_price_eur"),
        rec.get("at_uvp_gross_eur"),
        rec.get("at_gross_eur"),
        rec.get("at_official_list_price_eur"),
        rec.get("at_gross_price_apr_2026_eur"),
        rec.get("at_gross_price_eur"),
        rec.get("gross_list_price_eur"),
        rec.get("gross_price_eur"),
        rec.get("price_eur"),
        rec.get("at_promo_eur"),
        rec.get("at_promo_cash_eur"),
        pricing.get("gross_price_eur"),
        pricing.get("list_price_eur"),
        at_pricing.get("gross_price_eur"),
        at_pricing.get("gross_list_price_eur"),
    )
    if price_val is not None:
        if rec.get("at_promo_eur") or rec.get("at_promo_cash_eur"):
            p_basis = "promo_cash"
        elif rec.get("at_uvp_gross_eur") or rec.get("at_gross_eur") or rec.get("at_official_list_price_eur") or rec.get("gross_list_price_eur") or pricing.get("list_price_eur"):
            p_basis = "uvp_gross"
        else:
            p_basis = clean_str(pricing.get("price_basis")) or "observed_gross"
        market_obs_list.append({
            "market": market,
            "price_value": price_val,
            "currency": "EUR",
            "price_basis": p_basis,
            "price_date": price_date,
            "source_id": f"NEXUS #{issue_num}",
        })

    obs_id = clean_str(
        rec.get("observation_id")
        or rec.get("config_id")
        or rec.get("record_id")
        or rec.get("evidence_id")
        or rec.get("obs_id")
        or rec.get("id")
    ) or f"NX-{issue_num}-{idx}"

    # F02: DeepSeek #169 explicitly corrected TESLA-AT-003 (1847 kg is DE ADAC EU curb weight, not AT Eigengewicht);
    # #281 also attributed 1764 kg on Model 3 Highland Standard RWD to ADAC (DE), not an AT Zulassungsschein/ÖAMTC source.
    if make == "Tesla" and model == "Model 3" and issue_num == 165 and obs_id == "TESLA-AT-003" and at_own_kg == 1847.0:
        curb_kg = curb_kg or 1847.0
        at_own_kg = None
    if issue_num == 281 and obs_id == "tesla.model-3.highland.standard-rwd":
        at_own_kg = None

    # F03: FIRST100 ledger (#205/#206) prohibits transferring 16.4 kWh/100 km measured consumption to Model Y Standard RWD
    if make == "Tesla" and model == "Model Y" and cons_meas_kwh == 16.4 and re.search(r"standard|hinterradantrieb", str(variant or ""), flags=re.I):
        cons_meas_kwh = None

    # F06: #148 (ÖAMTC gold batch 2) submitted the BYD Atto 2 Active EU Leergewicht (1570 kg per
    # BYD DE brochure ATTO 2-0125 p.7, corroborated by #336) under the key eigengewicht_kg. ÖAMTC
    # Autotests state Leergewicht, not the AT statutory Eigengewicht: keep the value as curb only.
    if issue_num == 148 and make == "BYD" and model == "Atto 2" and at_own_kg == 1570.0:
        curb_kg = curb_kg or 1570.0
        at_own_kg = None

    has_signal = any(
        x is not None
        for x in (
            elec_cont_kw, elec_peak_kw, sys_kw, comb_kw,
            bat_usable, bat_gross, bat_unspec,
            cons_wltp_kwh, cons_meas_kwh, wltp_range, meas_range,
            at_own_kg, curb_kg, gvw_kg,
        )
    ) or bool(market_obs_list)
    if not has_signal:
        return []

    specs = {
        "electric_continuous_power_kw": elec_cont_kw,
        "electric_peak_power_kw": elec_peak_kw,
        "system_power_kw": sys_kw,
        "combustion_power_kw": comb_kw,
        "battery_usable_kwh": bat_usable,
        "battery_gross_kwh": bat_gross,
        "battery_unspecified_kwh": bat_unspec,
        "wltp_consumption_kwh_100km": cons_wltp_kwh,
        "measured_consumption_kwh_100km": cons_meas_kwh,
        "wltp_range_km": wltp_range,
        "measured_range_km": meas_range,
        "at_own_weight_kg": at_own_kg,
        "curb_weight_kg": curb_kg,
        "gross_vehicle_weight_kg": gvw_kg,
    }
    first_src_url = None
    if isinstance(rec.get("sources"), list) and rec["sources"] and isinstance(rec["sources"][0], dict):
        first_src_url = rec["sources"][0].get("url")
    src_url = clean_str(rec.get("source_url") or at_pricing.get("source_url") or stat_pm.get("source_url") or first_src_url or ctx.get("source_url"))

    if not market_obs_list:
        return [{
            "obs_id": f"{issue_num}:{obs_id}",
            "source_issue": issue_num,
            "source_url": src_url,
            "make": make,
            "model": model,
            "generation": generation,
            "variant": variant,
            "trim": trim,
            "model_year": model_year,
            "powertrain": powertrain,
            "drivetrain": drivetrain,
            "body_style": body_style,
            "specs": specs,
            "market_observation": None,
        }]

    out_rows = []
    for mi, m_obs in enumerate(market_obs_list):
        out_rows.append({
            "obs_id": f"{issue_num}:{obs_id}" if mi == 0 else f"{issue_num}:{obs_id}:m{mi}",
            "source_issue": issue_num,
            "source_url": src_url,
            "make": make,
            "model": model,
            "generation": generation,
            "variant": variant,
            "trim": trim,
            "model_year": model_year,
            "powertrain": powertrain,
            "drivetrain": drivetrain,
            "body_style": body_style,
            "specs": specs if mi == 0 else {k: None for k in specs},
            "market_observation": m_obs,
        })
    return out_rows


def find_nested_lists(obj: dict[str, Any]) -> list[tuple[str, list[Any]]]:
    list_keys = (
        "vehicles", "observations", "models", "new_models", "new_configurations",
        "configurations", "m1_passenger_configurations", "variants", "entries",
        "candidates", "listings", "dossiers", "gap_closures",
        "gap_closures_priorities_1_to_10", "next_wave_vehicles",
        "s008_gap_closures", "hybrids", "enrichments",
    )
    found: list[tuple[str, list[Any]]] = []
    for k in list_keys:
        if isinstance(obj.get(k), list):
            found.append((k, obj[k]))
    for sub_k in ("austrian_pricing", "statutory_power_and_mass", "pricing"):
        sub = obj.get(sub_k)
        if isinstance(sub, dict):
            for k in ("entries", "variants"):
                if isinstance(sub.get(k), list):
                    found.append((f"{sub_k}.{k}", sub[k]))
    return found


def walk_payload_obj(obj: Any, issue_num: int, ctx: dict[str, Any], out: list[dict[str, Any]]) -> None:
    if isinstance(obj, list):
        for item in obj:
            walk_payload_obj(item, issue_num, ctx, out)
        return
    if not isinstance(obj, dict):
        return

    new_ctx = dict(ctx)
    if obj.get("make"):
        new_ctx["make"] = obj["make"]
    if obj.get("manufacturer"):
        new_ctx["make"] = obj["manufacturer"]
    if obj.get("brand"):
        new_ctx["make"] = obj["brand"]
    if obj.get("model"):
        new_ctx["model"] = obj["model"]
    if obj.get("family") or obj.get("model_family"):
        fm, fmod = split_family(obj.get("family") or obj.get("model_family"))
        if fm:
            new_ctx["make"] = new_ctx.get("make") or fm
        if fmod:
            new_ctx["model"] = new_ctx.get("model") or fmod
    if obj.get("market"):
        new_ctx["market"] = obj["market"]
    if obj.get("generation"):
        new_ctx["generation"] = obj["generation"]
    if obj.get("powertrain"):
        new_ctx["powertrain"] = obj["powertrain"]
    if obj.get("drivetrain"):
        new_ctx["drivetrain"] = obj["drivetrain"]
    if isinstance(obj.get("source"), dict) and obj["source"].get("url"):
        new_ctx["source_url"] = obj["source"]["url"]
    if obj.get("source_url"):
        new_ctx["source_url"] = obj["source_url"]
    if obj.get("retrieved_date") or obj.get("submission_date") or obj.get("date") or obj.get("stand"):
        new_ctx["date"] = obj.get("retrieved_date") or obj.get("submission_date") or obj.get("date") or obj.get("stand")

    nested_lists = find_nested_lists(obj)
    if not nested_lists:
        out.extend(extract_record(obj, issue_num, new_ctx, len(out)))
        return

    out.extend(extract_record(obj, issue_num, new_ctx, len(out)))
    for _, child_list in nested_lists:
        for child in child_list:
            walk_payload_obj(child, issue_num, new_ctx, out)


def _infer_issue93_identity(variant: str) -> tuple[str | None, str | None, str | None, int | None]:
    """R02: Infer (make, model, powertrain, model_year) per #93 Markdown row rather than hardcoding Peugeot."""
    vl = variant.lower()
    if "e-3008" in vl or "3008" in vl:
        return "Peugeot", "E-3008", "BEV", 2024
    if "grande panda" in vl:
        pt = "BEV" if "elektro" in vl or "electric" in vl else ("HEV" if "hybrid" in vl else None)
        return "Fiat", "Grande Panda", pt, 2026
    if "corsa" in vl:
        pt = "BEV" if "electric" in vl or "elektro" in vl else None
        return "Opel", "Corsa", pt, None
    return None, None, None, None


def parse_issue_93_markdown(text: str) -> list[dict[str, Any]]:
    by_key: dict[tuple[str, str], dict[str, Any]] = {}
    for line in text.splitlines():
        if not line.startswith("|") or line.startswith("|---") or "Record ID" in line:
            continue
        cols = [c.strip().strip("*") for c in line.split("|")[1:-1]]
        if len(cols) < 8:
            continue
        rec_id, field_name, _old, proposed, _unit, variant, market, url = cols[:8]
        make, model, pt, my = _infer_issue93_identity(variant)
        if not make or not model:
            continue
        val_str = proposed.replace("**", "").strip().replace(",", "")
        val = positive_float(val_str)
        if val is None or not variant:
            continue
        v_slug = re.sub(r"[^a-z0-9]+", "-", variant.lower()).strip("-") or "variant"
        obs_id = f"93:{rec_id}:{v_slug}"
        entry = by_key.setdefault(
            (rec_id, variant),
            {
                "obs_id": obs_id,
                "source_issue": 93,
                "source_url": url.strip("` "),
                "make": make,
                "model": model,
                "generation": None,
                "variant": variant,
                "trim": None,
                "model_year": my,
                "powertrain": pt,
                "drivetrain": None,
                "body_style": None,
                "specs": {
                    "electric_continuous_power_kw": None,
                    "electric_peak_power_kw": None,
                    "system_power_kw": None,
                    "combustion_power_kw": None,
                    "battery_usable_kwh": None,
                    "battery_gross_kwh": None,
                    "battery_unspecified_kwh": None,
                    "wltp_consumption_kwh_100km": None,
                    "measured_consumption_kwh_100km": None,
                    "wltp_range_km": None,
                    "measured_range_km": None,
                    "at_own_weight_kg": None,
                    "curb_weight_kg": None,
                    "gross_vehicle_weight_kg": None,
                },
                "market_observation": None,
            },
        )
        fl = field_name.lower()
        if "peak" in fl and "power" in fl and pt == "BEV":
            entry["specs"]["electric_peak_power_kw"] = val
        elif "continuous" in fl and "power" in fl and pt == "BEV":
            entry["specs"]["electric_continuous_power_kw"] = val
        elif "battery net capacity" in fl:
            entry["specs"]["battery_usable_kwh"] = val
        elif "list price" in fl and ("€" in _unit or "eur" in _unit.lower() or "at" in market.lower()):
            entry["market_observation"] = {
                "market": clean_str(market) or "AT",
                "price_value": val,
                "currency": "EUR",
                "price_basis": "observed_gross",
                "price_date": "2026-12",
                "source_id": "NEXUS #93",
            }
    return list(by_key.values())


def load_curated_5_rows() -> list[dict[str, Any]]:
    if not CURATED_5_PATH.exists():
        return []
    curated = json.loads(CURATED_5_PATH.read_text(encoding="utf-8"))
    out: list[dict[str, Any]] = []
    for row in curated.get("rows", []):
        fields = dict(row.get("fields", []))
        specs: dict[str, Any] = {
            "electric_continuous_power_kw": None,
            "electric_peak_power_kw": None,
            "system_power_kw": None,
            "combustion_power_kw": None,
            "battery_usable_kwh": None,
            "battery_gross_kwh": None,
            "battery_unspecified_kwh": None,
            "wltp_consumption_kwh_100km": None,
            "measured_consumption_kwh_100km": None,
            "wltp_range_km": None,
            "measured_range_km": None,
            "at_own_weight_kg": None,
            "curb_weight_kg": None,
            "gross_vehicle_weight_kg": None,
        }

        def num_field(key: str) -> float | None:
            v = fields.get(key)
            if not v:
                return None
            m = re.search(r"(\d+(?:[.,]\d+)?)", v)
            return positive_float(m.group(1)) if m else None

        specs["battery_gross_kwh"] = num_field("Gross battery (reported)")
        specs["battery_usable_kwh"] = num_field("Usable battery (reported)")
        specs["measured_range_km"] = num_field("Measured range")
        specs["wltp_range_km"] = num_field("WLTP range")
        specs["measured_consumption_kwh_100km"] = num_field("Measured electricity consumption")
        specs["wltp_consumption_kwh_100km"] = num_field("WLTP electricity consumption")
        specs["electric_continuous_power_kw"] = num_field("Continuous electric power (30 min)") or num_field("Reported 30-minute continuous power")
        specs["electric_peak_power_kw"] = num_field("Peak electric power")
        specs["at_own_weight_kg"] = num_field("AT own weight (reported)")
        price_val = num_field("Observed price (not a current offer)")
        market = fields.get("Measurement market") or fields.get("Market") or "AT"
        make = norm_make(row.get("make"))
        model = clean_str(fields.get("Model"))
        name = clean_str(row.get("name")) or ""
        if not model:
            model = name
        variant = name
        if make and model.lower().startswith(make.lower() + " "):
            model = model[len(make):].strip()
        if make == "Tesla":
            model, variant = normalize_tesla_model_and_variant(model, variant)
        if make and variant.lower().startswith(make.lower() + " "):
            variant = variant[len(make):].strip()
        if model and variant.lower().startswith(model.lower() + " "):
            variant = variant[len(model):].strip()
        out.append({
            "obs_id": f"curated:{row['id']}",
            "source_issue": row["source_issue"],
            "source_url": None,
            "make": make,
            "model": model,
            "generation": None,
            "variant": variant or name,
            "trim": None,
            "model_year": None,
            "powertrain": clean_str(fields.get("Powertrain")) or "BEV",
            "drivetrain": None,
            "specs": specs,
            "market_observation": {
                "market": market,
                "price_value": price_val,
                "currency": "EUR",
                "price_basis": "observed_gross",
                "price_date": clean_str(fields.get("Test date") or fields.get("Price date")),
                "source_id": f"NEXUS #{row['source_issue']}",
            } if price_val is not None else None,
        })
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", action="store_true", help="Re-fetch issues list from GitHub via gh CLI")
    args = parser.parse_args()

    retracted = json.loads(RETRACTED_PATH.read_text(encoding="utf-8"))
    blocked = {224}  # #224 is the S024 retraction notice itself
    for grp in ("retracted", "held"):
        for item in retracted.get(grp, []):
            blocked.update(item.get("nexus_issues", []))

    pub_issues, payload_cache, issue_bodies = fetch_or_load_all_issues(
        blocked=blocked,
        refresh=args.refresh,
    )

    extracted: list[dict[str, Any]] = []
    curated_rows = load_curated_5_rows()
    extracted.extend(curated_rows)

    per_issue_counts: dict[int, int] = {}
    digest_verified: list[int] = []
    digest_mismatches: list[dict[str, Any]] = []
    for issue_num in pub_issues:
        item = payload_cache.get(str(issue_num))
        if not item:
            continue
        content = item.get("content") or ""
        ok, digest_detail = verify_payload_digest(issue_bodies.get(issue_num, ""), content)
        if not ok:
            digest_mismatches.append({"issue": issue_num, "detail": digest_detail})
            continue
        digest_verified.append(issue_num)
        issue_recs: list[dict[str, Any]] = []
        if issue_num == 93:
            issue_recs.extend(parse_issue_93_markdown(content))
        else:
            for obj in extract_json_objects(content):
                walk_payload_obj(obj, issue_num, {"issue": issue_num}, issue_recs)
        per_issue_counts[issue_num] = len(issue_recs)
        extracted.extend(issue_recs)

    # R02: Guarantee globally unique obs_id across all extracted rows
    seen_obs: set[str] = set()
    for o in extracted:
        base_id = o["obs_id"]
        if base_id in seen_obs:
            suffix = 2
            while f"{base_id}#{suffix}" in seen_obs:
                suffix += 1
            o["obs_id"] = f"{base_id}#{suffix}"
        seen_obs.add(o["obs_id"])

    contributing_issues = sorted({o["source_issue"] for o in extracted if o.get("source_issue")})
    payload = {
        "schema_version": 4,
        "scope": "PUBLIC_ONLY",
        "blocked_issues_excluded": sorted(blocked),
        "eligible_issues_count": len(pub_issues),
        "digest_verified_issues": len(digest_verified),
        "digest_mismatch_issues": digest_mismatches,
        "issues_contributing_observations": len(contributing_issues),
        "contributing_issues": contributing_issues,
        "eligible_issues": pub_issues,
        "curated_baseline_count": len(curated_rows),
        "total_extracted_observations": len(extracted),
        "per_issue_counts": {str(k): v for k, v in sorted(per_issue_counts.items())},
        "observations": extracted,
    }
    OUT_PATH.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Eligible PUBLIC_ONLY issues: {len(pub_issues)}, Total extracted observations: {len(extracted)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
