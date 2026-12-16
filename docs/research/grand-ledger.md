# European BEV Grand Ledger

The Grand Ledger is a deterministic research projection over the existing
CarAutopsy catalogue, coverage manifests, FIRST100 ledgers and MOTOR ATLAS
normalizer. It reads local inputs and writes JSON to stdout. It has no production
storage, network client or TCO calculation path.

```sh
python -m scripts.grand_ledger --as-of 2026-12-05 --view coverage
python -m scripts.grand_ledger --as-of 2026-12-05 --view public-gaps
```

Keep the `internal` view and any `--review-register` input in the authorized
workspace. The public view is built from checked-in public family seeds and the
public-only subset of the separately curated review register. It emits known
family names, assignment codes, and enumerated gaps. It omits raw evidence,
source and decision references, internal intake metadata, and field values.
Supply a public ISO edition date if a reviewed market edition is eligible for
the public view. A correction depending on nonpublic evidence is excluded
from the public view with its dependent revisions.

## Evidence and identities

- The family key normalizes make and model and applies unambiguous aliases
  from the existing priority manifest. A configuration requires a generation,
  configuration key and model year. Unbound provider values stay observations.
- Market and edition scope availability, price and field evidence. Each
  assertion has an immutable content-derived identifier and a source SHA-256.
  Original and superseding assertions remain visible. Distinct content under
  one provider ID records a collision. Identical canonical content across
  receipts contributes one observation to the deduplicated count.
- A review register is an operator-curated local input. Populate it only with
  independently reviewed, source-bound assertions that the operator is
  authorized to handle. A provider confidence label never sets a field lock.
  The projection validates register structure. It does not authenticate
  reviewers, retrieve referenced sources or grant production approval.
- Field locks are scoped to configuration, market and edition. Conflicting
  assertions and expired sources reopen the gap. A reviewed supersession or
  reopen entry must link to prior evidence in the same scope and give a reason
  from the defined list. A new generation or edition gets a new scope.
- Registration ranking has separate FY2025 and common-period 2026 YTD views
  for EU27+EFTA+UK M1 BEVs. Missing or conflicting slots remain outstanding.
  A market may appear in the availability view independently of ranking.
  Unknown availability stays unknown.

The baseline links eligible family names to both existing FIRST100 inventory
and its superseding ledger. FIRST100 target ranks and sales hints are carried
as separate-context inventory only. The FOUNDRY lane continues to hold its
original receipts and dispositions. Imported batches that fail A26 or lack an
explicit M1 binding are quarantined. No candidate becomes production-verified
or TCO-ready through this projection.
