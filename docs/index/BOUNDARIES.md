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
  LOCAL_ONLY. This applies to numbers, offers, production intervals and every
  identity label; a label is emitted only if a selected assertion states exactly
  that value.
- Competing offers or intervals are judged before rights filtering.
- Records and the selector may carry an indicative price, labelled as such (see
  the WO-1d states below): an indicated price is never `confirmed_orderable`, and
  an observation is not routed to `indicative/` solely for lacking confirmed
  orderability. `confirmed_orderable` requires a stated start and end covering
  the export date, availability `orderable`, `list_cash`, EUR. Historical rows in `indicative/`
  keep every usable observation; their `confirmed_orderable` flag also requires `list_cash`, EUR,
  real validity dates and, when present, a real non-future observation date (`observed_at`).
- One record per market (AT, DE). BEV only. No currency conversion, no registration date.
- Internal: `--allow-internal`; LOCAL_ONLY also needs `--allow-local-only`.
- Nothing is written under `catalog/`. `<out>/CURRENT` names the active
  generation; read it with `index_publish.load`.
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

## Migrations and open points

- `0003` (owner GO 2026-12-11) rebuilds `vehicle_config` so `prod_from` may be NULL,
  only with `prod_span_status = 'unknown'`. No placeholder dates.
- `0004` adds `local_only` to offers and production intervals.
- `0008` is additive and recreates `trg_mo_dates_i` / `trg_mo_dates_u` with strict
  calendar validation. `0002` stays byte-identical to the merge base so existing
  masters keep their stored checksum; `0007` is reserved for the downstream
  `0007_fingerprint_ca_issuance.sql` migration. The runner applies pending migrations
  by version, so an existing master with `0008` applies a later `0007` cleanly.
- `market_offer.valid_from` is still required; `valid_from_basis` says whether it
  was stated or is only the observation date.
- No production cutover: synthetic and shadow copies only.

## WO-1d (OPERATION TRIDENT): five separate states, one trust authority

A selector row is one active BEV configuration in one market. Five facts are stored or derived **independently**;
none implies another.

| State | Meaning | Source |
|---|---|---|
| `discovered` | the configuration exists in the master | `vehicle_config` |
| `inventory_mapped` / `exact_identity` | accepted snapshot reference; accepted identifier row for this market | reconciliation, `vehicle_identifiers` |
| `commercial` | `confirmed_orderable` (stated current window and availability), `indicative` (dated price nothing contradicts), `none` | `market_offer` |
| `assumption_calculable` | an explicit-assumption (`/estimate-bev`, `USER_ASSUMPTION`) run is possible | BEV in AT or DE |
| `statutory_complete` | statutory fields present as selected assertions | `source_assertions` |
| `verified_eligible` | a CHRONOS gate verdict matches the record exported now (record digest, market, mode, artifacts and their bytes, mapped snapshots, register bytes, gate bytes) and every earlier state holds | recomputed on every build; a bare flag is not an input; 0 otherwise |

* Eligibility is computed in Python from stored facts, not stored and not a SQL view (deviation from the plan, which said "view").
* Orderability no longer gates calculation. An `indicative` price reaches the record, labelled; it is never `confirmed_orderable`.
* The master does **not** import CHRONOS. The authoritative gate (`engine/field_provenance.py`, pinned by digest in
  `scripts/index_evidence.py`) runs in the trial driver. There is no second trust authority: `evidence_artifacts` (migration
  0005) stores artifact hashes only, refuses assertions that cite an unregistered artifact, and accepts nothing.
* Receipts are only ever *proposed* (`index_evidence.write_proposal`). A reviewer other than the author adds them to the register.
* Artifact bytes stay local (`data/evidence-artifacts/`, git-ignored). Publication policy for manufacturer or club evidence is on HOLD.

### Findings against the pinned CHRONOS head (not changed here)

* The `BASIS` table has only AT-labelled values (`at_statutory_eigengewicht_kg`), so a DE verified own-weight claim cannot pass.
* The pinned register fails `_register_complete` (a retraction lists more source ids than hashes), so the gate refuses every verified
  claim until the register is repaired. The synthetic control pads a throwaway copy; the repository register is untouched.
* Statutory vs engineering mandatory fields: the adapter requires own weight, gross mass, continuous power, CO2, real-world
  consumption and powertrain/class for **DE** as well; whether each is statutory there is for the country-pack owner to confirm.
* Inventory ids (`...my2025.bev`) join technical configuration and model year (A5). Nothing is merged: all 34 Tesla `no_match` records stay.

### WO-1d corrections after the independent HOLD (T1-T5)

* **Rights inheritance (0006):** an assertion bound to an artifact is never more open or less local than the artifact, on INSERT and
  UPDATE; the exporter clamps again. Artifacts register as `unknown` and local-only. `bind_field` inherits; callers cannot widen.
