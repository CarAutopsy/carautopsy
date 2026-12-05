"""Parse passenger-car radial tyre markings for TCO input validation."""
import re
from typing import NamedTuple


class TyreSize(NamedTuple):
    width_mm: int
    aspect_ratio: int
    rim_inches: int
    load_index: int
    speed_symbol: str


_RADIAL = re.compile(
    r"([1-9][0-9]{2})/([1-9][0-9])\s*R\s*([1-9][0-9])"
    r"\s+([1-9][0-9]{1,2})\s*(A[1-8]|[B-HJ-NP-TV-Y])(?:\s+XL)?",
    re.ASCII | re.IGNORECASE,
)


def parse_tyre_size(marking):
    """Parse dimensions and service description, e.g. 205/55 R16 91V."""
    match = _RADIAL.fullmatch(marking.strip()) if isinstance(marking, str) else None
    if match is None:
        raise ValueError("Invalid passenger-car radial tyre size")
    width, ratio, rim, load, speed = match.groups()
    return TyreSize(int(width), int(ratio), int(rim), int(load), speed.upper())
