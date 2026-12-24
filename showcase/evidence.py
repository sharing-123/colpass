"""Measure everything the README and the site state. Writes docs/evidence.json.

    python showcase/evidence.py
"""

import itertools
import json
import platform
import statistics
import subprocess
import sys
import tempfile
import time
import warnings
from importlib.metadata import version
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import pint
import polars as pl
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

import colpass as cp
from colpass import demo
from colpass import units as U

ROOT = Path(__file__).parent.parent
ENGINES = ["pandas", "polars", "duckdb", "pyarrow"]
warnings.simplefilter("ignore")


# What each library does with field metadata on its own.
def tagged(unit, values, other=None):
    fields = [pa.field("id", pa.int64()), pa.field("weight", pa.float64(), metadata={"unit": unit})]
    return pa.table({"id": [1, 2], "weight": values}, schema=pa.schema(fields))


def verdict(found, right):
    if found == right:
        return "kept" if right else "lost"
    return "wrong" if found else "lost"


def raw_ops(lib, folder):
    """Run each operation natively and read the unit back from the Parquet file it writes."""
    a, b = tagged("kg", [1.0, 2.0]), tagged("lb", [3.0, 4.0])
    path = str(folder / "raw.parquet")

    def unit_of(col):
        f = pq.read_schema(path).field(col)
        return (f.metadata or {}).get(b"unit", b"").decode() or None

    if lib == "pandas":
        A, B = a.to_pandas(), b.to_pandas()
        # The nearest thing pandas has is attrs, so it gets the benefit of the doubt.
        A.attrs["units"], B.attrs["units"] = {"weight": "kg"}, {"weight": "lb"}
        ops = {
            "file": (A, "weight"), "select": (A[["weight"]], "weight"),
            "rename": (A.rename(columns={"weight": "mass"}), "mass"), "filter": (A[A.weight > 1], "weight"),
            "join": (A.merge(A[["id"]], on="id"), "weight"),
            "agg": (A.groupby("id", as_index=False).agg(weight=("weight", "sum")), "weight"),
            "product": (A.assign(sq=A.weight * A.weight), "sq"), "mixed": (pd.concat([A, B]), "weight"),
        }
        out = {}
        for op, (df, col) in ops.items():
            df.to_parquet(path)
            out[op] = pd.read_parquet(path).attrs.get("units", {}).get(col)
        return out
    if lib == "polars":
        A, B, w = pl.from_arrow(a), pl.from_arrow(b), pl.col("weight")
        ops = {
            "file": (A, "weight"), "select": (A.select("weight"), "weight"),
            "rename": (A.rename({"weight": "mass"}), "mass"), "filter": (A.filter(w > 1), "weight"),
            "join": (A.join(A.select("id"), on="id"), "weight"),
            "agg": (A.group_by("id").agg(w.sum()), "weight"),
            "product": (A.with_columns(sq=w * w), "sq"), "mixed": (pl.concat([A, B]), "weight"),
        }
        return {op: (df.write_parquet(path), unit_of(col))[1] for op, (df, col) in ops.items()}
    if lib == "duckdb":
        con = duckdb.connect()
        con.register("a", a), con.register("b", b)
        ops = {
            "file": ("select * from a", "weight"), "select": ("select weight from a", "weight"),
            "rename": ("select weight as mass from a", "mass"), "filter": ("select * from a where weight > 1", "weight"),
            "join": ("select a.* from a join (select id from a) using (id)", "weight"),
            "agg": ("select id, sum(weight) as weight from a group by id", "weight"),
            "product": ("select weight * weight as sq from a", "sq"),
            "mixed": ("select * from a union all select * from b", "weight"),
        }
        out = {}
        for op, (sql, col) in ops.items():
            con.sql(f"copy ({sql}) to '{path}' (format parquet)")
            out[op] = unit_of(col)
        return out
    agg = a.group_by("id").aggregate([("weight", "sum")])
    ops = {
        "file": (a, "weight"), "select": (a.select(["weight"]), "weight"),
        "rename": (a.rename_columns(["id", "mass"]), "mass"),
        "filter": (a.filter(pc.greater(a["weight"], 1)), "weight"), "join": (a.join(a.select(["id"]), "id"), "weight"),
        "agg": (agg, "weight_sum"), "product": (a.append_column("sq", pc.multiply(a["weight"], a["weight"])), "sq"),
        "mixed": (pa.concat_tables([a, b]), "weight"),
    }
    return {op: (pq.write_table(t, path), unit_of(col))[1] for op, (t, col) in ops.items()}


