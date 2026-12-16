"""Offline adapter: validated records -> TCO-ready engine inputs.

The adapter maps only fields explicitly supported by the Austrian TCO engine.
It never calculates TCO, modifies the engine, changes tax rules, writes catalog
or staging records, or invents a missing value.
"""
from __future__ import annotations

import argparse
from datetime import date
import hashlib
import json
import math
from pathlib import Path
import sys
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from validate_tco_readiness import SUPPORTED_POWERTRAINS  # noqa: E402

EVIDENCE_STATUSES = ("verified", "approximate", "unavailable", "owner_decision_required")

# (engine path, accepted source paths, mandatory, value validator)
FIELD_MAP: tuple[tuple[str, tuple[str, ...], bool, str], ...] = (
    ("variant_id", ("variant_id",), True, "string"),
    ("identity.make", ("identity.make",), False, "string"),
    ("identity.model", ("identity.model",), False, "string"),
    ("identity.variant_name", ("identity.variant_name", "identity.variant"), False, "string"),
    ("identity.powertrain", ("identity.powertrain",), True, "powertrain"),
    ("identity.vehicle_class", ("identity.vehicle_class",), True, "string"),
    ("registration.first_registration_date", ("registration.first_registration_date",), True, "date"),
    ("dimensions.max_permissible_mass_kg", ("dimensions.max_permissible_mass_kg",), True, "positive_number"),
    ("dimensions.own_weight_kg", ("dimensions.own_weight_kg",), True, "positive_number"),
    ("performance.electric_motor_continuous_power_w", ("performance.electric_motor_continuous_power_w",), True, "positive_number"),
    ("performance.combustion_engine_power_w", ("performance.combustion_engine_power_w",), True, "positive_number"),
    ("emissions.co2_wltp_gpkm", ("emissions.co2_wltp_gpkm",), True, "nonnegative_number"),
    # PHEV tax inputs and dual-energy evidence (PR #321 re-audit finding 5):
    # the weighted combined CO2 value feeds the PHEV tax schedules, and the
    # mode-specific consumption values are the only accepted PHEV energy
    # evidence. All three are optional and PHEV-scoped; a generic WLTP
    # combined value is never mapped as charge-sustaining or electric-mode
    # evidence, so a PHEV without them stays unsupported (fail closed).
    ("emissions.co2_wltp_weighted_combined_gpkm", ("emissions.co2_wltp_weighted_combined_gpkm",), False, "nonnegative_number"),
    ("energy.consumption_wh_km.real_world", ("energy.consumption_wh_km.real_world",), True, "positive_number"),
    ("energy.consumption_wh_km.wltp_combined", ("energy.consumption_wh_km.wltp_combined",), False, "positive_number"),
    # PHEV dual-energy evidence (PR #321 re-audit finding 5): a generic WLTP
    # combined value blends charge-depleting and charge-sustaining operation
    # and is never mapped as charge-sustaining or electric-mode evidence.
    # These mode-specific fields are optional and PHEV-only; a PHEV without
    # them stays unsupported in the engine (fail closed).
    ("energy.consumption_wh_km.electric_mode", ("energy.consumption_wh_km.electric_mode",), False, "positive_number"),
    ("extensions.fuel_consumption_l_100km.charge_sustaining", ("extensions.fuel_consumption_l_100km.charge_sustaining",), False, "positive_number"),
    ("extensions.fuel_consumption_l_100km.real_world", ("extensions.fuel_consumption_l_100km.real_world",), True, "positive_number"),
    ("extensions.fuel_consumption_l_100km.wltp_combined", ("extensions.fuel_consumption_l_100km.wltp_combined",), False, "positive_number"),
    # The mapped offer carries its market tag and currency so the engine's
    # offer selection (and the AT/EUR offer contract) sees the requested market.
    ("offers.0.country", ("offers.0.country", "offers.0.market",), False, "string"),
    ("offers.0.currency", ("offers.0.currency",), False, "string"),
    ("offers.0.purchase_price_excl_vat_eur", ("offers.0.purchase_price_excl_vat_eur",), True, "positive_number"),
    ("offers.0.list_price_minor", ("offers.0.list_price_minor",), False, "nonnegative_number"),
    ("provenance.confidence", ("provenance.confidence",), False, "string"),
)

