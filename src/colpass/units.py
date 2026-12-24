"""Unit arithmetic on strings, with pint doing the algebra."""

import difflib
from functools import lru_cache

# ISO 4217 codes in circulation. Each one is its own dimension, because no
# fixed factor connects two currencies.
CURRENCIES = frozenset(
    """AED AFN ALL AMD ANG AOA ARS AUD AWG AZN BAM BBD BDT BGN BHD BIF BMD BND BOB BRL BSD BTN
    BWP BYN BZD CAD CDF CHF CLP CNY COP CRC CUP CVE CZK DJF DKK DOP DZD EGP ERN ETB EUR FJD FKP
    GBP GEL GHS GIP GMD GNF GTQ GYD HKD HNL HTG HUF IDR ILS INR IQD IRR ISK JMD JOD JPY KES KGS
    KHR KMF KPW KRW KWD KYD KZT LAK LBP LKR LRD LSL LYD MAD MDL MGA MKD MMK MNT MOP MRU MUR MVR
    MWK MXN MYR MZN NAD NGN NIO NOK NPR NZD OMR PAB PEN PGK PHP PKR PLN PYG QAR RON RSD RUB RWF
    SAR SBD SCR SDG SEK SGD SHP SLE SOS SRD SSP STN SVC SYP SZL THB TJS TMT TND TOP TRY TTD TWD
    TZS UAH UGX USD UYU UZS VED VES VND VUV WST XAF XCD XOF XPF YER ZAR ZMW ZWG""".split()
)


class UnitError(ValueError):
    """Base class for every refusal colpass makes."""


class UnitMismatch(UnitError):
    """Two columns carry units that cannot meet in this operation."""


class CurrencyMismatch(UnitMismatch):
    """Two currencies met without an exchange rate and a date."""


@lru_cache(maxsize=1)
def registry():
    """Return the pint registry, built on first use since that takes a while."""
    import pint

    from pint.compat import upcast_type_map

    # Lets `quantity(5, "kg") - column` reach Column.__rsub__.
    upcast_type_map.setdefault("colpass.frame.Column", None)
    ureg = pint.UnitRegistry()
    for code in sorted(CURRENCIES):
        ureg.define(f"{code} = [currency_{code}]")
    return ureg


@lru_cache(maxsize=4096)
def parse(text):
    """Turn a unit string into a pint unit, or raise UnitError."""
    import pint

    if not isinstance(text, str) or not text.strip() or not text.isprintable():
        raise UnitError(f"A unit must be a printable, non-empty string, got {text!r}. Use '1' for a ratio.")
    try:
        return registry().parse_units(text)
    except (pint.PintError, ValueError, TypeError, AttributeError, SyntaxError) as exc:
        near = difflib.get_close_matches(text, dir(registry()), n=1, cutoff=0.8)
        hint = f" Did you mean {near[0]!r}?" if near else ""
        raise UnitError(f"{text!r} is not a unit colpass can read.{hint}") from exc
    except Exception as exc:  # the tokenizer leaks its own error types
        raise UnitError(f"{text!r} is not a unit colpass can read.") from exc


@lru_cache(maxsize=4096)
def canonical(text):
    """Return the one spelling colpass stores for a unit."""
    return spell(parse(text))


def spell(unit):
    short = f"{unit:~C}" or "1"
    try:
        if parse(short) == unit:
            return short
    except UnitError:
        pass
    return f"{unit:C}"


@lru_cache(maxsize=4096)
def has_offset(text):
    """True for scales whose zero is arbitrary, such as degC, and for log scales."""
    import pint

    try:
        return registry().Quantity(0.0, parse(text)).to_base_units().magnitude != 0
    except (pint.PintError, ValueError, ZeroDivisionError):
        return True


@lru_cache(maxsize=4096)
def difference_unit(text):
    """The unit of a gap between two readings on an offset scale."""
    if not has_offset(text):
        return text
    try:
        return spell(registry().parse_units(f"delta_{parse(text):C}"))
    except Exception as exc:
        raise UnitMismatch(f"Readings in {text} cannot be subtracted, the scale is not linear.") from exc


def same(a, b):
    return a == b or parse(a) == parse(b)


def currencies(text):
    # kUSD and USD are the same money, so the dimension is read, not the name.
    return {d for d in parse(text).dimensionality if d.startswith("[currency_")}


def is_currency_clash(a, b):
    """True when the two would be compatible if all money were one money."""
    ca, cb = currencies(a), currencies(b)
    return ca != cb and bool(ca) and bool(cb)


@lru_cache(maxsize=4096)
def linear(a, b):
    """Return (scale, shift) so that y = x * scale + shift takes a to b."""
    ureg = registry()
    ua, ub = parse(a), parse(b)
    if is_currency_clash(a, b):
        raise CurrencyMismatch(f"{a} to {b} needs an exchange rate and its date.")
    if ua.dimensionality != ub.dimensionality:
        raise UnitMismatch(f"{a} cannot be converted to {b}, they measure different things.")
    if not has_offset(a) and not has_offset(b):
        return float(ureg.Quantity(1.0, ua).to(ub).magnitude), 0.0
    scale = ureg.Quantity(1.0, parse(difference_unit(a))).to(parse(difference_unit(b))).magnitude
    shift = ureg.Quantity(0.0, ua).to(ub).magnitude
    return float(scale), float(shift)


def multiply(a, b, power=1):
    """Unit of a * b**power."""
    for u in (a, b):
        if has_offset(u):
            raise UnitMismatch(
                f"{u} has an arbitrary zero, so multiplying or dividing it has no meaning. "
                f"Convert to an absolute unit first, for a temperature that is K."
            )
    return spell(parse(a) * parse(b) ** power)


def add(a, b, sign=1):
    """Unit of a + b or a - b. Raises UnitMismatch when there is none."""
    oa, ob = has_offset(a), has_offset(b)
    if not oa and not ob:
        if same(a, b):
            return a
    elif oa and ob:
        if same(a, b):
            if sign < 0:
                return difference_unit(a)
            raise UnitMismatch(f"Two readings in {a} cannot be added, only subtracted or averaged.")
    elif oa and same(difference_unit(a), b):
        return a
    elif ob and sign > 0 and same(difference_unit(b), a):
        return b
    raise UnitMismatch(f"{a} and {b} do not match.")


def aggregate(unit, how):
    """Unit of an aggregate over a column in `unit`."""
    if how in ("count", "n_unique"):
        return "1"
    if unit is None:
        return None
    if how == "sum" and has_offset(unit):
        raise UnitMismatch(f"Readings in {unit} cannot be summed. Take the mean, or convert first.")
    if how == "std":
        return difference_unit(unit)
    if how == "var":
        return spell(parse(difference_unit(unit)) ** 2)
    return unit