* **Verification:** `build_selector_index` runs the pinned CHRONOS gate itself (clean declared pin enforced, gate digest checked) on the record it exports now; there is no verdict, flag or set input. `index_evidence.issue_verdict` is a diagnostic transcript only.
* **Offers:** offers that differ in anything but their id compete (as in the engine's `select_offer`); invalid or future dates price
  nothing. A freshness window for indicative prices is an owner policy decision and is not invented here.
* **Trial:** the driver HOLDs on any tree that is not the clean declared pin; the control hands the selector row's record to the engine;
  `register_with` refuses repository destinations and non-synthetic padding.

### Real vs synthetic verification (WO-1d)

* `build_selector_index(..., chronos_root=)` is the only path that can set `verified_eligible`. It binds to the declared pin's own tracked
  register and artifact root (`chronos_gate.PinnedGate`); no register, artifact root, flag or verdict can be supplied.
* `build_synthetic_selector_index` is test-only: its projection is marked `SYNTHETIC_TEST_ONLY`, `verified_eligible` stays 0, and the
  synthetic outcome lives in `synthetic_gate_result`. The synthetic gate refuses the real register.
* `current_selector_row` rebuilds at consumption and raises on a stale or synthetic projection.
* `exact_identity` requires an accepted identifier valid on the date, with an edition, that no other configuration also claims.

## OPERATION FINGERPRINT (R-IDENTITY-002): permanent identity registry and issuer trust boundary

### Identifier namespaces and isolation

- **Grandfathered permanent IDs (`ca.<12-hex>`):** The 476 active ROSETTA BEV configurations (`grandfathered_active`) and 6 historical/retired ROSETTA configurations (`retired_historical`) recovered from `rosetta_cars.csv` git history keep their original `ca_id`s unchanged.
- **New permanent IDs (`ca.v2.<12-dec>`):** Issued sequentially by `scripts/index_db.py:mint()` ONLY through the designated production issuer and recorded in `ca_issuance` plus `ca_identity_bindings`. Existing configurations resolve to their existing `ca_id` even when an authorized naming correction (`rename_binding`) updates `config_id`.
- **Reserved non-reusable pools:** Unissued legacy `merged_from` hashes (`reserved_legacy_do_not_reuse`, `282` non-overlapping hashes; historical overlap `ca.fa921c1d222a` preserved once as `retired_historical`) and published shadow IDs (`reserved_shadow_leaked`, `69` entries) are permanently registered so they can never be minted or activated as active configurations.
- **Ephemeral shadow IDs (`ca.tmp.<12-dec>`):** Shadow builds use `index_db.init_shadow()` + `mint_ephemeral()` against disposable databases (`master_mode = 'shadow'`) with zero access to permanent issuance sidecars or issuer authority. Production constraints (`0007_fingerprint_ca_issuance.sql`) and public exporters (`build_canonical_index.py`) reject `ca.tmp.*` fail-closed.

### Production issuer authorization and trust boundary

- **Designated production issuer host:** `architekt-vm-01` (no second host or pull-request environment may hold `policy_scope = 'production'`).
- **Machine-local authority artifact:** `<master>.issuer_authority.json` is never committed to git and must remain a regular non-symlink file owned by the service UID with POSIX permissions `0o600` binding:
  - `policy_scope` (`production` for `data/master/`, or `isolated_test` strictly outside `data/master/`)
  - `designated_host` (`socket.gethostname()`)
  - `machine_id_sha256` (SHA-256 of OS machine identity, e.g. `/etc/machine-id`; raw machine ID is never logged or committed)
  - `authorized_uid` and `authorized_user`
  - `master_path_realpath` (canonical resolved DB path, preventing copied-authority replay against a different path)
- **Trust-boundary limitations:** An adversary with local `root` access (or full physical VM clone + hostname/machine-id duplication + filesystem access as the service UID) could forge local OS checks. This boundary defends against accidental multi-host issuance, CI/PR jobs minting production IDs, world-readable key leakage, copied authority files across paths/machines, and unauthorized unprovisioned scripts. Cross-process exclusion uses SQLite `ops`/`use` locks around the authoritative SQLite store and append-only fsynced sidecars.

### Durable recovery, backup, and rollback

- Every backup (`index_db.backup`) versions the SQLite snapshot (`VACUUM INTO`), `<master>.issuance` high-water fence, and `<master>.bindings.jsonl` binding journal with SHA-256 manifests. Copy `<master>.issuance` and `<master>.bindings.jsonl` off-host alongside every backup.
- **Restore (`index_db.restore --manifest ... [--bindings-journal ...]`):** Recovers committed post-backup `(seq, ca_id, config_id)` bindings and authorized renames from durable sources (`--bindings-journal`, local `.bindings.jsonl`, or pre-restore DB), burns only genuine uncommitted reservation gaps, and updates `<master>.issuance`.
- **Fail-closed halt:** If post-backup sequence issuance occurred without recoverable binding records, `restore` burns the ambiguous sequence range and writes `fingerprint_meta['issuance_halted']`, halting all minting and renames until `index_db.recover_bindings --manifest ... --bindings-journal ...` (or `--acknowledge-burned-gaps` for verified empty gaps) completes cleanly.
- **Registry parity:** SQLite (`ca_issuance` + active `ca_identity_bindings`) on the designated issuer is authoritative; `data/master/ca_id_registry.jsonl` is a derived auditable snapshot verified/repaired only when strictly behind SQLite via `index_db.reconcile_registry`.
- **Migration `0007` rollback:** There are no down-migrations. Rolling back migration `0007` or a loader cutover restores the verified pre-migration backup (`index_db.restore --db <master> --manifest <pre-0007>.manifest.json`), which burns any post-backup sequences so no issued `ca_id` is ever reissued.