BEV_ONLY = ("performance.electric_motor_continuous_power_w", "energy.consumption_wh_km.real_world")
PHEV_EVIDENCE_ONLY = (
    "emissions.co2_wltp_weighted_combined_gpkm",
    "energy.consumption_wh_km.electric_mode",
    "extensions.fuel_consumption_l_100km.charge_sustaining",
)
ICE_ONLY = ("performance.combustion_engine_power_w", "extensions.fuel_consumption_l_100km.real_world")
# The VAT-exclusive purchase price is the statutory NoVA base; only NoVA-liable
# powertrains require it (BEV is NoVA-exempt, so a gross-only offer stays
# calculation-ready and the selected acquisition basis decides which price is
# validated, PR #321 re-audit finding 3).
NOVA_BASE_ONLY = ("offers.0.purchase_price_excl_vat_eur",)
NOVA_LIABLE_POWERTRAINS = {"ice_petrol", "ice_diesel", "hev", "phev"}

#: Markets the adapter (and therefore the research operating mode) may serve.
#: Any other explicit market fails closed. ``None`` keeps the historical
#: unscoped behaviour for default-strict callers.
SUPPORTED_MARKETS = ("AT", "DE")
#: Evidence statuses that may support a research WLTP consumption fallback.
CONSUMPTION_EVIDENCE_QUALITIES = ("verified", "approximate")
#: Optional metadata whose owner-decision diagnostic is reported separately
#: from blocking evidence (it is dropped from the engine input, never mapped
#: without evidence, and never blocks an otherwise complete calculation).
OPTIONAL_METADATA_FIELDS = ("provenance.confidence",)


class AdapterError(RuntimeError):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise AdapterError("INVALID_INPUT") from exc


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _get(record: dict[str, Any], path: str) -> Any:
    current: Any = record
    for part in path.split("."):
        if isinstance(current, dict):
            current = current.get(part)
        elif isinstance(current, list) and part.isdigit() and int(part) < len(current):
            current = current[int(part)]
        else:
            return None
    return current


def _set(target: dict[str, Any], path: str, value: Any) -> None:
    parts = path.split(".")
    current: Any = target
    for index, part in enumerate(parts):
        is_last = index == len(parts) - 1
        if part.isdigit():
            # numeric segment: container must be a list (engine contract,
            # e.g. "offers.0.purchase_price_excl_vat_eur" -> offers: [ {...} ])
            if not isinstance(current, list):
                raise AdapterError("INVALID_INPUT")
            while len(current) <= int(part):
                current.append({})
            if is_last:
                current[int(part)] = value
                return
            current = current[int(part)]
        else:
            if is_last:
                current[part] = value
                return
            nxt = parts[index + 1]
            default: Any = [] if nxt.isdigit() else {}
            if not isinstance(current.get(part), type(default)):
                current[part] = default
            current = current[part]


def _valid_value(kind: str, value: Any) -> bool:
    if kind == "string":
        return isinstance(value, str) and bool(value.strip())
    if kind == "powertrain":
        return isinstance(value, str) and value in SUPPORTED_POWERTRAINS
    if kind == "date":
        if not isinstance(value, str):
            return False
        try:
            date.fromisoformat(value[:10])
        except ValueError:
            return False
        return True
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    if not math.isfinite(value):
        return False
    if kind == "positive_number":
        return value > 0
    if kind == "nonnegative_number":
        return value >= 0
    return False


def _field_provenance(record: dict[str, Any], engine_path: str, offer_index: int = 0) -> dict[str, Any]:
    annotations = record.get("field_provenance")
    annotation = None
    if isinstance(annotations, dict):
        annotation = annotations.get(engine_path)
        if not isinstance(annotation, dict) and offer_index and engine_path.startswith("offers.0."):
            annotation = annotations.get(f"offers.{offer_index}.{engine_path[len('offers.0.'):]}", None)
    if not isinstance(annotation, dict):
        annotation = {}
    price = record.get("price") if isinstance(record.get("price"), dict) else {}
    price_tier = price.get("price_tier")
    if engine_path == "offers.0.purchase_price_excl_vat_eur" and price_tier == "approximate":
        status = "approximate"
    elif annotation.get("status") in EVIDENCE_STATUSES:
        status = annotation["status"]
    else:
        status = "verified" if annotation.get("source_url") else "owner_decision_required"
    return {
        "status": status,
        "source_url": annotation.get("source_url") or price.get("source_url"),
        "source_date": annotation.get("source_date") or price.get("source_date"),
        "confidence": annotation.get("confidence") or price.get("confidence"),
        "price_tier": price_tier,
        "market": annotation.get("market") or price.get("market"),
        "vat_basis": annotation.get("vat_basis") or price.get("vat_basis"),
        "limitation": annotation.get("limitation"),
    }


