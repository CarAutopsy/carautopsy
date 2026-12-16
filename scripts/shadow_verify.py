#!/usr/bin/env python3
"""Verify a running shadow demo from the owner's machine (Windows, Linux, macOS): exact engine pin, inventory digest, Tesla catalogue,
and one live calculation that must reproduce the recorded FIRST FOUR figure. Exit code 0 only if every check passes. Standard library only."""
import argparse, json, sys, urllib.error, urllib.request

PIN = "edab39be54e2eb6d3b26ae64fddb82d298b1e362"
# carautopsy.db with one config_id per car for Tesla, BYD, XPeng, OMODA and JAECOO (consolidator IDENTITY_MERGE_MAKES)
# Re-pinned 2026-12-12 for the NEXUS #336 gap-closure ingestion (PR #368 delta): F06 curb/Eigengewicht
# separation, prose drivetrain normalization, Tang Flagship alias; Tesla baseline unchanged.
# Re-pinned 2026-12-13 for R-INT-018 (consolidator rerun after the digest regeneration): only
# ingestion_runs.run_id carries the build timestamp, so the DB bytes change on every consolidator
# run; every vehicle table is unchanged (consolidated_vehicle_inventory.json is byte-identical,
# sha256 12a4a980b0d4d72ba8bbbdec7f1def65f81b8c75ddb3a20920230f985a4572fd).
# Re-pinned 2026-12-13 for R-INT-023 (EU5 cleanup: scoped BEV fold, label normalisation,
# Vollhybrid -> HEV): sha256 of the committed data/inventory/carautopsy.db after the
# corrected consolidator rebuild (DB bytes change on every run via ingestion_runs.run_id).
# Re-pinned 2026-12-14 for R-INT-026 (round-8 Qwen ingest under the R-INT-025 pilot rules):
# 217 spec fills + 48 price observations across Renault / Skoda / VW / BMW / Mercedes-Benz BEV;
# no verified value changed and no configuration added or removed (DB bytes change on every
# consolidator run via ingestion_runs.run_id).
# Re-pinned 2026-12-14 for R-INT-027 (integrate #373 R-INT-020 hybrid/ICE ingest and
# #375 R-INT-022 BYD round-5 into the stack): sha256 of the committed
# data/inventory/carautopsy.db after the consolidator rebuild (DB bytes change on every
# consolidator run via ingestion_runs.run_id).
# Re-pinned 2026-12-14 for R-INT-028 (top-200 research batches 1-5, pilot mode): 322 configs
# added + 478 spec fills / 77 displacement assertions / 73 price observations across 25 makes;
# no config_id lost, no verified value changed, Tesla baseline intact (26). DB bytes change on
# every consolidator run via ingestion_runs.run_id.
# Re-pinned 2026-12-14 for R-INT-029 (top-200 research batches 6-7, pilot mode): 125 configs
# added across 20 makes + 86 spec fills / 11 displacement assertions / 17 price observations
# on 8 existing-config makes; no config_id lost, no verified value changed, Tesla baseline
# intact (26). DB bytes change on every consolidator run via ingestion_runs.run_id.
# Re-pinned 2026-12-14 for R-INT-030 (review fixes on PR #380: gateway-reported inventory
# digest check restored, own weight derived from curb only as DIN when the curb label says
# so, otherwise EU running order minus 75 kg; duplicate R-INT-020 block and duplicate
# market_status lines removed; final count printed): 234 derived own weights moved from
# curb to curb - 75 (+113 sibling inferences and 176 derived gross weights follow); no
# config_id lost, no verified value changed, Tesla baseline intact (26). DB bytes change
# on every consolidator run via ingestion_runs.run_id.
# Re-pinned 2026-12-14 for R-INT-031 (Renault 5 E-Tech canonical trims + official AT prices
# from the owner-supplied Renault Österreich Preisliste): the 13 overlapping R5 rows folded
# into 5 canonical MY2026 BEV FWD trims (Iconic Five and Roland Garros created from the
# Techno 150 hardware, marked inferred_from_sibling), one AT list-price observation per
# trim; no config_id lost (old ids in merged_from), no verified value changed outside the
# R5 consolidation, Tesla baseline intact (26). DB bytes change on every consolidator run
# via ingestion_runs.run_id.
# Re-pinned 2026-12-14 for R-INT-039 (derived drivetrains for 6 gap configs, BYD Atto 2
# FWD->RWD correction with the old value in evidence_flags, 3 powertrain fixes HEV/ICE/EREV
# so mislabelled rows leave the BEV lists); no config_id lost, Tesla baseline intact (26).
# Re-pinned 2026-12-14 for R-INT-043 (14 vetted AT list prices from official manufacturer
# sources, gap only through the R-INT-042 integration, basis ab / confidence research,
# provenance research:R-INT-043:<url>); no config_id lost, no verified value changed,
# Tesla baseline intact (26). DB bytes change on every consolidator run via
# ingestion_runs.run_id.
# Re-pinned 2026-12-15 for R-INT-044 (owner decision: BYD Atto 2 is front-wheel drive per
# the official BYD source; both byd.atto-2.* BEV configs set to FWD, provenance
# "official:R-INT-044:https://www.byd.com/sg/car/atto2", confidence official, no research
# flag; the R-INT-039 FWD->RWD correction removed and the R-INT-038 vetting rejection of
# the agent FWD fill lifted); no config_id lost, Tesla baseline intact (26). DB bytes
# change on every consolidator run via ingestion_runs.run_id.
# Re-pinned 2026-12-15 for R-INT-045 (owner decision: best deterministic price - a current
# config with no live AT list/ab prefill price takes the closest market's list price, DE
# first else IT, as its AT price: 353 DE / 0 IT / 653 none; new AT observations carry basis
# "bdp", source_market, the source price date, provenance "bdp:R-INT-045:<source>",
# confidence "bdp", needs_research; market_observations gains a nullable source_market
# column); no config_id lost, no real AT price touched, Tesla baseline intact (26). DB
# bytes change on every consolidator run via ingestion_runs.run_id.
# Re-pinned 2026-12-15 for R-INT-046 (copied-price audit: 9 copied AT prices replaced by
# the own trim price, 19 dropped (superseded with the audit reason, BDP fallback applies),
# 7 relabelled to basis "ab_model" - a model-level starting price that is never a prefill
# basis (shadow_pack.list_price_basis returns None); 2 relabel rows are stale no-ops (own
# R-INT-043 AT prices exist), 4 non-BEV rows skipped; spec fixes: BMW X5 i60 battery 141.2
# and BMW iX xDrive45 WLTP 58.9 cleared with needs_research, KGM Actyon powertrain BEV->HEV,
# Enyaq 60 weight pair flagged (payload 229 kg); BDP recomputed after the fixes: 365 DE /
# 0 IT / 660 none); no config_id lost, Tesla baseline intact (26). DB bytes change on every
# consolidator run via ingestion_runs.run_id.
# Re-pinned 2026-12-16 for OPERATION PRICE ATLAS B002-A/B002-B (official AT price
# observations added to the tracked research ledger, R-INT-031 Renault 5 rows keep one
# current owner-verified observation with official Renault provenance, B002-B duplicate
# equal-price rows superseded; no config_id lost, Tesla baseline intact (26)). DB bytes
# change on every consolidator run via ingestion_runs.run_id.
INVENTORY = "008427d29b15bc91c4c0b690cbda424ff8cdd29679f8aa9f48cd3ba39d500e02"  # PRICE ATLAS B002-C + EO3-02 SQLite canonical provenance reconciliation
# Re-pinned 2026-12-14 for R-INT-040 (derived FWD, gap only, for the Fiat 600e aggregate BEV
# row fiat.600.alle-trims-pop-icon-la-prima-sport-elettrica-54-kwh.bev, provenance
# "derived:R-INT-040:fiat.600e siblings state FWD"; Duster Expression Mild Hybrid 140 (MY26)
# powertrain corrected BEV->MHEV with the correction in evidence_flags; no other drivetrain
# changed, no config_id lost, Tesla baseline intact (26)). DB bytes change on every consolidator run via
# ingestion_runs.run_id.
# Re-pinned 2026-12-14 for R-INT-041 (one true Skoda duplicate folded: the old Strom
# Enyaq 85 SUV row into skoda.enyaq.85-suv.bev, old id in merged_from; 9 candidate pairs
# refused, printed with the reason: price > 3 %, Selection trim, SUV vs Coupe body, and the
# R-INT-034 current-generation rows that must keep their price-free / copied-hardware
# state; the copied Performance peak power (338 kW) cleared on the 2 pre-facelift Tesla
# Long Range AWD rows). 1764 -> 1763 configurations, no config_id lost, Tesla rows stay
# at 26.
# Re-pinned 2026-12-14 for R-INT-032 (Renault line-up AT from the official price lists,
# round 9): 14 overlapping Renault rows folded into canonical price-list configs, 23 created,
# 10 unmatched rows kept as market_status historical, 34 AT list-price observations across 12
# models; hybrids are HEV/MHEV/PHEV, the R-INT-031 Renault 5 rows stay verified/untouched; no
# config_id lost, no verified value changed, Tesla baseline intact (26). DB bytes change on
# every consolidator run via ingestion_runs.run_id.
# Re-pinned 2026-12-14 for R-INT-043 (14 vetted AT list prices, gap only, labelled
# research with needs_research); no config_id lost, Tesla baseline intact (26).
# Re-pinned 2026-12-15 for R-INT-044 (owner decision: BYD Atto 2 is front-wheel drive per
# the official BYD source; both byd.atto-2.* BEV configs set to FWD, provenance
# "official:R-INT-044:https://www.byd.com/sg/car/atto2", confidence official, no research
# flag; the R-INT-039 FWD->RWD correction removed and the R-INT-038 vetting rejection of
# the agent FWD fill lifted); no config_id lost, Tesla baseline intact (26). DB bytes
# change on every consolidator run via ingestion_runs.run_id.
# Re-pinned 2026-12-15 for R-INT-045 (owner decision: best deterministic price - a current
# config with no live AT list/ab prefill price takes the closest market's list price, DE
# first else IT, as its AT price: 353 DE / 0 IT / 653 none; new AT observations carry basis
# "bdp", source_market, the source price date, provenance "bdp:R-INT-045:<source>",
# confidence "bdp", needs_research; market_observations gains a nullable source_market
# column); no config_id lost, no real AT price touched, Tesla baseline intact (26). DB
# bytes change on every consolidator run via ingestion_runs.run_id.
# Re-pinned 2026-12-15 for R-INT-046 (copied-price audit: 9 replaced, 19 dropped, 7
# relabelled ab_model - never a prefill basis; 2 stale relabel no-ops, 4 non-BEV skipped;
# spec clears BMW X5 i60 battery / iX xDrive45 WLTP, KGM Actyon BEV->HEV, Enyaq 60 weights
# flagged; BDP recomputed: 365 DE / 0 IT / 660 none); no config_id lost, Tesla baseline
# intact (26). DB bytes change on every consolidator run via ingestion_runs.run_id.
# Re-pinned 2026-12-16 for OPERATION PRICE ATLAS B002-A/B002-B (official AT price
# observations added to the tracked research ledger, R-INT-031 Renault 5 rows keep one
# current owner-verified observation with official Renault provenance, B002-B duplicate
# equal-price rows superseded; no config_id lost, Tesla baseline intact (26)). DB bytes
# change on every consolidator run via ingestion_runs.run_id.
INVENTORY = "008427d29b15bc91c4c0b690cbda424ff8cdd29679f8aa9f48cd3ba39d500e02"  # PRICE ATLAS B002-C + EO3-02 SQLite canonical provenance reconciliation


