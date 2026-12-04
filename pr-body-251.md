## Summary

- Add 44 research-only Opel records for Germany from price lists dated 2026-12-01. The batch covers Corsa (10), Mokka (7), Frontera (8), Astra (5), Astra Sports Tourer (5), and Grandland (9). All records remain UNVERIFIED.
- Keep column-anchored VIN strings as source notes in `pricing.price_note`. All 44 structured `identity.order_code` fields are null. The mappings document the omitted Grandland PHEV 225 START and Frontera Electric 113 Extended ULTIMATE prices.
- A11 mapping v2 supersedes v1. The ledger records 12 distinct identity-key collisions as candidate links pending evidence and classifies COLL-04 as unverified cross-model technical similarity.
- The correction addendum contains 10 overlays. It downgrades three Grandland Electric 73-kWh prices to candidate row-order observations, separates listing date from verified production status, and records provenance gaps and intake restrictions. The Astra PHEV note overlays correct the component sum to 202 kW while retaining the documented 144 kW system rating. Three additional OPEN conflicts cover Frontera 30-minute power conversion, Mokka GSE battery basis, and Frontera seven-seat mass.
- The raw Git blob is 380,597 bytes with SHA-256 `ac7644433f563dd1aabaca0bbdff19cc31cb55a61768d5d5dddae3c60689395a`. The addendum preserves the raw records. The Opel source rights gate keeps the batch out of A11 intake and the catalog.

## Verification

- Run `python -m unittest discover -s tests -p test_motor_atlas_mistral_b006.py` for artifact digests, collision coverage, record references, and the review overlays.