def _normalize_market(country: Any) -> str | None:
    if not isinstance(country, str) or not country.strip():
        return None
    return country.strip().upper()


def _applicable_mandatory(engine_path: str, powertrain: str | None,
                          market: str | None = None,
                          research_operating: bool = False) -> bool:
    if engine_path == "performance.electric_motor_continuous_power_w":
        if powertrain != "bev":
            return False
        # Research operating mode only: the DE BEV engine path taxes on
        # permissible mass and never reads continuous power, so DE does not
        # require it. AT BEV motor tax does read it, so AT (and an unscoped
        # caller) keeps the requirement. Default strict mode always requires.
        return not (research_operating and market == "DE")
    if engine_path in BEV_ONLY:
        return powertrain == "bev"
    if engine_path in PHEV_EVIDENCE_ONLY:
        return powertrain == "phev"
    if engine_path in NOVA_BASE_ONLY:
        return powertrain in NOVA_LIABLE_POWERTRAINS
    if engine_path in ICE_ONLY:
        return powertrain in {"ice_petrol", "ice_diesel", "hev", "phev"}
    return True


def _select_offer_index(record: dict[str, Any], country: str | None) -> int:
    """Index of the first offer tagged with ``country`` (country or market).

    ``0`` when no country is requested or no offer carries the tag, which
    keeps the historical first-offer behaviour for unscoped callers.
    """
    if not isinstance(country, str) or not country.strip():
        return 0
    code = country.strip().upper()
    offers = record.get("offers")
    if not isinstance(offers, list):
        return 0
    for index, offer in enumerate(offers):
        if isinstance(offer, dict) and str(offer.get("country") or offer.get("market") or "").upper() == code:
            return index
    return 0


def _wltp_fallback_evidence(record: dict[str, Any], offer_index: int) -> tuple[bool, str | None]:
    """Whether evidence-backed WLTP combined consumption may be the research
    operating basis when genuine measured consumption is absent.

    Eligible only for a positive finite value whose per-field provenance is
    ``verified`` or ``approximate``. The value stays in its original
    ``wltp_combined`` field; it is never relabelled as measured real-world.
    """
    raw = _get(record, "energy.consumption_wh_km.wltp_combined")
    if not _valid_value("positive_number", raw):
        return False, None
    status = _field_provenance(record, "energy.consumption_wh_km.wltp_combined",
                                offer_index)["status"]
    return status in CONSUMPTION_EVIDENCE_QUALITIES, status


