import re
import warnings

import pytest

import colpass as cp


@pytest.fixture
def a(make):
    return make({"id": [1, 2], "weight": [10.0, 20.0]}, {"weight": "kg"}, "a.parquet")


@pytest.fixture
def b(make):
    return make({"id": [3, 4], "weight": [1.0, 2.0]}, {"weight": "lb"}, "b.parquet")


def test_concat_refuses_and_names_everything(a, b):
    with pytest.raises(cp.UnitMismatch) as e:
        cp.concat([a, b])
    for piece in ("'weight'", "kg", "lb", "a.parquet", "b.parquet", "0.45359237"):
        assert piece in str(e.value)


def test_the_advice_in_the_error_works(a, b, rows):
    with pytest.raises(cp.UnitMismatch) as e:
        cp.concat([a, b])
    call = re.search(r"convert\(weight='kg'\)", str(e.value)).group()
    out = cp.concat([a, eval("b." + call)])
    assert rows(out)[2] == (3, pytest.approx(0.45359237))
    assert out.passports["weight"] == cp.Passport("kg", ("a.parquet", "b.parquet"))


def test_concat_agrees_quietly(a, rows):
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        out = cp.concat([a, a])
    assert out.units["weight"] == "kg" and len(rows(out)) == 4


def test_concat_with_an_unlabelled_column_warns_and_forgets(a, make):
    c = make({"id": [5], "weight": [9.0]}, source="c.parquet")
    with pytest.warns(cp.UnknownUnitWarning, match="c.parquet") as w:
        out = cp.concat([a, c])
    assert out.units["weight"] is None
    assert out.passports["weight"].source == ("a.parquet", "c.parquet")
    assert w[0].filename == __file__


def test_concat_matches_by_name_not_position(a, rows):
    out = cp.concat([a, a.select("weight", "id")])
    assert rows(out) == [(1, 10.0), (1, 10.0), (2, 20.0), (2, 20.0)]


def test_concat_checks_the_third_frame_too(a, b):
    with pytest.raises(cp.UnitMismatch, match="b.parquet"):
        cp.concat([a, a, b])


def test_concat_finds_a_mismatch_hidden_behind_an_unlabelled_frame(a, b, make):
    c = make({"id": [5], "weight": [9.0]})
    with pytest.raises(cp.UnitMismatch):
        cp.concat([c, a, b])


def test_concat_different_columns(a):
    with pytest.raises(ValueError, match="id"):
        cp.concat([a, a.select("weight")])


def test_select_drop_rename_filter(a, rows):
    assert a.select("weight").units == {"weight": "kg"}
    assert a.drop("weight").columns == ["id"]
    r = a.rename({"weight": "mass"})
    assert r.passports["mass"] == a.passports["weight"]
    f = r.filter(r["mass"] > 15)
    assert rows(f) == [(2, 20.0)] and f.units["mass"] == "kg"


def test_rename_can_swap_two_names(make, rows):
    f = make({"x": [1.0], "y": [2.0]}, {"x": "kg", "y": "m"}).rename({"x": "y", "y": "x"})
    assert f.units == {"y": "kg", "x": "m"} and rows(f) == [(1.0, 2.0)]


def test_arithmetic_values_and_units(make, rows):
    f = make({"m": [2.0], "n": [4.0], "s": [8.0]}, {"m": "kg", "n": "kg", "s": "s"})
    out = f.assign(add=f["m"] + f["n"], sub=f["m"] - f["n"], mul=f["m"] * f["s"], div=f["s"] / f["m"], two=2 * f["m"])
    assert rows(out) == [(2.0, 4.0, 8.0, 6.0, -2.0, 16.0, 4.0, 4.0)]
    assert [out.units[c] for c in ("add", "sub", "mul", "div", "two")] == ["kg", "kg", "kg*s", "s/kg", "kg"]


def test_reflected_operators_keep_their_order(make, rows):
    f = make({"r": [2.0]}, {"r": "1"})
    out = f.assign(a=10 - f["r"], b=10 / f["r"])
    assert rows(out) == [(2.0, 8.0, 5.0)]
    g = make({"t": [2.0]}, {"t": "s"})
    assert (1 / g["t"]).unit == "1/s"


@pytest.mark.parametrize("op", ["__add__", "__sub__", "__lt__", "__eq__", "__ge__", "__ne__"])
def test_mixed_units_are_refused(make, op):
    f = make({"m": [2.0], "n": [4.0], "s": [1.0]}, {"m": "kg", "n": "lb", "s": "s"})
    with pytest.raises(cp.UnitMismatch, match="0.45359237"):
        getattr(f["m"], op)(f["n"])
    with pytest.raises(cp.UnitMismatch, match="different things"):
        getattr(f["m"], op)(f["s"])


