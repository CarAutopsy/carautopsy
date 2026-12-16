# Grand Ledger integrity incident

NEXUS #224 explicitly retracts three S024 files. The retraction is binding for
use of those assertions, including the claim that Polestar 3 did not publish
30-minute motor power. Other S024 data remain on hold, including files the
submitter described as unaffected. Recorded counterclaims are separate
observations and cannot silently replace the originals.

The original intake wrappers remain pinned in their source repository.
The containment register records the declared payload digest and, where
available, the independently hashed wrapper. It records no restricted
payload content or source locators. A digest check establishes receipt
integrity. Source truth and exact applicability require independent review.

## Recovery and restoration

Add a new assertion with an independently reviewed value. The versioned
register binds the acceptance receipt to the field path, exact value,
canonical configuration identity, market, document edition and page or row,
measurement basis, artifact reference and SHA-256. Store the artifact under
`data/sources/` only where storage rights permit. An independent reviewer
must verify the actual artifact, page, vehicle, market, units and dependencies
before an owner-approved repository change adds an acceptance receipt.
Accepted receipts are initially empty.

Add revocations to the register with their exact source IDs and artifact
hashes. The gate rejects direct references and checks every acceptance
receipt’s dependency IDs against the same quarantine. Keep the prior
register entry and raw evidence. Restoration uses a new, independently
supported assertion and receipt. Producer-supplied status and source URLs
cannot approve an assertion.

The catalogue validator applies the claim gate to records asserting
verification or TCO readiness. Publication and the dashboard analysis
workflow require numeric evidence. The engine rejects known tainted claims
even in a draft calculation. Existing unmarked scenario inputs retain
their scenario semantics.

Run the deterministic regressions with
`python -m unittest discover -s tests -p test_field_provenance_acceptance.py -v`.
All fixtures are synthetic and the tests run without external source access.
