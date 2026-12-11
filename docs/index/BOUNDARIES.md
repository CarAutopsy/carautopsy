# Database boundaries (Canonical Index v2.1, #357)

| File | Role | Writers | Committed |
|---|---|---|---|
| `data/inventory/carautopsy.db` | research observations | research tooling only; the master tools open snapshots `mode=ro` and pin them by SHA-256 | as before |
| `data/master/carautopsy_master.sqlite3` | permanent identity, selected evidence, offers, lifecycle | `scripts/index_db.py`, `scripts/index_reconcile.py` (reviewed manifest), future authorised import tools | never |
| `data/index/carautopsy_index.sqlite3` | disposable selector projection | `scripts/build_canonical_index.py --index` | never |

Data flows one way: inventory → master (reviewed import manifest) → projections.
The master stores references (snapshot SHA-256, `config_id`, row digest), not copies
of observation rows. The row digest covers the `configurations` row only.

## Commands

    python scripts/index_db.py migrate --db data/master/carautopsy_master.sqlite3
    python scripts/index_db.py backup  --db data/master/carautopsy_master.sqlite3
    python scripts/index_db.py restore --db <master> --manifest <backup>.manifest.json
    python scripts/index_reconcile.py --master <master> --inventory <snapshot>
    python scripts/build_canonical_index.py --db <master> --out-dir <dir> --index <file>

## Identity and recovery

- `ca_id` is `ca.` plus a 12-digit issuance sequence, never derived from names.
- `ca_issuance` is append-only. Each number is also written and fsynced to
  `<master>.issuance` before the row commits. Keep that file with the master and
  copy it off the machine with the backups.
- Restore burns every number issued after the backup. If the log is missing it
  refuses until `--minimum-high-water` is given. If log, master and later
  manifests are all lost, only the operator knows that number.
- `ops` and `use` lock files beside the master serialise migrate, mint, backup and
  restore. Restore and migrate are refused while any `index_db.connect` connection
  is open. Programs opening the file directly are not covered.
- Evidence may cite a snapshot row only while it is accepted for the same `ca_id`;
  superseding the reference deselects it. Selection is per field and market.
- Inventory rows carry no field-level rights, so evidence citing a snapshot is at
  most `unknown` and cannot be published until such a binding exists.
- A missing or corrupt issuance log stops minting.
- Close every connection before restoring. The previous file is kept as
  `<master>.pre-restore`. Rollback of a migration is a restore; no down-migrations.
- Supersession names an active successor. Retired ids are never reactivated.

## Slug grammar

`make_slug`, `model_slug`, `generation_slug`, `variant_slug`: one or more of
`a-z 0-9 . -`. Slugs and `ca_id` are immutable. A rename is an alias or a new
configuration that supersedes the old one.

## What is authoritative

- `source_assertions`, not v2.0 `field_provenance`; `vehicle_identifiers`, not v2.0
  `vehicle_crosswalk` (both old tables are read-only history after migration, and
  legacy crosswalk rows are not converted).
- `production_interval`, not v2.0 `prod_from`/`prod_to`.
- Exported numbers come only from the selected assertion. The v2.0 numeric columns
  of `vehicle_config` are not exported.

## Export rules

- Public: rights `open`/`attribution`, an allowlisted licence, a source URL, not
  LOCAL_ONLY. Identity labels (make, model, trim, body, drivetrain) have no
  per-field rights and are exported as master identity.
- Internal: `--allow-internal`; LOCAL_ONLY also needs `--allow-local-only`.
- BEV, AT/DE, EUR, `list_cash`, exactly one current offer per market. No currency
  conversion. No registration date.
- Nothing is written under `catalog/`. A directory is replaced by two renames, so
  a reader can briefly find it absent; an interrupted run can leave a `.export-*` folder.
- `build()` remains the unchanged v2.0 library path and refuses a v2.1 master.

## Dependencies pinned for WO-1d

PR #354 is not merged. Nothing here imports it. WO-1d must pin head
`422f295fabf99bbe5b5dbb1325c7c3a348be906d` (or its merge) for:

| Item | Use |
|---|---|
| `engine/field_provenance.py` | binding names stored in `source_assertions`; the two measurement bases the exporter requires |
| `docs/index/CROSSWALK_CONTRACT.md`, `scripts/identity_crosswalk.py` | crosswalk rows feeding the import manifest (`status`, `ca_id`) |
| `engine/temporal.py` | reader of `identity.production` |
| `engine/market_offer.py` | offer selection; competing offers stay ambiguous |
| Tesla crosswalk fixtures | the 34 `no_match` identities stay unresolved |

## Open decisions

- v2.0 requires `vehicle_config.prod_from` (month) and `market_offer.valid_from`.
  Offers record `valid_from_basis`; a configuration with no evidenced start month
  cannot be created without a placeholder, so WO-1d must leave it unresolved until
  the owner decides (a table rebuild would remove the requirement).
- No production cutover: synthetic and shadow copies only.
