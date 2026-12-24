import json

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

import colpass as cp
from colpass.cli import main
from colpass.demo import numbers, write


@pytest.fixture
def two(tmp_path):
    return [str(p) for p in write(tmp_path)]


def test_check_fails_on_a_mismatch(two, capsys):
    assert main(["check", *two]) == 1
    out = capsys.readouterr().out
    assert "FAIL" in out and "0.45359237" in out


def test_check_passes_one_file(two, capsys):
    assert main(["check", two[0]]) == 0
    assert capsys.readouterr().out.endswith("ok\n")


def test_check_json(two, capsys):
    assert main(["check", "--json", *two]) == 1
    report = json.loads(capsys.readouterr().out)
    kinds = [f["kind"] for f in report["findings"]]
    assert report["ok"] is False and kinds.count("mismatch") == 1 and kinds.count("no_unit") == 2


def test_missing_units_only_fail_when_asked(two):
    assert main(["check", two[0], "--require-units"]) == 1


def test_check_reports_currencies_and_unreadable_passports(tmp_path, capsys):
    for name, unit in (("u", "USD"), ("i", "IDR")):
        cp.tag(pa.table({"p": [1.0]}), {"p": unit}).write_parquet(tmp_path / name)
    assert main(["check", str(tmp_path / "u"), str(tmp_path / "i")]) == 1
    assert "exchange rate" in capsys.readouterr().out
    schema = pa.schema([pa.field("p", pa.float64(), metadata={"colpass": "junk"})])
    pq.write_table(pa.table({"p": [1.0]}, schema=schema), tmp_path / "bad")
    assert main(["check", str(tmp_path / "bad")]) == 1


def test_tag_writes_a_copy_and_never_overwrites(tmp_path, capsys):
    src, out = tmp_path / "in.parquet", tmp_path / "out.parquet"
    pq.write_table(pa.table({"w": [1.0], "n": ["a"]}).replace_schema_metadata({"team": "x"}), src)
    before = src.read_bytes()
    assert main(["tag", str(src), "w=kg", "-o", str(out)]) == 0
    assert src.read_bytes() == before
    assert cp.read_parquet(out).passports["w"] == cp.Passport("kg", ("in.parquet",))
    assert pq.read_schema(out).metadata[b"team"] == b"x"
    assert main(["tag", str(src), "w=kg", "-o", str(out)]) == 2
    assert main(["tag", str(src), "zz=kg", "-o", str(tmp_path / "z")]) == 2
    assert main(["tag", str(src), "w", "-o", str(tmp_path / "z")]) == 2


def test_missing_file(capsys):
    assert main(["check", "nowhere.parquet"]) == 2
    assert "nowhere" in capsys.readouterr().err


def test_a_file_that_is_not_parquet(tmp_path):
    (tmp_path / "x").write_text("hello")
    assert main(["check", str(tmp_path / "x")]) == 2


def test_demo(tmp_path, capsys):
    assert main(["demo"]) == 0
    assert "UnitMismatch" in capsys.readouterr().out
    naive, error, fixed = numbers(write(tmp_path))
    kg = [12.4, 8.1, 15.0, 9.7] + [x * 0.45359237 for x in (21.6, 30.2, 17.9, 25.3)]
    assert fixed == pytest.approx(sum(kg) / 8) and naive > fixed
