"""Country-neutral, fail-closed helpers for statutory tax arithmetic.

Every helper takes the refusal-message prefix from the calling country adapter,
so each country keeps its own exact error wording.
"""
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
import math
import re

_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def validate_market_config(country, currency, *documents):
    """Refuse explicit market metadata that conflicts with the selected adapter."""
    for document in documents:
        if (document.get("country", country) != country
                or document.get("currency", currency) != currency):
            raise ValueError(f"TCO requires {country}/{currency} configuration")


def parse_iso_date(raw):
    """Parse a date (not datetime/bool) or strict YYYY-MM-DD string, else None."""
    if isinstance(raw, bool):
        return None
    if isinstance(raw, date) and not isinstance(raw, datetime):
        return raw
    if isinstance(raw, str):
        text = raw.strip()
        if _ISO_DATE_RE.fullmatch(text):
            try:
                return date.fromisoformat(text)
            except ValueError:
                return None
    return None


def is_finite_number(value):
    try:
        return math.isfinite(value)
    except (OverflowError, TypeError):
        return False


def required(mapping, path, label, prefix):
    value = mapping
    for key in path.split("."):
        if isinstance(value, dict):
            value = value.get(key)
        elif isinstance(value, list) and key.isdigit() and int(key) < len(value):
            value = value[int(key)]
        else:
            value = None
    if value is None or isinstance(value, bool):
        raise ValueError(f"{prefix}: missing {label}")
    return value


def required_number(mapping, path, label, prefix):
    """A statutory numeric input: a real, finite number. Fail closed otherwise.

    NaN and infinity must never reach tax arithmetic: comparisons with NaN are
    False and max(x, nan) returns x, so a NaN power, mass, CO2 or price would
    otherwise yield a plausible-looking tax instead of a refusal. Python's json
    accepts NaN/Infinity tokens, so catalog records can carry them. Strings are
    refused rather than coerced; the schema types these fields as numbers.
    Every statutory quantity here (power, mass, CO2, price) is physically
    non-negative, so a negative value is refused rather than clamped to a
    minimum taxable amount. Integers too large for a float are refused too.
    """
    value = required(mapping, path, label, prefix)
    try:
        finite = (not isinstance(value, bool) and isinstance(value, (int, float))
                  and math.isfinite(value))
    except OverflowError:
        finite = False
    if not finite:
        raise ValueError(f"{prefix}: {label} must be a finite number")
    if value < 0:
        raise ValueError(f"{prefix}: {label} must be non-negative")
    return float(value)


_ISO_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def first_registration_date(v, prefix):
    raw = required(v, "registration.first_registration_date",
                   "registration.first_registration_date", prefix)
    try:
        # Only a string: a plain YYYY-MM-DD date, or an ISO datetime with a
        # "T" separator. Junk after a valid date prefix, other separators and
        # numbers are refused rather than silently truncated or coerced.
        if not isinstance(raw, str) or not _ISO_DATE_RE.fullmatch(raw[:10]):
            raise ValueError
        if len(raw) == 10:
            parsed = date.fromisoformat(raw)
        elif raw[10] == "T":
            parsed = datetime.fromisoformat(raw.replace("Z", "+00:00")).date()
        else:
            raise ValueError
    except (TypeError, ValueError):
        raise ValueError(f"{prefix}: invalid registration.first_registration_date") from None
    return parsed.year, parsed


def round_half_up(value):
    return int(Decimal(str(value)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def tiered(amount, tiers, upper_key, rate_key):
    remaining = max(Decimal(0), Decimal(str(amount)))
    total = lower = Decimal(0)
    for tier in tiers:
        upper = tier.get(upper_key)
        rate = Decimal(str(tier[rate_key]))
        if upper is None:
            total += remaining * rate
            remaining = 0
            break
        upper = Decimal(str(upper))
        width = max(Decimal(0), upper - lower)
        applied = min(remaining, width)
        total += applied * rate
        remaining -= applied
        lower = upper
    if remaining > 0:
        raise ValueError("Tax tier schedule does not cover the taxable amount")
    return total


def anniversary(start, years):
    """Calendar anniversary; a 29 February anchor falls on 28 February in common years.

    This is a stated modelling assumption, not statute text (#209 case A6).
    """
    try:
        return start.replace(year=start.year + years)
    except ValueError:
        return start.replace(year=start.year + years, day=28)


def add_months(start, months):
    """Calendar month offset; a day missing in the target month clamps to its last day.

    Like ``anniversary``, a stated modelling assumption rather than statute text.
    """
    total = start.month - 1 + months
    year, month = start.year + total // 12, total % 12 + 1
    for day in (start.day, 30, 29, 28):
        try:
            return start.replace(year=year, month=month, day=min(start.day, day))
        except ValueError:
            continue
    raise ValueError(f"Cannot add {months} months to {start}")


def periodic_due_dates(anchor, start, end, intervals, add, prefix):
    """Modelled due dates of a periodic inspection in the half-open period ``[start, end)``.

    Due points are ``anchor`` advanced by the cumulative ``intervals`` with
    ``add(anchor, offset)``; the last interval repeats. Half-open counting is a
    modelling convention that attributes each due date to exactly one period;
    it does not say who is legally obliged or when the inspection takes place.
    """
    if start < anchor:
        raise ValueError(f"{prefix}: ownership starts before first registration")
    if end <= start:
        raise ValueError(f"{prefix}: empty ownership period")
    dates, offset, k = [], 0, 0
    while True:
        offset += intervals[min(k, len(intervals) - 1)]
        k += 1
        due = add(anchor, offset)
        if due >= end:
            return dates
        if due >= start:
            dates.append(due)

