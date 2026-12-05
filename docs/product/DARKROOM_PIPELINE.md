# OPERATION DARKROOM — private photo acquisition and owner review (issue #296)

Status: PRIVATE INTERNAL PROTOTYPE. Implements tooling for the OPTICS v0.1 standard proposed in
PR #297 without changing it. No publication, no runtime activation, no image binaries in git.

## Workspace (outside every repository)

`%USERPROFILE%\Documents\CarAutopsy-OPTICS\` (override with `DARKROOM_WORKSPACE`):

| folder | content |
|---|---|
| `00_Manifests` | SUBMISSIONS, CANDIDATE_PLAN, DOWNLOAD_CHECKPOINT, PHOTO_ASSET_MANIFEST, DOWNLOAD_RECEIPT, DUPLICATE_REGISTER, OWNER_REVIEW_QUEUE, MISSING_VIEWS_REGISTER, DARKROOM_EXECUTION_REPORT |
| `01_Originals` | byte-exact downloads `DR-<12 hex>__<sha256[:16]>.<ext>` |
| `02_Quarantine` | rejected payloads (HTML posing as image, truncated, corrupt) |
| `03_Restricted` | reserved; restricted URLs are recorded, never fetched around |
| `04_Normalized/*` | master 2400x1600 PNG + WebP 1600/1200/600 — empty until owner approval |
| `05_Review`, `06_Calibration` | owner exports, local calibration inputs |
| `07_Audit_Reports` | AUDIT_REGISTER.md and reviewer outputs |
| `08_Missing_Assets` | MISSING_VIEWS_REGISTER copy |
| `Review_Gallery.html` | owner inspection gallery (open directly via file://) |

## Commands

```
python -m scripts.darkroom.run_darkroom intake --nexus <nexus checkout> --issues 256-266
python -m scripts.darkroom.run_darkroom plan
python -m scripts.darkroom.run_darkroom download --limit 10     # bounded trial
python -m scripts.darkroom.run_darkroom download                # resumable; DEFERRED items retried later
python -m scripts.darkroom.run_darkroom register                # manifests, duplicates, gallery
python -m scripts.darkroom.run_darkroom sanitize --out reports/darkroom/DARKROOM_SANITIZED_SUMMARY.json
```

## Rules enforced in code

- NEXUS payload = stripped text after `## Raw sanitized response`; SHA-256 must match the issue or the
  payload is not used. Scope other than `PUBLIC_ONLY` is treated as LOCAL_ONLY (fail closed).
- Downloader: stdlib `urllib`, ≤4 workers, one request at a time per host plus a delay, robots.txt read
  with the tool's own User-Agent (401/403 on robots.txt = RESTRICTED), 401/403/451 or login redirects =
  RESTRICTED, ≤3 retries with backoff, 429/503 `Retry-After` honoured (long waits => DEFERRED and the
  host is paused), size cap, magic bytes + MIME + full Pillow decode + dimensions, containment-checked
  deterministic paths, SHA-256 of the untouched bytes, checkpoint after every item.
- Commons `File:` pages resolve to originals with the public Wikimedia md5 path scheme (no API call;
  Commons robots.txt disallows `/w/api.php`).
- Identity: submission claims are copied verbatim with their source issue; nothing is inferred for trim,
  market or model year. Pilot slots require explicit trim evidence and reject Performance/RS/GTI/GT-Line
  and other trims (see `core.PILOT`).
- Gallery: one HTML file, CSP `connect-src 'none'`, no CDN; decisions in localStorage keyed by
  `asset_id:sha256`, JSON export/import, HASH_MISMATCH flag; nothing is pre-approved.
- Calibration (`calibration.py`): uniform scale only, one common px/mm, side → length, front/rear → width
  with explicit mirror convention, three-quarter = DISPLAY_ONLY, mirrored images rejected, height
  secondary check within 2 %. `normalize_image` refuses assets without an owner approval bound to the
  SHA-256. Tested on synthetic images only.

Tests: `python -m unittest tests.test_darkroom` (T01–T30 plus 26b/26c, offline, 127.0.0.1 test server).

## Expansion (owner GO 2026-12-05)

`targets` builds the family list (FIRST100 ledger + catalog + submissions, deduplicated). `discover` follows ONE hop from submitted gallery/category/press pages (robots.txt, rate limit, redirect checks). Discovered links are downloaded only from hosts in `DISCOVERY_DOWNLOAD_HOSTS` (Wikimedia originals; Kia and VW press after a terms review) and only when they match a target family; all other hosts are recorded as `DISCOVERED_TERMS_NOT_VERIFIED` or `NOT_OEM_SKIPPED`. `download` processes the list in batches (pilot first, then by manufacturer) and pauses if the workspace exceeds 20 GB or free disk space falls below 30 GB. `register` writes per-target coverage (COMPLETE_8_VIEWS / PARTIAL / SOURCES_NOT_DOWNLOADED / NEEDS_SOURCE) and copies the best original per family/view to `09_For_Adobe/<make>_<model>/<VIEW>_<asset_id>.<ext>`. Owner cut-outs go to `10_Adobe_Returns/`.
