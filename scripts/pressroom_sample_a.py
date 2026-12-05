"""PRESSROOM Sample A: a SYNTHETIC private-household report (PRESSROOM-H, first sample).

One invented car, three invented offers (cash, annuity loan, operating lease),
run through ``engine.finance`` and assembled with ``engine.report``. No vehicle
record, catalogue file, country-pack price or live data is read: every input
is declared here, provenance class SYNTHETIC. The output is labelled
SYNTHETIC, NOT_FOR_PUBLICATION and "ILLUSTRATIVE — NOT A BINDING QUOTATION".

Deterministic: ``generated_at`` and the engine commit are fixed constants, so
the same code gives byte-identical JSON and HTML.

Usage: ``python scripts/pressroom_sample_a.py [OUT_DIR]`` (default samples/pressroom).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine.finance import cash_purchase, lease, loan, vehicle_from_finance  # noqa: E402
from engine.report import modes as M  # noqa: E402
from engine.report import validate as V  # noqa: E402
from engine.report.assemble import finalize  # noqa: E402
from engine.report.render_html import render_html  # noqa: E402
from engine.report.series import comparisons, vehicle_series  # noqa: E402

GENERATED_AT = "2026-12-05T00:00:00Z"
ENGINE = {"commit": "64a4663b4fe32e2ee1e589104e1f6642934cbd8f", "version": "pressroom-sample-a"}
COUNTRY = "AT"
HORIZON_MONTHS = 48
ANNUAL_KM = 15000
HORIZON_KM = ANNUAL_KM * HORIZON_MONTHS // 12
IDENTITY = {"make": "Synthetic", "model": "Household Hatchback", "variant_name": None, "variant_id": None}

# Invented offer terms (integer cents / basis points). Not taken from any source.
SYN = {
    "cash_price": 3200000, "resale_value": 1750000, "down_payment": 500000,
    "nominal_rate": 499, "term_months": 48, "finance_fees": 30000,
    "monthly_rental": 39900, "refundable_deposit": 100000, "km_allowance": 60000,
    "excess_km_charge_per_km": 8, "wear_charge": 40000, "discount_rate": 300,
}
QUANTITY_UNITS = {"nominal_rate": "basis_points", "term_months": "months", "km_allowance": "km",
                  "discount_rate": "basis_points", "horizon_months": "months", "annual_km": "km_per_year"}
BASE_NAME = "sample-a-private-household"


def _input(name: str, value: int) -> dict:
    unit = QUANTITY_UNITS.get(name)
    return {"name": name, "kind": "quantity" if unit else "money", "value": value,
            "value_status": "present", "unit": unit or "cents", "required": True,
            "origin": "synthetic", "provenance_class": "SYNTHETIC", "evidence_ref": None,
            "evidence_status": "NOT_APPLICABLE"}


def build() -> dict:
    inputs = [_input(k, v) for k, v in sorted({**SYN, "horizon_months": HORIZON_MONTHS,
                                               "annual_km": ANNUAL_KM}.items())]
    gates = {"field_provenance_gate": "ABSENT", "country_pack_status": V.pack_status(V.ROOT, COUNTRY),
             "engine_readiness": "NOT_RUN"}
    mode, reasons = M.classify({"inputs": inputs, "geography": {"country": COUNTRY, "region_code": None},
                                "gates": gates, "engine": ENGINE, "country_pack_digest": None})
    common = {"horizon_months": HORIZON_MONTHS, "discount_rate_bp": SYN["discount_rate"]}
    offers = [
        ("sample-a-cash", cash_purchase(cash_price_cents=SYN["cash_price"],
                                        resale_cents=SYN["resale_value"], **common)),
        ("sample-a-loan", loan(cash_price_cents=SYN["cash_price"], down_payment_cents=SYN["down_payment"],
                               nominal_rate_bp=SYN["nominal_rate"], term_months=SYN["term_months"],
                               resale_cents=SYN["resale_value"], upfront_fees_cents=SYN["finance_fees"],
                               **common)),
        ("sample-a-lease", lease(down_payment_cents=SYN["down_payment"],
                                 monthly_rental_cents=SYN["monthly_rental"], term_months=SYN["term_months"],
                                 nonrefundable_fees_cents=SYN["finance_fees"],
                                 refundable_deposit_cents=SYN["refundable_deposit"],
                                 km_allowance=SYN["km_allowance"], km_driven=HORIZON_KM,
                                 excess_km_charge_per_km_cents=SYN["excess_km_charge_per_km"],
                                 wear_charge_cents=SYN["wear_charge"], **common)),
    ]
    vehicles = []
    if mode != V.BLOCKED:
        for vehicle_id, result in offers:
            vehicle = vehicle_from_finance(result, vehicle_id=vehicle_id, identity=IDENTITY, mode=mode,
                                           horizon_km=HORIZON_KM)
            vehicle["series"] = vehicle_series(result)
            vehicles.append(vehicle)
    report = {
        "generated_at": GENERATED_AT, "mode": mode, "mode_reasons": reasons,
        "verdict": {"status": "BLOCKED" if mode == V.BLOCKED else "NOT_RUN",
                    "reason": "synthetic sample; no benchmark to compare against",
                    "expected_cents": None, "actual_cents": None},
        "audience": "personal", "engine": ENGINE, "currency": "EUR",
        "geography": {"country": COUNTRY, "region_code": None},
        "horizon": {"months": HORIZON_MONTHS, "km": HORIZON_KM}, "gates": gates, "inputs": inputs,
        "country_pack_digest": None, "source_snapshots": [], "vehicles": vehicles,
        "limitations": [
            "Synthetic sample: the car, the prices and all offer terms are invented.",
            "Operating costs (energy, insurance, maintenance, tax) are not modelled in this sample.",
            "Economic cost adds the opportunity cost of paying earlier at the stated discount rate.",
            "Not a binding quotation; no real lender or lessor offer is represented.",
        ],
        "missing_inputs": [], "evidence": [],
        "labels": [V.ILLUSTRATIVE_LABEL, "SYNTHETIC", "NOT_FOR_PUBLICATION"],
    }
    if vehicles:
        report["comparisons"] = comparisons(vehicles)
    return finalize(report)


def json_text(report: dict) -> str:
    return json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True) + "\n"


def write(out_dir: Path) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    report = build()
    json_path, html_path = out_dir / f"{BASE_NAME}.json", out_dir / f"{BASE_NAME}.html"
    json_path.write_text(json_text(report), encoding="utf-8", newline="\n")
    html_path.write_text(render_html(report), encoding="utf-8", newline="\n")
    return json_path, html_path


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "samples" / "pressroom"
    for path in write(target):
        print(path.relative_to(ROOT) if path.is_relative_to(ROOT) else path)
