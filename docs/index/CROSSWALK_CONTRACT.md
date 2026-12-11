# Identity crosswalk contract (WO-1b)

Implemented by `scripts/identity_crosswalk.py`. It records the result of the exact
matcher (`scripts/canonical_config_resolution.py`); it does not match, and it does
not mint a `ca_id`. No real mappings exist yet.

| Field | Type | Rule |
|---|---|---|
| `snapshot_sha256` | 64 hex | Pinned inventory snapshot (D1a) |
| `config_id` | text | Identifier inside that snapshot; not permanent |
| `row_sha256` | 64 hex | Digest of the referenced row |
| `market` | text | Market the match was made for |
| `mapping_status` | text | See below |
| `ca_id` | text or null | Present only for `accepted` |
| `candidates` | list | Matched variant ids, sorted |

| Matcher result | `mapping_status` |
|---|---|
| `resolved` | `accepted` |
| `ambiguous` | `ambiguous` (never auto-selected) |
| `no_match` | `unresolved` |
| `quarantined` | `rejected` |
| anything else | not recorded (error) |

`superseded` (named in #357) applies when a later snapshot changes or removes the
referenced row. That transition belongs to WO-1c and is not implemented here.

Synthetic fixtures: `tests/test_identity_crosswalk.py`.
