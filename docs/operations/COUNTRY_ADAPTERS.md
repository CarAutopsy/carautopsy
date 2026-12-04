# TCO country adapters

**Status:** Austria is the only registered country. This is a refactor with no change in behaviour: outputs and refusal messages are identical to `main` before the change.

## Layout

| Part | Location | Owns |
|---|---|---|
| Engine core | `scripts/tco_engine.py` | Horizon loop, energy, maintenance, insurance, tyres, inspection cost line, result shape, artifact freshness |
| Adapter contract | `engine/countries/base.py` (`CountryAdapter`, `CountryConfig`) | Pack loading, `validate_config`, `one_off_taxes`, `recurring_tax_monthly`, `assert_publishable`, `pack_label` |
| Shared helpers | `engine/countries/_statutory.py` | Fail-closed input readers (finite, non-negative), half-up rounding, tiered schedules |
| Austria | `engine/countries/at.py` (`AustriaAdapter`) | NoVA (one-off), motorbezogene Versicherungssteuer (monthly) |
| Registry | `engine/countries/__init__.py` (`get_adapter`) | Exact ISO alpha-2 codes; refuses unknown codes |
| Rates and sources | `country-packs/<CODE>/*.yaml` | Data only, evidenced and reviewed as data |

Every engine entry point takes an optional `country`, which defaults to `"AT"`:
- `load_country_config`
- `validate_config`
- `calculate_tco`
- `publication_metadata`
- `assert_tax_pack_publishable`

`tco_engine.nova` and `tco_engine.motor_monthly` remain importable for existing callers.

## Adding a country

1. Create `country-packs/<CODE>/` containing:
   - `manifest.yaml`
   - `taxes.yaml`, with `version` and `status: draft`
   - `defaults.yaml`
   - `inspections.yaml`
   - `sources.yaml`, with an official source and retrieval date for every rate
   - `tests/` golden vectors
2. Create `engine/countries/<code>.py` with a `CountryAdapter` subclass. Keep formulas in code and numbers in the pack. Fail closed: an unsupported class, year or powertrain raises `ValueError` and never falls back to a zero tax.
3. Register the class in `_ADAPTERS`.
4. Add `tests/test_<code>_tax_rules.py` with golden vectors taken from official worked examples or calculators.
5. Leave the publication gates unchanged. A draft pack cannot be published until the owner verifies it.

Result keys `nova_eur` and `motor_tax_monthly_eur` keep their Austrian names for artifact compatibility. Neutral names are left to the first non-AT country, so the web artifact can be versioned at the same time.