def adapt_record(record: dict[str, Any], country: str | None = None,
                 *, research_operating: bool = False) -> dict[str, Any]:
    """Produce a report for one record; never mutate the input.

    With ``country``, the mapped offer is the first offer tagged with that
    country or market, so a foreign-market offer never feeds another market's
    calculation (PR #321 re-audit finding 8). Without ``country`` the first
    offer is mapped, as before. An explicit market other than AT/DE fails
    closed in both modes.

    Default (strict) behaviour is unchanged for existing callers.
    ``research_operating=True`` is an explicit opt-in for research operating
    calculations only (DACH-010-R1):

    * genuine measured BEV consumption is preferred when present and
      evidence-backed;
    * where it is absent, positive finite evidence-backed WLTP combined
      consumption may serve as the disclosed operating basis -- it stays in
      ``wltp_combined`` and is never populated into ``real_world``;
    * present-but-invalid consumption (bool, NaN, infinity, zero, negative
      or non-numeric) still fails closed with no fallback masking it;
    * DE BEV operating calculations do not require continuous power (the DE
      engine path does not read it); AT BEV calculations still require it,
      and DE maximum permissible mass is still required.
    """
    market = _normalize_market(country)
    unsupported_market = market is not None and market not in SUPPORTED_MARKETS
    variant_id = record.get("variant_id") if isinstance(record, dict) else None
    if not isinstance(record, dict):
        return {
            "variant_id": variant_id, "accepted": False,
            "tco_input": None, "mapped_fields": [], "unmapped_fields": [],
            "missing_mandatory_inputs": ["record"], "approximate_fields": [],
            "unavailable_fields": [], "owner_decision_fields": [],
            "blocking_owner_decision_fields": [],
            "non_blocking_owner_decision_fields": [],
            "optional_metadata_diagnostics": [],
            "consumption_basis": None, "consumption_evidence_quality": None,
            "research_operating": bool(research_operating), "market": market,
            "unsupported_market": unsupported_market,
            "validation_failures": ["record must be a JSON object"],
            "provenance": [], "tco_calculated": False, "engine_invoked": False,
        }

    powertrain = _get(record, "identity.powertrain")
    offer_index = _select_offer_index(record, country)
    mapped: dict[str, Any] = {}
    provenance: list[dict[str, Any]] = []
    mapped_fields: list[str] = []
    unmapped: list[str] = []
    missing: list[str] = []
    approximate: list[str] = []
    unavailable: list[str] = []
    owner_decision: list[str] = []
    blocking_owner_decision: list[str] = []
    non_blocking_owner_decision: list[str] = []
    validation_failures: list[str] = []
    consumption_basis: str | None = None
    consumption_evidence_quality: str | None = None

    wltp_fallback_eligible = False
    wltp_fallback_status: str | None = None
    if (research_operating and not unsupported_market
            and isinstance(powertrain, str) and powertrain == "bev"
            and _get(record, "energy.consumption_wh_km.real_world") is None):
        # Fallback only where measured consumption is genuinely absent. A
        # present-but-invalid or unevidenced measured value stays a failure
        # and is never masked by the WLTP field.
        wltp_fallback_eligible, wltp_fallback_status = _wltp_fallback_evidence(
            record, offer_index)

    for engine_path, sources, mandatory, kind in FIELD_MAP:
        read_sources = sources
        if offer_index and engine_path.startswith("offers.0."):
            read_sources = tuple(source.replace("offers.0.", f"offers.{offer_index}.") for source in sources)
        raw = next((_get(record, source) for source in read_sources if _get(record, source) is not None), None)
        applicable = _applicable_mandatory(
            engine_path, powertrain if isinstance(powertrain, str) else None,
            market=market, research_operating=research_operating)
        if raw is None:
            unmapped.append(engine_path)
            if mandatory and applicable:
                if (engine_path == "energy.consumption_wh_km.real_world"
                        and wltp_fallback_eligible):
                    # Research operating fallback: the measured field stays
                    # unmapped; WLTP (mapped below in its own field) is the
                    # disclosed basis. Never populate real_world from WLTP.
                    consumption_basis = "wltp_combined_fallback"
                    consumption_evidence_quality = wltp_fallback_status
                else:
                    missing.append(engine_path)
            unavailable.append(engine_path)
            continue
        if not _valid_value(kind, raw):
            # Present-but-invalid always fails closed, including in research
            # mode: a corrupt measured (or WLTP) value is never masked by
            # falling back to the other field.
            validation_failures.append(f"{engine_path} has unsupported value")
            unmapped.append(engine_path)
            if mandatory and applicable:
                missing.append(engine_path)
            continue
        prov = _field_provenance(record, engine_path, offer_index)
        if prov["status"] == "owner_decision_required":
            owner_decision.append(engine_path)
            unmapped.append(engine_path)
            if mandatory and applicable:
                # Required blocking evidence: without an evidenced value the
                # calculation cannot run. Genuine unresolved evidence.
                blocking_owner_decision.append(engine_path)
                missing.append(engine_path)
            else:
                # Optional metadata / non-required field: the field is still
                # dropped from the engine input (fail closed for that field)
                # and reported, but it does not block the calculation. This
                # is the provenance.confidence diagnostic class.
                non_blocking_owner_decision.append(engine_path)
            provenance.append({"field": engine_path, **prov})
            continue
        if prov["status"] == "approximate":
            approximate.append(engine_path)
        if engine_path in ("energy.consumption_wh_km.real_world",
                           "extensions.fuel_consumption_l_100km.real_world"):
            consumption_basis = "measured_real_world"
            consumption_evidence_quality = prov["status"]
        elif (engine_path == "energy.consumption_wh_km.wltp_combined"
              and consumption_basis is None and wltp_fallback_eligible):
            consumption_basis = "wltp_combined_fallback"
            consumption_evidence_quality = prov["status"]
        _set(mapped, engine_path, raw)
        mapped_fields.append(engine_path)
        provenance.append({"field": engine_path, **prov})

    if unsupported_market:
        validation_failures.append(f"unsupported market: {market}")
    accepted = not missing and not validation_failures
    return {
        "variant_id": variant_id,
        "accepted": accepted,
        "tco_input": mapped if accepted else None,
        "mapped_fields": sorted(mapped_fields),
        "unmapped_fields": sorted(unmapped),
        "missing_mandatory_inputs": sorted(missing),
        "approximate_fields": sorted(approximate),
        "unavailable_fields": sorted(unavailable),
        # Legacy key kept with its original semantics (every field whose
        # evidence status is owner_decision_required) for existing callers.
        "owner_decision_fields": sorted(owner_decision),
        # DACH-010-R1 split: blocking evidence vs optional diagnostics.
        "blocking_owner_decision_fields": sorted(blocking_owner_decision),
        "non_blocking_owner_decision_fields": sorted(non_blocking_owner_decision),
        "optional_metadata_diagnostics": sorted(non_blocking_owner_decision),
        "consumption_basis": consumption_basis,
        "consumption_evidence_quality": consumption_evidence_quality,
        "research_operating": bool(research_operating),
        "market": market,
        "unsupported_market": unsupported_market,
        "validation_failures": sorted(validation_failures),
        "provenance": provenance,
        "tco_calculated": False,
        "engine_invoked": False,
    }


