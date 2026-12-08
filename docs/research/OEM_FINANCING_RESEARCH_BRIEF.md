# Research Brief — OEM Financing & Leasing Offers (AT / DE)

## Agent prompt (copy-paste)

You are a research agent for CarAutopsy. Collect **currently active OEM financing and leasing offers for NEW cars** in **Austria (AT)** and **Germany (DE)**.

**Brands:** Tesla, Volkswagen, Skoda, BMW, Renault, Hyundai, Kia, BYD, XPeng, Peugeot, Volvo (add others only if time allows).

**Rules (strict):**
1. Official manufacturer or official manufacturer-bank websites only (e.g. brand site, VW Financial Services, BMW Bank). No brokers, forums, or aggregators.
2. Record only what the page states. If a value is not published, use `null`. Never estimate, average, or invent.
3. One JSON object per distinct offer (per model, market, offer type, customer type, term).
4. If a brand has no promo, add one record with `offer_type: "NO_PROMO_FOUND"`, the pages you checked in `source_url`, and everything else `null`.
5. Record `captured_at` (today's date) and the exact `source_url` of the page where the figures are visible.
6. Do not mix cash discounts/bonuses into financing records. Cash/dealer discounts go in `conditions` only as text.
7. Distinguish `apr_pct` (effective annual rate / Effektivzins) from `nominal_rate_pct` (Sollzins). Fill only what is published.
8. Prices incl. VAT (brutto) for PRIVATE, excl. VAT for BUSINESS. State which in `price_basis`.
9. Output: a single JSON array in `data/inventory/oem_financing_offers.json`. Do not edit any other file.

**Field reference**

| Field | Type | Notes |
|---|---|---|
| offer_id | string | `<market>.<make>.<model>.<yyyy-qN>.<type>-<term>` lowercase |
| make, model | string | as on the OEM site |
| config_id | string/null | our catalogue id if obvious, else null |
| market | `AT`/`DE` | |
| offer_type | `LOAN_PROMO` / `LEASE_PROMO` / `STANDARD_RATE` / `NO_PROMO_FOUND` | |
| customer_type | `PRIVATE` / `BUSINESS` | |
| apr_pct, nominal_rate_pct | number/null | percent, e.g. 0.99 |
| term_months | int/null | |
| down_payment_eur | number/null | |
| balloon_or_residual_eur | number/null | |
| annual_km_limit | int/null | |
| monthly_rate_eur | number/null | |
| price_basis | `gross`/`net`/null | |
| valid_from, valid_until | ISO date/null | |
| conditions | string/null | quote fine print (fees, delivery deadline, trade-in, etc.) |
| source_url | string | exact page |
| captured_at | ISO date | |
| evidence_status | `OFFICIAL_PAGE` / `UNVERIFIED` | |
| visibility | `PUBLIC_ONLY` | always |

## JSON example

```json
[
  {
    "offer_id": "at.tesla.model-3.2026-q4.lease-48",
    "make": "Tesla",
    "model": "Model 3",
    "config_id": null,
    "market": "AT",
    "offer_type": "LEASE_PROMO",
    "customer_type": "PRIVATE",
    "apr_pct": null,
    "nominal_rate_pct": 0.99,
    "term_months": 48,
    "down_payment_eur": 5000,
    "balloon_or_residual_eur": null,
    "annual_km_limit": 15000,
    "monthly_rate_eur": 349.0,
    "price_basis": "gross",
    "valid_from": "2026-10-01",
    "valid_until": "2026-12-31",
    "conditions": "EXAMPLE ONLY - replace with quoted fine print from the official page",
    "source_url": "https://www.tesla.com/",
    "captured_at": "2026-12-08",
    "evidence_status": "OFFICIAL_PAGE",
    "visibility": "PUBLIC_ONLY"
  },
  {
    "offer_id": "de.byd.dolphin.2026-q4.none",
    "make": "BYD",
    "model": "Dolphin",
    "config_id": null,
    "market": "DE",
    "offer_type": "NO_PROMO_FOUND",
    "customer_type": "PRIVATE",
    "apr_pct": null,
    "nominal_rate_pct": null,
    "term_months": null,
    "down_payment_eur": null,
    "balloon_or_residual_eur": null,
    "annual_km_limit": null,
    "monthly_rate_eur": null,
    "price_basis": null,
    "valid_from": null,
    "valid_until": null,
    "conditions": "No financing promo found on checked pages",
    "source_url": "https://www.byd.com/de",
    "captured_at": "2026-12-08",
    "evidence_status": "OFFICIAL_PAGE",
    "visibility": "PUBLIC_ONLY"
  }
]
```

The Tesla record is an illustrative placeholder, not real data. Agents must replace all values with what the official pages actually state.