def test_unknown_is_contagious_and_said_aloud(make):
    f = make({"m": [2.0], "x": [4.0], "y": [1.0]}, {"m": "kg"})
    for build in (lambda: f["m"] + f["x"], lambda: f["x"] * f["m"], lambda: f["m"] / f["x"]):
        with pytest.warns(cp.UnknownUnitWarning, match="'x' has no unit"):
            assert build().unit is None
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert (f["x"] + f["y"]).unit is None


def test_bare_numbers(make, rows):
    f = make({"m": [2.0]}, {"m": "kg"})
    with pytest.raises(cp.UnitMismatch, match=r"quantity\(5, 'kg'\)"):
        f["m"] + 5
    assert rows(f.assign(m=f["m"] + cp.quantity(500, "g"))) == [(2.5,)]
    assert rows(f.assign(m=f["m"] + 0)) == [(2.0,)]
    assert rows(f.filter(f["m"] < cp.quantity(1, "lb"))) == []


def test_quantity_on_the_left(make, rows):
    f = make({"m": [2.0]}, {"m": "kg"})
    assert rows(f.assign(m=cp.quantity(5, "kg") - f["m"])) == [(3.0,)]
    assert rows(f.filter(cp.quantity(5, "lb") > f["m"])) == [(2.0,)]
    out = f.assign(m=cp.quantity(3, "m") * f["m"])
    assert rows(out) == [(6.0,)] and out.units["m"] == "kg*m"


def test_temperature(make, rows):
    f = make({"t": [20.0, 30.0], "u": [68.0, 50.0]}, {"t": "degC", "u": "degF"})
    k = f.convert(t="K", u="degC")
    assert sorted(x for r in rows(k) for x in r) == pytest.approx([10.0, 20.0, 293.15, 303.15])
    with pytest.raises(cp.UnitMismatch, match="summed"):
        f.agg(x=("t", "sum"))
    for bad in (lambda: f["t"] + f["t"], lambda: f["t"] * 2, lambda: 0 - f["t"], lambda: f["t"] - f["u"]):
        with pytest.raises(cp.UnitMismatch):
            bad()
    gap = f["t"] - f["t"]
    assert gap.unit == "Δ°C" and (f["t"] + gap).unit == "°C" and (gap + f["t"]).unit == "°C"
    assert f.agg(m=("t", "mean"), s=("t", "std"), v=("t", "var")).units == {"m": "°C", "s": "Δ°C", "v": "Δ°C**2"}


def test_agg(make, rows):
    f = make({"site": ["x", "x", "y"], "w": [1.0, 3.0, 5.0]}, {"w": "kg"}, "w.parquet")
    out = f.agg("site", total=("w", "sum"), n=("w", "count"), spread=("w", "var"))
    assert out.units == {"site": None, "total": "kg", "n": "1", "spread": "kg**2"}
    assert out.passports["total"].source == ("w.parquet",)
    assert rows(out)[0] == ("x", 4.0, 2, pytest.approx(2.0))
    assert rows(f.agg(top=("w", "max"), low=("w", "min"), kinds=("site", "n_unique"))) == [(5.0, 1.0, 2)]


def test_join(make, rows):
    left = make({"k": [1, 2], "w": [1.0, 2.0]}, {"w": "kg"}, "l")
    right = make({"k": [2, 3], "w": [5.0, 6.0], "p": [7.0, 8.0]}, {"w": "lb", "p": "USD"}, "r")
    out = left.join(right, "k")
    assert out.units == {"k": None, "w": "kg", "w_right": "lb", "p": "USD"}
    assert rows(out) == [(2, 2.0, 5.0, 7.0)]
    assert len(rows(left.join(right, ["k"], how="left"))) == 2


def test_join_keys_are_checked(make):
    a = make({"d": [1.0]}, {"d": "m"})
    b = make({"d": [1.0], "z": [1]}, {"d": "ft"})
    with pytest.raises(cp.UnitMismatch, match="join"):
        a.join(b, "d")
    with pytest.warns(cp.UnknownUnitWarning, match="join key"):
        a.join(b.tag({"d": None}), "d")


def test_join_name_collision(make):
    a = make({"k": [1], "w": [1], "w_right": [1]})
    with pytest.raises(ValueError, match="twice"):
        a.join(make({"k": [1], "w": [1]}), "k")


