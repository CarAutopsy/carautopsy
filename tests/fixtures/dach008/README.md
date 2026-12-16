# DACH-008 portable test fixtures

Small, repository-relative fixtures used by `tests/test_dach008_de.py`.

- `mini_inventory.json` – two configuration records (one real Opel target shape,
  one synthetic brand/model) enough to exercise the generalized identity
  matcher without loading the full production inventory.
- `mini_observations.json` – DE and AT observation records used to prove that
  cross-market evidence is rejected and that unmatched identities never
  promote.

The fixtures contain no customer data, no prices from production systems and
no Windows-specific paths.