RIGHT = {"file": "kg", "select": "kg", "rename": "kg", "filter": "kg", "join": "kg", "agg": "kg", "product": "kg**2",
         "mixed": None}


def survival(folder):
    raw, ours, path = {}, {}, folder / "ours.parquet"
    for lib in ENGINES:
        raw[lib] = {op: verdict(u, RIGHT[op]) for op, u in raw_ops(lib, folder).items()}
        a = cp.from_arrow(tagged("kg", [1.0, 2.0]), lib).tag({"weight": "kg"}, source="a")
        b = cp.from_arrow(tagged("lb", [3.0, 4.0]), lib).tag({"weight": "lb"}, source="b")
        ops = {
            "file": (a, "weight"), "select": (a.select("weight"), "weight"),
            "rename": (a.rename({"weight": "mass"}), "mass"), "filter": (a.filter(a["weight"] > 1), "weight"),
            "join": (a.join(a.select("id"), "id"), "weight"), "agg": (a.agg("id", weight=("weight", "sum")), "weight"),
            "product": (a.assign(sq=a["weight"] * a["weight"]), "sq"),
        }
        ours[lib] = {}
        for op, (f, col) in ops.items():
            f.write_parquet(path)
            ours[lib][op] = verdict(cp.read_parquet(path, "pyarrow").units[col], RIGHT[op])
        try:
            cp.concat([a, b])
            ours[lib]["mixed"] = "wrong"
        except cp.UnitMismatch:
            ours[lib]["mixed"] = "refused"
    return {"raw": raw, "colpass": ours, "operations": list(RIGHT)}


def tours(folder):
    """Send one frame through the engines in every order, with a Parquet file at each border."""
    start = cp.tag(pa.table({"weight": [1.5, 2.5], "price": [1.0, 2.0], "note": ["é", "漢"]}),
                   {"weight": "kg", "price": "USD/kg"}, source="scale 7", descriptions={"weight": "gross"})
    borders = intact = 0
    orders = list(itertools.permutations(ENGINES))
    for order in orders:
        f = start
        for engine in order:
            f.write_parquet(folder / "hop.parquet")
            f = cp.read_parquet(folder / "hop.parquet", engine)
            borders += 1
            same_values = f.to_arrow().to_pydict() == start.to_arrow().to_pydict()
            intact += f.passports == start.passports and same_values
    return {"tours": len(orders), "borders": borders, "intact": intact}


UNITS = ["kg", "g", "lb", "oz", "m", "ft", "km", "mile", "s", "h", "Pa", "psi", "J", "kWh", "W", "hp", "L", "gallon",
         "°C", "°F", "K", "USD", "EUR", "IDR", "USD/kg", "1"]


def verdicts():
    """Every ordered pair of units, added by colpass and judged against pint."""
    grid, disagreements = [], 0
    for a in UNITS:
        row = []
        for b in UNITS:
            f = cp.tag(pa.table({"x": [1.0], "y": [1.0]}), {"x": a, "y": b})
            try:
                f["x"] + f["y"]
                got = "add"
            except cp.CurrencyMismatch:
                got = "rate"
            except cp.UnitMismatch as exc:
                got = "never" if "different things" in str(exc) else "convert"
            row.append(got)
            ua, ub = U.parse(a), U.parse(b)
            same_kind = ua.dimensionality == ub.dimensionality
            addable = ua == ub and not U.has_offset(a)
            # pint knows the currencies only as unrelated dimensions, so "rate" counts as unrelated.
            expected = "add" if addable else "convert" if same_kind else "never"
            disagreements += expected != ("never" if got == "rate" else got)
        grid.append(row)
    flat = [c for r in grid for c in r]
    return {"units": UNITS, "grid": grid, "pairs": len(flat), "disagreements": disagreements,
            "counts": {k: flat.count(k) for k in ("add", "convert", "rate", "never")}}