def test_currency(make, rows):
    f = make({"usd": [2.0], "idr": [100.0], "kg": [4.0]}, {"usd": "USD", "idr": "IDR", "kg": "kg"})
    with pytest.raises(cp.CurrencyMismatch, match="rate"):
        f["usd"] + f["idr"]
    with pytest.raises(cp.CurrencyMismatch, match="rate"):
        f.convert(usd="IDR")
    rate = cp.Rate("USD", "IDR", 16000, "2026-12-01")
    out = f.convert(usd="IDR", rate=rate)
    assert rows(out)[0][0] == 32000
    assert out.passports["usd"].rates == ("1 USD = 16000 IDR on 2026-12-01",)
    assert rows(f.convert(idr="USD", rate=rate))[0][1] == pytest.approx(100 / 16000)
    total = out.assign(t=out["usd"] + out["idr"])
    assert total.passports["t"].rates and total.units["t"] == "IDR"


def test_currency_inside_a_compound_unit(make, rows):
    f = make({"p": [2.0], "q": [2.0]}, {"p": "USD/kg", "q": "kg/USD"})
    rate = cp.Rate("USD", "IDR", 16000, "2026-12-01")
    out = f.convert(p="IDR/g", q="kg/IDR", rate=rate)
    assert rows(out) == [(pytest.approx(32.0), pytest.approx(2 / 16000))]
    with pytest.raises(cp.CurrencyMismatch):
        f["p"] + f.assign(z=f["p"])["z"] if False else f.convert(p="EUR/kg", rate=rate)


@pytest.mark.parametrize("args", [("USD", "IDR", 0, "2026-01-01"), ("USD", "IDR", float("nan"), "2026-01-01"),
                                  ("USD", "IDR", 1, "yesterday"), ("USD", "kg", 1, "2026-01-01")])
def test_bad_rates(args):
    with pytest.raises(ValueError):
        cp.Rate(*args)


def test_convert_same_currency_prefix(make, rows):
    f = make({"p": [2.0]}, {"p": "kUSD"})
    assert rows(f.convert(p="USD")) == [(2000.0,)]


def test_convert_refuses_nonsense(make):
    f = make({"m": [1.0], "x": [1.0]}, {"m": "kg"})
    with pytest.raises(cp.UnitMismatch, match="'m'"):
        f.convert(m="s")
    with pytest.raises(cp.UnitError, match="no unit"):
        f.convert(x="kg")


def test_tag_does_not_relabel(make):
    f = make({"m": [1.0]}, {"m": "kg"})
    with pytest.raises(cp.UnitMismatch, match="does not convert"):
        f.tag({"m": "lb"})
    assert f.tag({"m": None}).tag({"m": "lb"}).units == {"m": "lb"}


def test_equal_units_with_two_spellings(make):
    f = make({"a": [1.0], "b": [1.0]}, {"a": "kilogram * meter", "b": "m kg"})
    assert (f["a"] + f["b"]).unit == f.units["a"]


def test_description_follows_only_unchanged_data(make):
    f = make({"m": [1.0]}, {"m": "kg"}).tag(descriptions={"m": "gross"})
    assert f.rename({"m": "n"}).passports["n"].description == "gross"
    assert f.convert(m="g").passports["m"].description is None
    assert cp.concat([f, f]).passports["m"].description == "gross"
    assert cp.concat([f, f.tag(descriptions={"m": "net"})]).passports["m"].description is None


def test_columns_of_other_frames_are_refused(a, b):
    with pytest.raises(ValueError, match="different frames"):
        a["weight"] + b["weight"]
    with pytest.raises(ValueError, match="another frame"):
        a.assign(x=b["weight"])
    with pytest.raises(TypeError):
        a.filter(True)
    with pytest.raises(TypeError, match="truth"):
        bool(a["weight"] > 1)


def test_conditions_combine(a, rows):
    keep = (a["weight"] > 5) & ~(a["id"] == 2) | (a["weight"] > 100)
    assert rows(a.filter(keep)) == [(1, 10.0)]


def test_adopt_vouches_only_for_what_is_named(a):
    out = a.adopt(a.native, keep=["id"])
    assert out.units["weight"] is None
    assert a.adopt(a.native, keep=["weight"]).units["weight"] == "kg"


def test_missing_column_lists_the_real_ones(a):
    with pytest.raises(KeyError, match="weight"):
        a["wieght"]


def test_assign_reads_the_original_columns(make, rows):
    f = make({"x": [1.0], "y": [2.0]}, {"x": "kg", "y": "m"})
    out = f.assign(x=f["y"], y=f["x"])
    assert rows(out) == [(2.0, 1.0)] and out.units == {"x": "m", "y": "kg"}


def test_a_median_is_exact_or_refused(make, rows, engine):
    f = make({"site": ["x", "x"], "w": [1.0, 3.0]}, {"w": "kg"})
    if engine == "pyarrow":
        for by in ((), "site"):
            with pytest.raises(NotImplementedError, match="polars"):
                f.agg(by, mid=("w", "median"))
    else:
        assert rows(f.agg(mid=("w", "median"))) == [(2.0,)]
        assert rows(f.agg("site", mid=("w", "median"))) == [("x", 2.0)]