def get(url):
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.load(r)


def post(url, body):
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--gateway", default="http://127.0.0.1:8800")
    ap.add_argument("--web", default="http://127.0.0.1:3199")
    a = ap.parse_args(argv)
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        ok &= bool(cond)
        print(("PASS " if cond else "FAIL ") + name + (f"  {detail}" if detail else ""))

    h = get(a.gateway + "/health")
    check("gateway is a shadow gateway", h.get("kind") == "SHADOW GATEWAY" and h.get("status") == "ok")
    check("engine commit is the pin", h["engine"]["engine_commit"] == PIN, h["engine"]["engine_commit"])
    # R-INT-030: compare the GATEWAY-REPORTED inventory digest with the pin (as the base
    # code did) so a wrong inventory served by the gateway/web fails here; the local repo
    # DB hash is kept in addition, never instead.
    check("inventory digest matches", h["inventory_sha256"] == INVENTORY, str(h.get("inventory_sha256", ""))[:16])
    import hashlib as _hs
    from pathlib import Path as _P
    _dbpath = _P(__file__).resolve().parents[1] / "data" / "inventory" / "carautopsy.db"
    _dbsha = _hs.sha256(_dbpath.read_bytes()).hexdigest()
    check("local repo DB digest matches", _dbsha == INVENTORY, _dbsha[:16])
    print("INFO  engine version", h["engine"].get("engine_version"), "| ledger/catalog revision", h["engine"].get("catalog_revision"),
          "| country packs", h["engine"].get("country_pack_status"))
    items = get(a.web + "/api/shadow/configs")["items"]
    tesla = [i for i in items if i["make"] == "Tesla"]
    check("26 Tesla cars discoverable (one config_id per car)", len(tesla) == 26, str(len(tesla)))
    check("all 26 estimable, no blocker", all(i["in_master"] for i in tesla))
    cfg = next(i for i in tesla if i["inventory_config_id"] == "tesla.model-y.juniper.standard-rwd.bev")
    body = {"ca_id": cfg["ca_id"], "market": "AT", "acknowledged_uncertain_inputs": True,
            "confirmed_fields": ["gross_price_eur", "own_weight_kg", "maximum_mass_kg", "continuous_power_kw", "consumption_kwh_100km"],
            "inputs": {"gross_price_eur": 39990, "own_weight_kg": 1906, "maximum_mass_kg": 2416, "continuous_power_kw": 114, "consumption_kwh_100km": 13.1},
            "scenario": {"registration_date": "2025-11-15", "ownership_start": "2026-12-15", "annual_km": 15000, "years": 4, "electricity_tariff": 0.30},
            "finance": {"type": "cash", "residual_pct": 50}}
    r = post(a.web + "/api/shadow/estimate", body)
    f = r["finance"]
    check("FIRST-03 Austria reproduces the recorded total 30,464.04", abs(f["completeTotalEur"] - 30464.04) < 0.005, str(f["completeTotalEur"]))
    check("monthly 634.67 and 0.51 per km", abs(f["monthlyEur"] - 634.67) < 0.005 and abs(f["eurPerKm"] - 0.51) < 0.005)
    check("all gateway consistency checks passed", len(r["consistency"]) == 9 and all(c["ok"] for c in r["consistency"]))
    check("answer is labelled unverified", "NOT VERIFIED" in r["receipt"]["label"])
    body["acknowledged_uncertain_inputs"] = False
    try:
        post(a.web + "/api/shadow/estimate", body)
        check("calculation without acknowledgement is refused", False)
    except urllib.error.HTTPError as e:
        check("calculation without acknowledgement is refused", e.code == 422, str(e.code))
    print("RESULT", "ALL CHECKS PASSED" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
