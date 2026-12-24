"""Passports across files and engines, and input that tries to break them."""

import json
import warnings

import pandas as pd
import polars as pl
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

import colpass as cp
from colpass.passport import KEY, read_field

ENGINES = ["pandas", "polars", "pyarrow", "duckdb"]


def test_the_grand_tour(tmp_path):
    f = cp.tag(pd.DataFrame({"weight": [1.5, None], "b": ["é", "漢"]}), {"weight": "kg"}, source="scale 7",
               descriptions={"weight": "gross, wet"})
    before = f.passports
    f.write_parquet(tmp_path / "1.parquet")
    f = cp.read_parquet(tmp_path / "1.parquet", "duckdb").to("polars")
    f.write_parquet(tmp_path / "2.parquet")
    f = cp.read_parquet(tmp_path / "2.parquet").to("pandas")
    assert f.passports == before
    assert f.native["b"].tolist() == ["é", "漢"] and f.native["weight"].isna().tolist() == [False, True]


@pytest.mark.parametrize("a", ENGINES)
@pytest.mark.parametrize("b", ENGINES)
def test_every_pair_of_engines(a, b):
    f = cp.from_arrow(pa.table({"w": [1.0]}), a).tag({"w": "USD/kg"}, source="s")
    g = f.to(b)
    assert g.passports == f.passports and g.to_arrow()["w"].to_pylist() == [1.0]


def test_pandas_index_survives(tmp_path):
    df = pd.DataFrame({"w": [1.0, 2.0]}, index=pd.Index(["x", "y"], name="who"))
    cp.tag(df, {"w": "kg"}).write_parquet(tmp_path / "i.parquet")
    pd.testing.assert_frame_equal(cp.read_parquet(tmp_path / "i.parquet").native, df)


def test_source_defaults_to_the_file_but_never_replaces_one(tmp_path):
    pq.write_table(pa.table({"w": [1.0]}), tmp_path / "raw.parquet")
    assert cp.read_parquet(tmp_path / "raw.parquet").passports["w"].source == ("raw.parquet",)
    cp.tag(pa.table({"w": [1.0]}), {"w": "kg"}, source="scale").write_parquet(tmp_path / "t.parquet")
    assert cp.read_parquet(tmp_path / "t.parquet").passports["w"].source == ("scale",)


def test_other_field_metadata_is_left_alone(tmp_path):
    schema = pa.schema([pa.field("w", pa.float64(), metadata={"theirs": "1"})])
    out = cp.tag(pa.table({"w": [1.0]}, schema=schema), {"w": "kg"}).to_arrow().schema.field("w").metadata
    assert out[b"theirs"] == b"1" and json.loads(out[KEY]) == {"v": 1, "unit": "kg"}


def field(raw):
    return pa.field("w", pa.float64(), metadata={KEY: raw})


@pytest.mark.parametrize("raw", [b"", b"nope", b"[]", b"{}", b'{"v":0}', b'{"v":true}', b'{"v":2}', b'{"v":"1"}',
                                 b'{"v":1,"unit":5}', b'{"v":1,"unit":"banana"}', b'{"v":1,"source":"x"}',
                                 b'{"v":1,"source":[1]}', b"\xff\xfe"])
def test_broken_passports_name_the_column(raw):
    with pytest.raises(cp.PassportError, match="'w'"):
        read_field(field(raw))


def test_unknown_keys_survive():
    p = read_field(field(b'{"v":1,"unit":"kg","sensor":{"id":7}}'))
    assert json.loads(p.encode())["sensor"] == {"id": 7}


def test_empty_and_odd_tables():
    empty = cp.tag(pd.DataFrame({"w": pd.Series([], dtype=float)}), {"w": "kg"})
    assert cp.concat([empty, empty]).units == {"w": "kg"}
    assert cp.tag(pd.DataFrame()).columns == []
    allnull = cp.tag(pl.DataFrame({"w": [None, None]}, schema={"w": pl.Float64}), {"w": "kg"})
    assert allnull.convert(w="g").native["w"].null_count() == 2


def test_duplicate_and_multiindex_columns_are_refused():
    with pytest.raises(ValueError, match="twice"):
        cp.tag(pd.DataFrame([[1, 2]], columns=["a", "a"]))
    with pytest.raises(TypeError, match="MultiIndex"):
        cp.tag(pd.DataFrame([[1]], columns=pd.MultiIndex.from_tuples([("a", "b")])))
    with pytest.raises(TypeError, match="strings"):
        cp.tag(pd.DataFrame([[1]]))


def test_categories_dates_and_mixed_dtypes(tmp_path):
    df = pd.DataFrame({"c": pd.Categorical(["a", "b"]), "d": pd.to_datetime(["2026-01-01", "2026-01-02"]),
                       "i": [1, 2], "berat (kotor)": [1.0, 2.0]})
    f = cp.tag(df, {"berat (kotor)": "kg", "i": "count"})
    f.write_parquet(tmp_path / "m.parquet")
    g = cp.read_parquet(tmp_path / "m.parquet")
    assert g.units["berat (kotor)"] == "kg" and str(g.native["c"].dtype) == "category"
    assert g.filter(g["c"] == "a").native.shape == (1, 4)


def test_the_original_is_not_touched():
    df = pd.DataFrame({"w": [1.0, 2.0]})
    copy = df.copy()
    f = cp.tag(df, {"w": "kg"})
    f.convert(w="g")
    f.assign(w=f["w"] * 3)
    assert f.native is df
    pd.testing.assert_frame_equal(df, copy)
    assert df.attrs == {}


def test_polars_lazy_stays_lazy():
    f = cp.tag(pl.LazyFrame({"w": [1.0, 2.0]}), {"w": "kg"}).convert(w="g")
    assert isinstance(f.native, pl.LazyFrame)
    assert f.to_arrow()["w"].to_pylist() == [1000.0, 2000.0]


def test_engines_do_not_mix():
    a, b = cp.tag(pd.DataFrame({"w": [1.0]})), cp.tag(pl.DataFrame({"w": [1.0]}))
    with pytest.raises(TypeError, match="to\\("):
        cp.concat([a, b])
    with pytest.raises(TypeError):
        a.join(b, "w")


def test_nothing_is_said_when_nothing_is_wrong(tmp_path):
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        f = cp.tag(pd.DataFrame({"w": [1.0], "n": ["a"]}), {"w": "kg"})
        f = cp.concat([f, f]).rename({"w": "m"})
        f.agg("n", t=("m", "sum")).to("polars").to("duckdb").write_parquet(tmp_path / "q.parquet")


def test_an_unnamed_pandas_index_stays_with_pandas(tmp_path):
    f = cp.tag(pd.DataFrame({"w": [1.0, 2.0]}, index=[7, 7]), {"w": "kg"})
    assert f.to("polars").columns == ["w"]
    f.write_parquet(tmp_path / "x.parquet")
    assert cp.read_parquet(tmp_path / "x.parquet").native.index.tolist() == [7, 7]