def generate(input_path: Path, *, research_operating: bool = False) -> dict[str, Any]:
    records = _read_json(input_path)
    if isinstance(records, dict):
        records = records.get("records")
    if not isinstance(records, list) or not all(isinstance(r, dict) for r in records):
        raise AdapterError("INVALID_INPUT")
    adapted = [adapt_record(record, research_operating=research_operating) for record in records]
    adapted.sort(key=lambda r: str(r.get("variant_id") or ""))
    return {
        "schema_version": 1,
        "artifact": "tco-adapter",
        "deterministic": True,
        "research_operating": bool(research_operating),
        "input_files": [{"path": str(input_path), "sha256": _sha256(input_path), "read_only": True}],
        "record_count": len(records),
        "accepted_count": sum(1 for r in adapted if r["accepted"]),
        "rejected_count": sum(1 for r in adapted if not r["accepted"]),
        "records": adapted,
        "catalog_writes": 0,
        "staging_writes": 0,
        "provider_calls": 0,
        "tco_calculations": 0,
        "business_rules_changed": False,
    }


def safe_report_path(path: Path, root: Path = ROOT) -> Path:
    resolved = path.resolve()
    for prefix in ((root / "catalog").resolve(), (root / "catalog/variants").resolve(),
                   (root / "staging").resolve()):
        if resolved == prefix or prefix in resolved.parents:
            raise AdapterError("UNSAFE_REPORT_PATH")
    allowed = ((root / "docs/research").resolve(), (root / "docs/operations").resolve())
    if not any(resolved == base or base in resolved.parents for base in allowed):
        raise AdapterError("UNSAFE_REPORT_PATH")
    return resolved


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--check", action="store_true", help="validate only; write nothing")
    parser.add_argument("--research-operating", action="store_true",
                        help="opt in to the DACH-010-R1 research operating mode "
                             "(WLTP fallback for BEV; DE continuous-power exemption)")
    args = parser.parse_args(argv)
    if args.check and args.report is not None:
        parser.error("--check must not be combined with --report")
    if not args.check and args.report is None:
        parser.error("--report is required unless --check is set")
    try:
        payload = generate(args.input, research_operating=args.research_operating)
        if args.report is not None:
            target = safe_report_path(args.report)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
                              encoding="utf-8")
    except AdapterError as exc:
        print(f"TCO_ADAPTER_BLOCKED: {exc.code}", file=sys.stderr)
        return 3
    print(json.dumps({
        "record_count": payload["record_count"],
        "research_operating": payload["research_operating"],
        "accepted_count": payload["accepted_count"],
        "rejected_count": payload["rejected_count"],
        "catalog_writes": payload["catalog_writes"],
        "tco_calculations": payload["tco_calculations"],
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