def registry():
    checked = kept = 0
    ureg = U.registry()
    for name in dir(ureg):
        try:
            u = ureg.parse_units(name)
        except Exception:
            continue
        checked += 1
        kept += U.parse(U.spell(u)) == u
    return {"units": checked, "kept": kept, "currencies": len(U.CURRENCIES)}


def cost():
    """Median time with and without colpass, alternating so that drift hits both."""
    n = 1_000_000
    rng = np.random.default_rng(7)
    data = {"k": rng.integers(0, 1000, n), "x": rng.random(n), "y": rng.random(n)}
    out = {}
    for lib, df in (("pandas", pd.DataFrame(data)), ("polars", pl.DataFrame(data))):
        f = cp.tag(df, {"x": "kg", "y": "kg"})
        if lib == "pandas":
            def bare():
                z = pd.concat([df, df])
                z = z.assign(t=z.x + z.y)
                return z.groupby("k", as_index=False, sort=False).agg(t=("t", "sum"))
        else:
            def bare():
                z = pl.concat([df, df]).with_columns(t=pl.col("x") + pl.col("y"))
                return z.group_by("k").agg(pl.col("t").sum())

        def ours():
            z = cp.concat([f, f])
            return z.assign(t=z["x"] + z["y"]).agg("k", t=("t", "sum")).native

        times = {"bare": [], "ours": []}
        bare(), ours()
        for _ in range(25):
            for name, run in (("bare", bare), ("ours", ours)):
                t = time.perf_counter()
                run()
                times[name].append(1000 * (time.perf_counter() - t))
        out[lib] = {k: round(statistics.median(v), 2) for k, v in times.items()}
        gaps = [o - b for o, b in zip(times["ours"], times["bare"])]
        q = statistics.quantiles(gaps, n=4)
        out[lib].update(extra=round(statistics.median(gaps), 2), extra_iqr=[round(q[0], 2), round(q[2], 2)])
    code = "import time;t=time.perf_counter();import colpass;a=time.perf_counter();colpass.quantity(1,'kg');b=time.perf_counter();print((a-t)*1e3,(b-a)*1e3)"
    runs = [tuple(map(float, subprocess.check_output([sys.executable, "-c", code]).split())) for _ in range(7)]
    out["import_ms"], out["first_unit_ms"] = (round(statistics.median(c), 0) for c in zip(*runs))
    small = cp.tag(pa.table({"weight": [1.0]}), {"weight": "kg"}, source="rotterdam.parquet")
    out["passport_bytes"] = len(small.to_arrow().schema.field("weight").metadata[b"colpass"])
    out["rows"] = 2 * n
    return out


def main():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        naive, error, fixed = demo.numbers(demo.write(folder))
        result = {
            "demo": {"rotterdam": demo.ROTTERDAM["weight"], "memphis": demo.MEMPHIS["weight"], "naive": round(naive, 4),
                     "fixed": round(fixed, 4), "too_high_percent": round(100 * (naive / fixed - 1), 1), "error": error},
            "survival": survival(folder), "tours": tours(folder), "verdicts": verdicts(), "registry": registry(),
            "cost": cost(),
            "versions": {"python": platform.python_version(), "system": platform.system(),
                         **{p: version(p) for p in ("colpass", "pandas", "polars", "duckdb", "pyarrow", "pint", "narwhals")}},
        }
    for lib in ENGINES:
        assert all(v in ("kept", "refused") for v in result["survival"]["colpass"][lib].values()), lib
    assert result["tours"]["borders"] == result["tours"]["intact"]
    assert result["verdicts"]["disagreements"] == 0
    assert result["registry"]["units"] == result["registry"]["kept"]
    text = json.dumps(result, indent=1, ensure_ascii=False)
    (ROOT / "docs" / "evidence.json").write_text(text + "\n", encoding="utf8", newline="\n")
    print(json.dumps({k: v for k, v in result.items() if k != "verdicts"}, ensure_ascii=False))
    print(result["verdicts"]["counts"])


if __name__ == "__main__":
    main()
