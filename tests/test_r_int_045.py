"""R-INT-045: best deterministic price (BDP) from the closest market (owner decision 2026-12-15).

A current config (not historical / not_sold_new / used_market_only) with NO live Austrian
list/ab prefill price gets the closest market's list price as its AT price: Germany first,
else Italy, picked with the same rules as the AT prefill. The new AT observation carries
basis "bdp", source_market, the source price date, provenance "bdp:R-INT-045:<original
provenance>", confidence "bdp" and needs_research. A config with a real AT price is never
touched, and the /configs price object carries basis, source_market and date.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import consolidate_vehicle_inventory as cvi  # noqa: E402
from shadow_gateway import Gateway  # noqa: E402
from shadow_pack import list_price_basis  # noqa: E402


def obs(value, basis, date="2026-11-01", market="DE", **extra):
    o = {"market": market, "currency": "EUR", "price_value": value, "price_basis": basis,
         "price_date": date, "kind": "list_price_observation", "source_id": "test"}
    o.update(extra)
    return o


def run(configs):
    inventory = {"configurations": configs, "summary": {}}
    cvi.r_int_045_integrate(inventory)
    return inventory


def bdp_of(config):
    return [m for m in config.get("market_observations") or [] if m.get("price_basis") == "bdp"]


class BdpIntegrationTests(unittest.TestCase):
    def test_real_at_price_is_never_replaced(self):
        c = {"config_id": "a.b.c", "market_observations": [
            obs(30000, "list", market="AT"), obs(28000, "uvp_gross", market="DE")]}
        run([c])
        self.assertEqual(bdp_of(c), [])
        self.assertEqual(len(c["market_observations"]), 2)
        self.assertEqual(c["market_observations"][0]["price_value"], 30000)

    def test_superseded_at_price_does_not_block_bdp(self):
        c = {"config_id": "a.b.c", "market_observations": [
            obs(30000, "superseded:list", market="AT"), obs(28000, "uvp_gross", market="DE")]}
        run([c])
        bdp = bdp_of(c)
        self.assertEqual(len(bdp), 1)
        self.assertEqual(bdp[0]["price_value"], 28000.0)
        self.assertEqual(bdp[0]["source_market"], "DE")

    def test_de_is_preferred_over_it(self):
        c = {"config_id": "a.b.c", "market_observations": [
            obs(27000, "uvp_gross", market="IT"), obs(28000, "uvp_gross", market="DE")]}
        run([c])
        bdp = bdp_of(c)
        self.assertEqual(len(bdp), 1)
        self.assertEqual((bdp[0]["price_value"], bdp[0]["source_market"], bdp[0]["price_date"]),
                         (28000.0, "DE", "2026-11-01"))
        self.assertEqual(bdp[0]["market"], "AT")
        self.assertEqual(bdp[0]["confidence"], "bdp")
        self.assertTrue(bdp[0]["needs_research"])
        self.assertTrue(bdp[0]["provenance"].startswith("bdp:R-INT-045:"))

    def test_it_is_used_when_no_de_price_exists(self):
        c = {"config_id": "a.b.c", "market_observations": [obs(27000, "list", market="IT")]}
        run([c])
        bdp = bdp_of(c)
        self.assertEqual(len(bdp), 1)
        self.assertEqual((bdp[0]["price_value"], bdp[0]["source_market"]), (27000.0, "IT"))

    def test_historical_configs_are_untouched(self):
        for status in ("historical", "not_sold_new", "used_market_only"):
            c = {"config_id": "a.b.c", "market_status": status,
                 "market_observations": [obs(28000, "uvp_gross", market="DE")]}
            run([c])
            self.assertEqual(bdp_of(c), [], status)

    def test_historical_and_promo_and_dealer_prices_never_qualify(self):
        c = {"config_id": "a.b.c", "market_observations": [
            obs(20000, "historical_list_price", date="2026-11-01", market="DE"),
            obs(21000, "observed_gross", market="DE"),
            obs(22000, "promo_cash", market="DE"),
            obs(23000, "leasing_rate", market="DE"),
            obs(24000, "dealer_stock_price", market="DE")]}
        inv = run([c])
        self.assertEqual(bdp_of(c), [])
        self.assertEqual(inv["summary"]["r_int_045"]["none"], 1)

    def test_prices_older_than_two_years_never_qualify(self):
        c = {"config_id": "a.b.c", "market_observations": [
            obs(28000, "uvp_gross", date="2024-11", market="DE"),
            obs(27000, "list", date="2025-01", market="IT")]}
        run([c])
        bdp = bdp_of(c)
        self.assertEqual(len(bdp), 1)
        self.assertEqual(bdp[0]["source_market"], "IT")

    def test_newest_source_wins_between_competing_de_prices(self):
        c = {"config_id": "a.b.c", "market_observations": [
            dict(obs(29000, "uvp_gross", date="2026-10-01", market="DE"), source_ids=["NEXUS #204"]),
            dict(obs(28000, "uvp_gross", date="2026-11-01", market="DE"), source_ids=["NEXUS #281"])]}
        run([c])
        self.assertEqual(bdp_of(c)[0]["price_value"], 28000.0)

    def test_competing_unnumbered_de_prices_yield_no_bdp(self):
        # The AT prefill (Gateway.price_refs) marks competing unnumbered prices ambiguous and
        # does not prefill; BDP must not resolve them either.
        c = {"config_id": "a.b.c", "market_observations": [
            obs(29000, "uvp_gross", date="2026-10-01", market="DE"),
            obs(28000, "uvp_gross", date="2026-11-01", market="DE")]}
        inv = run([c])
        self.assertEqual(bdp_of(c), [])
        self.assertEqual(inv["summary"]["r_int_045"]["none"], 1)

    def test_list_tier_beats_from_tier(self):
        c = {"config_id": "a.b.c", "market_observations": [
            obs(26000, "ab", date="2026-11-01", market="DE"),
            obs(28000, "uvp_gross", date="2026-10-01", market="DE")]}
        run([c])
        self.assertEqual(bdp_of(c)[0]["price_value"], 28000.0)


class BdpGatewayTests(unittest.TestCase):
    def test_bdp_is_a_prefill_basis(self):
        self.assertEqual(list_price_basis("bdp"), "bdp")

    def test_configs_price_object_carries_basis_market_and_date(self):
        side = {"observations": [
            {"market": "AT", "currency": "EUR", "price_value": 28000.0, "price_basis": "bdp",
             "price_date": "2026-11-01", "source_market": "DE"}]}
        ref = Gateway.price_refs(side, "AT")
        self.assertEqual(ref["prefill"], 28000.0)
        self.assertEqual(ref["basis"], "bdp")
        self.assertEqual(ref["source_market"], "DE")
        self.assertEqual(ref["date"], "2026-11-01")

    def test_plain_list_price_carries_no_source_market(self):
        side = {"observations": [
            {"market": "AT", "currency": "EUR", "price_value": 30000.0, "price_basis": "list",
             "price_date": "2026-11-01"}]}
        ref = Gateway.price_refs(side, "AT")
        self.assertIsNone(ref["source_market"])


if __name__ == "__main__":
    unittest.main()
