"""Registry of country adapters for the TCO engine.

Add a country by writing ``engine/countries/<code>.py`` with a
``CountryAdapter`` subclass, a ``country-packs/<CODE>/`` pack with golden test
vectors, and one entry in ``_ADAPTERS``.
"""
from .at import AustriaAdapter
from .base import CountryAdapter, CountryConfig
from .ch import SwitzerlandAdapter
from .de import GermanyAdapter

_ADAPTERS = {"AT": AustriaAdapter, "CH": SwitzerlandAdapter, "DE": GermanyAdapter}


def supported_countries():
    return tuple(sorted(_ADAPTERS))


def get_adapter(code):
    """Return the adapter for an ISO alpha-2 code; refuse unknown countries."""
    if not isinstance(code, str):
        raise ValueError(f"Country code must be a string; got {code!r}")
    adapter = _ADAPTERS.get(code)  # exact upper-case code; no normalisation
    if adapter is None:
        raise ValueError(
            f"No TCO country adapter for {code!r}; supported: {', '.join(supported_countries())}"
        )
    return adapter()


__all__ = ["CountryAdapter", "CountryConfig", "get_adapter", "supported_countries"]
