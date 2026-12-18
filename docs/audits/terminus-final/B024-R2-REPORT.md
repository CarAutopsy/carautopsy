# TERMINUS B024-R2 - Final Offer Attribution Repair

- Operation: TERMINUS B024-R2
- Agent: OpenCode 2
- Repository: https://github.com/CarAutopsy/carautopsy
- PR: https://github.com/CarAutopsy/carautopsy/pull/542 (draft)
- Branch: `fix/rosetta-europe-ii-terminus-b001`
- Start head: `543ac711aec081844f0707fee2d3b8b9808f27dd`

## 1. Offer review (64 modified offers)

Every offer carrying B023-applied metadata was verified against the archived
document bytes (all 144 B023 source documents located by SHA-256 in the local
restricted archive; PDF text extracted). Table headers, exact trim, power,
battery, market, model year, gross price and measurement context were checked;
numeric token matches alone were not accepted. Per-offer detail:
`offer_64_independent_review.csv`.

Result: 51 document-confirmed, 13 attribution mismatches or label notes:

| Finding | Evidence | Action |
|---|---|---|
| Dacia Spring Journey AT, offer 2 = 17.990 | AT list: Expression 17 990,00 / Journey 19 690,00 | metadata removed, staged |
| Skoda Elroq 60 DE = 37.890 | DE list row "Elroq 60 140 kW (190 PS)" vs config 150 kW | metadata removed, staged |
| Skoda Elroq 60 AT = 37.820 | AT list 140/190 kW vs config 150 kW | metadata removed, staged |
| Skoda Enyaq 60 AT = 43.980 / DE = 43.490 | lists state 140/190 kW vs config 150 kW | metadata removed, staged |
| Renault Scenic Techno 220 CR DE = 37.850 | URL is a Twingo page (content mentions Scenic) | URL provenance removed, staged |
| Renault Scenic Iconic AT (2 IDs x 2 offers) = 50.490 | value absent from Scenic E-Tech AT list | metadata removed, staged |
| Renault R5 Roland Garros AT, offer 1 = 34.890 | adjacent row Iconic Five 150 PS = 34.890; RG = 36.590 | metadata removed, staged; RG 36.590 retained |
| smart #5 BRABUS DE = 60.900 | attributed press article states no price | URL removed, staged |
| Tesla Model Y Standard DE = 39.990 | ADAC test page "Basismodell Standard (ab 39.990 Euro)" | retained as secondary source; trim label differs ("Hinterradantrieb" vs "Standard") |

Preserved without change: Leapmotor B05 AT (26.990 is `Aktionspreis`; basis stays
`promo_cash` and is excluded from UVP/calculation offer; financing amount 149 is
not a vehicle price), VW ID.3 Neo Style AT (48.490 is a documented "ab"
starting price on volkswagen.at), Tesla Model Y Standard (ADAC secondary
source, no OEM promotion), Renault Megane AT Esprit Alpine 41.490 and Skoda
Elroq/Enyaq document contents themselves.

No price or specification value was changed. Removals are recorded in each
configuration's non-blocking `offer_attribution_review` register. No readiness
hold was introduced: matrix membership is unchanged (44 AT+DE, 1 DE ready).

## 2. Price date audit (22 dates)

All 22 dates were verified in their documents as **revision dates**
("Datenstand" for Renault/Dacia, "Stand:" for Skoda, Leapmotor, Nissan), not
price effective dates ("Gültig ab" never carries a date; Skoda's "gültig ab
Importlager" is not a date). Each date was therefore reclassified:

- `price_date` restored to its previous value (None for all 22).
- `source_document_date` = the documented revision date, preserved separately.
- `date_classification` = SOURCE_DOCUMENT_DATE.

Effective dates confirmed: 0. Unsupported effective dates cleared: 22.
Detail: `price_date_22_review.csv`. No date was invented and month precision
was never converted to day precision.

## 3. Engineering verification

- Builder: `python scripts/consolidate_vehicle_inventory.py` exit 0 with preflight executed; 626 guarded rules (23 new B024R2 rules, all with derived preconditions).
- Two independent isolated rebuilds: JSON byte-equal to each other and to the committed candidate (`9b8dbddf6d2ff4a112eb670c0b49d93fd288fb1f5d3c9c892b316254d79c0484`); SQLite semantically equal (`3d569da9c82f5740fef9ee7cc43f9cd1c09cd90b215410e5b65cd0de684e3823`); physical DB bytes differ only by the ingestion timestamp; 0 FK violations; 1353 configurations; ID set equal.
- `python -m pytest tests/ -q`: 1868 passed, 0 failed, 43 skipped, 1494 subtests.
- `python -m unittest discover -s tests`: Ran 1841 tests, OK (skipped=21).
- Web: `node --test tests/` 94/94 passed; lint, typecheck, build exit 0; Playwright 2/2.
- New regression tests: `tests/test_offer_attribution_b024r2.py` (9 cases: wrong trim, wrong power, wrong model URL, adjacent table rows, promotional price never UVP, financing amount not a price, starting-price semantics, secondary-source classification, document-date vs effective-date, 37 staged assertions preserved).

## 4. Safeguards

Canonical IDs, historical observations, quarantines, the 37 staged technical
assertions, Tesla/G9L/Kia cleared fields and the B015 Kia correction are
preserved. No VERIFIED status, no human approval, no admission, no external
contact, no scope expansion. PR #542 stays draft and on hold.
