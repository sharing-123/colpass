"""Unit rules checked against pint itself, on every pint unit and at random."""

import json
import math

import pint
import pyarrow as pa
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

import colpass as cp
from colpass import units as U
from colpass.passport import Passport

LINEAR = ["kg", "g", "lb", "oz", "tonne", "m", "ft", "inch", "km", "mile", "s", "h", "day", "Pa", "psi", "bar", "J",
          "kWh", "BTU", "W", "hp", "mol", "L", "gallon", "percent", "1", "m/s", "km/h", "USD", "kUSD", "USD/kg", "K"]
OFFSET = ["degC", "degF"]
unit = st.sampled_from(LINEAR)
number = st.floats(-1e6, 1e6, allow_nan=False).filter(lambda x: x == 0 or abs(x) > 1e-6)
settings.register_profile("colpass", deadline=None, max_examples=200)
settings.load_profile("colpass")


def close(a, b):
    return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)


def test_every_pint_unit_keeps_its_meaning_when_stored():
    ureg = U.registry()
    checked = 0
    for name in dir(ureg):
        try:
            u = ureg.parse_units(name)
        except Exception:
            continue
        assert U.parse(U.spell(u)) == u, name
        checked += 1
    assert checked > 500


@given(unit, unit)
def test_canonical_is_stable(a, b):
    text = U.multiply(U.canonical(a), U.canonical(b))
    assert U.canonical(text) == text


@given(st.sampled_from(LINEAR + OFFSET), st.sampled_from(LINEAR + OFFSET), number)
def test_conversion_matches_pint(a, b, x):
    q = U.registry().Quantity
    try:
        expected = q(x, U.parse(a)).to(U.parse(b)).magnitude
    except pint.DimensionalityError:
        with pytest.raises(cp.UnitMismatch):
            U.linear(a, b)
        return
    scale, shift = U.linear(a, b)
    assert close(x * scale + shift, expected)


@given(unit, unit)
def test_addition_is_allowed_exactly_when_units_agree(a, b):
    agree = U.parse(a) == U.parse(b)
    f = cp.tag(pa.table({"x": [1.0], "y": [2.0]}), {"x": a, "y": b})
    if agree:
        assert U.same((f["x"] + f["y"]).unit, a)
    else:
        with pytest.raises(cp.UnitMismatch):
            f["x"] + f["y"]


@given(unit, unit, number, number)
def test_products_match_pint(a, b, x, y):
    q = U.registry().Quantity
    f = cp.tag(pa.table({"x": [x], "y": [y]}), {"x": a, "y": b})
    out = f.assign(z=f["x"] * f["y"])
    expected = (q(x, U.parse(a)) * q(y, U.parse(b))).to_base_units()
    got = q(out.native["z"][0].as_py(), U.parse(out.units["z"])).to_base_units()
    assert got.units == expected.units and close(got.magnitude, expected.magnitude)


@given(st.sampled_from([("kg", "lb"), ("m", "ft"), ("degC", "degF"), ("J", "kWh")]), number, number)
def test_converting_before_or_after_the_mean_is_the_same(pair, x, y):
    a, b = pair
    f = cp.tag(pa.table({"x": [x, y]}), {"x": a})
    first = f.convert(x=b).agg(m=("x", "mean")).native["m"][0].as_py()
    last = f.agg(m=("x", "mean")).convert(m=b).native["m"][0].as_py()
    assert math.isclose(first, last, rel_tol=1e-9, abs_tol=1e-6)


@given(st.none() | unit, st.lists(st.text()), st.none() | st.text(min_size=1), st.lists(st.text()))
def test_passports_round_trip(u, source, text, rates):
    p = Passport(u, tuple(source), text, tuple(rates))
    assert Passport.decode(p.encode()) == p
    json.loads(p.encode())


def test_currencies_are_dimensions_of_their_own():
    assert len(U.CURRENCIES) > 150
    with pytest.raises(cp.CurrencyMismatch):
        U.linear("USD", "IDR")
    assert U.linear("kUSD", "USD") == (1000.0, 0.0)


@pytest.mark.parametrize("bad", ["", "  ", "banana", "70 kg", "kg +", "__import__('os')", None, 5, "((", "kg\x00"])
def test_bad_units(bad):
    with pytest.raises(cp.UnitError):
        U.canonical(bad)


def test_a_typo_gets_a_suggestion():
    with pytest.raises(cp.UnitError, match="kilogram"):
        U.canonical("kilogrm")


@pytest.mark.parametrize("log", ["dBm", "dB", "pH"])
def test_logarithmic_scales_are_not_added(log):
    f = cp.tag(pa.table({"x": [1.0], "y": [2.0]}), {"x": log, "y": log})
    if U.has_offset(U.canonical(log)):
        with pytest.raises(cp.UnitMismatch):
            f["x"] + f["y"]
