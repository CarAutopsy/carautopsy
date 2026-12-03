"""Provenance classes for every non-statutory cost assumption (issue #209, Packet B).

A pack value is never promoted to "verified" by the engine. Each cost default
carries a provenance entry; the engine reports the class per cost component so
that no published or displayed total can look verified when it is built from
unsourced defaults.

Classes, from strongest to weakest:

* ``STATUTORY``: set by statute; still subject to the tax-pack ``status``.
* ``MARKET_ESTIMATE``: an observed market figure with a source id and date.
* ``UNSOURCED_DEFAULT``: a placeholder assumption with no source.
* ``USER_ASSUMPTION``: entered by the user (frontend only; never in a pack).
"""
from datetime import date

STATUTORY = "STATUTORY"
MARKET_ESTIMATE = "MARKET_ESTIMATE"
UNSOURCED_DEFAULT = "UNSOURCED_DEFAULT"
USER_ASSUMPTION = "USER_ASSUMPTION"

PACK_CLASSES = (STATUTORY, MARKET_ESTIMATE, UNSOURCED_DEFAULT)
_RANK = {STATUTORY: 0, MARKET_ESTIMATE: 1, USER_ASSUMPTION: 2, UNSOURCED_DEFAULT: 3}


def weakest(*classes):
    """The least reliable class among ``classes``; a total inherits its weakest part."""
    return max(classes, key=lambda c: _RANK[c])


def validate_entries(doc, required_paths, label, source_ids=()):
    """Refuse a pack whose cost fields lack a well-formed provenance entry.

    ``doc["provenance"]`` maps a dotted field path to
    ``{"class": ..., "source_id": str|None, "observed": "YYYY-MM-DD"|None}``.
    A sourced class (STATUTORY, MARKET_ESTIMATE) needs a source id that the pack
    declares and an observation date; ``verified: true`` is never accepted in a
    pack entry, because promotion to verified is an owner decision outside packs.
    """
    entries = doc.get("provenance")
    if not isinstance(entries, dict):
        raise ValueError(f"Missing provenance block in {label}")
    known_sources = set(source_ids)
    for path in required_paths:
        entry = entries.get(path)
        if not isinstance(entry, dict):
            raise ValueError(f"Missing provenance for {label}: {path}")
        cls = entry.get("class")
        if cls not in PACK_CLASSES:
            raise ValueError(f"Invalid provenance class for {label}: {path}: {cls!r}")
        if "verified" in entry:
            raise ValueError(f"Provenance entries may not self-declare verification: {label}: {path}")
        source_id, observed = entry.get("source_id"), entry.get("observed")
        if cls == UNSOURCED_DEFAULT:
            if source_id is not None:
                raise ValueError(f"UNSOURCED_DEFAULT must not name a source: {label}: {path}")
            continue
        if not isinstance(source_id, str) or not source_id.strip():
            raise ValueError(f"{cls} requires a source_id: {label}: {path}")
        if known_sources and source_id not in known_sources:
            raise ValueError(f"Unknown provenance source {source_id!r}: {label}: {path}")
        try:
            date.fromisoformat(str(observed))
        except ValueError:
            raise ValueError(f"{cls} requires an ISO observed date: {label}: {path}") from None
    unknown = set(entries) - set(required_paths)
    if unknown:
        raise ValueError(f"Provenance for unknown {label} fields: {sorted(unknown)}")


def class_of(doc, path):
    return doc["provenance"][path]["class"]
