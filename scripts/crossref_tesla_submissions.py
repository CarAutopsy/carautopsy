"""Cross-reference #281 (Qwen, PUBLIC_ONLY) vs #282 (DeepSeek, LOCAL_ONLY in NEXUS wrapper).

Reads both immutable blobs read-only from the local NEXUS-Intel-Hub/nexus clone
and produces a side-by-side comparison report at data/inventory/tesla_crossref_report.md.
Does NOT ingest #282 into carautopsy.db or consolidated_vehicle_inventory.json.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
NEXUS_LOCAL_REPO = Path(r"C:\Users\Architekt\Documents\GitHub\Projects\nexus-intel-hub")
ISSUES_CACHE = ROOT / "data/inventory/nexus_all_issues_cache.json"
OUT_REPORT = ROOT / "data/inventory/tesla_crossref_report.md"

COMPARE_FIELDS = (
    "battery_usable_kwh",
    "battery_gross_kwh",
    "dauerleistung_30min_kw",
    "peak_power_kw",
    "wltp_consumption_kwh_100km",
    "measured_consumption_kwh_100km_ecotest",
    "wltp_range_km",
    "measured_range_km",
    "dc_fast_charge_max_kw",
    "ac_onboard_charge_kw",
    "eigengewicht_kg",
    "eu_leergewicht_kg",
    "max_permissible_mass_kg",
)


def load_issue_json(issue_num: int) -> tuple[dict[str, Any], str]:
    issues = json.loads(ISSUES_CACHE.read_text(encoding="utf-8"))
    iss = next(i for i in issues if i["number"] == issue_num)
    body = iss["body"] or ""
    scope = "LOCAL_ONLY" if "LOCAL_ONLY" in body else ("PUBLIC_ONLY" if "PUBLIC_ONLY" in body else "UNKNOWN")
    m = re.search(r"Payload locator:\s*https://github\.com/[^/]+/[^/]+/blob/([0-9a-f]{40})/([^\s\r\n]+)", body)
    if not m:
        raise RuntimeError(f"No locator for #{issue_num}")
    txt = subprocess.run(
        ["git", "-C", str(NEXUS_LOCAL_REPO), "show", f"{m.group(1)}:{m.group(2)}"],
        capture_output=True, text=True, encoding="utf-8", check=True,
    ).stdout
    jm = re.search(r"```json\s*\n(.*?)```", txt, flags=re.S)
    if not jm:
        raise RuntimeError(f"No json block for #{issue_num}")
    return json.loads(jm.group(1)), scope


def prices_summary(cfg: dict[str, Any]) -> str:
    mps = cfg.get("market_prices") or []
    parts = []
    for mp in mps:
        pv = mp.get("price_value_eur")
        if pv is not None:
            parts.append(f"{mp.get('market', '?')} €{pv:,.0f}")
    return ", ".join(parts) or "—"


def main() -> int:
    qwen_data, qwen_scope = load_issue_json(281)
    ds_data, ds_scope = load_issue_json(282)

    q_by_id = {c["config_id"]: c for c in qwen_data.get("configurations", [])}
    d_by_id = {c["config_id"]: c for c in ds_data.get("configurations", [])}

    both_ids = sorted(set(q_by_id) & set(d_by_id))
    only_q = sorted(set(q_by_id) - set(d_by_id))
    only_d = sorted(set(d_by_id) - set(q_by_id))

    corroborated_rows = []
    conflict_rows = []

    for cid in both_ids:
        qc, dc = q_by_id[cid], d_by_id[cid]
        for fld in COMPARE_FIELDS:
            qv, dv = qc.get(fld), dc.get(fld)
            if qv is None and dv is None:
                continue
            if isinstance(qv, (int, float)) and isinstance(dv, (int, float)):
                if abs(float(qv) - float(dv)) <= 0.5:
                    corroborated_rows.append((cid, fld, qv, dv))
                else:
                    conflict_rows.append((cid, fld, qv, dv))
            elif qv is not None and dv is not None and qv != dv:
                conflict_rows.append((cid, fld, qv, dv))

    lines = [
        "# Tesla 10-Year Research Cross-Reference Report (`#281` Qwen vs `#282` DeepSeek)",
        "",
        "> [!IMPORTANT]",
        f"> - **NEXUS `#281` (Qwen):** `{qwen_scope}` · {len(q_by_id)} configurations — **ingested into `carautopsy.db`**.",
        f"> - **NEXUS `#282` (DeepSeek):** `{ds_scope}` in NEXUS intake receipt (internal JSON states `\"scope\": \"PUBLIC_ONLY\"`) · {len(d_by_id)} configurations — **held out of `carautopsy.db` / `PUBLIC_ONLY` outputs until owner confirms or re-scopes `#282` to `PUBLIC_ONLY`**.",
        "",
        "## 1. Coverage Summary",
        "",
        "| Metric | Count |",
        "|---|---:|",
        f"| Qwen `#281` configurations | {len(q_by_id)} |",
        f"| DeepSeek `#282` configurations | {len(d_by_id)} |",
        f"| Overlapping `config_id`s (both agents) | {len(both_ids)} |",
        f"| Qwen-only `config_id`s | {len(only_q)} |",
        f"| DeepSeek-only `config_id`s | {len(only_d)} |",
        f"| Corroborated field assertions (exact / ≤0.5 delta) | {len(corroborated_rows)} |",
        f"| Conflicting field assertions (>0.5 delta) | {len(conflict_rows)} |",
        "",
        "## 2. Field-Level Conflicts (Qwen vs. DeepSeek on Overlapping `config_id`s)",
        "",
        "| `config_id` | Field | Qwen (`#281`) | DeepSeek (`#282`) |",
        "|---|---|---:|---:|",
    ]
    for cid, fld, qv, dv in conflict_rows:
        lines.append(f"| `{cid}` | `{fld}` | {qv} | {dv} |")

    lines.extend([
        "",
        "## 3. Corroborated Overlapping Configurations",
        "",
        "| `config_id` | Qwen Prices | DeepSeek Prices | Matching Fields |",
        "|---|---|---|---|",
    ])
    for cid in both_ids:
        matches = [f for c, f, _, _ in corroborated_rows if c == cid]
        lines.append(f"| `{cid}` | {prices_summary(q_by_id[cid])} | {prices_summary(d_by_id[cid])} | {', '.join(matches) or '—'} |")

    lines.extend([
        "",
        "## 4. Agent-Unique Configurations",
        "",
        f"### Only in Qwen `#281` ({len(only_q)})",
        "",
    ])
    for cid in only_q:
        c = q_by_id[cid]
        lines.append(f"- `{cid}` — {c.get('model')} {c.get('generation')} {c.get('variant')} ({prices_summary(c)})")

    lines.extend([
        "",
        f"### Only in DeepSeek `#282` ({len(only_d)})",
        "",
    ])
    for cid in only_d:
        c = d_by_id[cid]
        lines.append(f"- `{cid}` — {c.get('model')} {c.get('generation')} {c.get('variant')} ({prices_summary(c)})")

    OUT_REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Cross-ref complete: both={len(both_ids)}, only_q={len(only_q)}, only_d={len(only_d)}, corroborated={len(corroborated_rows)}, conflicts={len(conflict_rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
