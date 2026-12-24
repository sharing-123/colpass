"""Run the nearest packages on kilograms and pounds, or their closest equivalent.

    uv run --no-project --with pandas,polars,pyarrow,pint-pandas,polars-units,polars-config-meta showcase/rivals.py
"""

import json
import tempfile
import warnings
from importlib.metadata import version
from pathlib import Path

import pandas as pd
import pint_pandas  # noqa: F401
import polars as pl
import polars_config_meta  # noqa: F401
import polars_units  # noqa: F401
from polars_units.extension import Quantity

warnings.simplefilter("ignore")
results = {}


def attempt(package, question, run):
    try:
        answer = " ".join(str(run()).split())
    except BaseException as exc:  # the plugins raise Rust panics too
        answer = f"raises {type(exc).__name__}, {' '.join(str(exc).split())[:120]}"
    results.setdefault(f"{package} {version(package)}", {})[question] = answer
    print(f"{package:<20} {question:<28} {answer}")


tmp = Path(tempfile.mkdtemp())
kg, lb = pd.Series([70.0], dtype="pint[kg]"), pd.Series([154.0], dtype="pint[lb]")
attempt("pint-pandas", "kg + lb", lambda: (kg + lb).tolist())
attempt("pint-pandas", "concat, dtype", lambda: pd.concat([kg, lb]).dtype)
attempt("pint-pandas", "write Parquet", lambda: pd.DataFrame({"w": kg}).to_parquet(tmp / "p"))


def ext(values, unit):
    return pl.DataFrame({"w": pl.Series(values, dtype=pl.Float64).ext.to(Quantity(unit))})


# Its registry has no pound, so minutes and hours stand in.
attempt("polars-units", "pound", lambda: ext([1.0], "lb"))
attempt("polars-units", "min.unit.add(h)", lambda: ext([30.0], "min").with_columns(v=ext([1.0], "h")["w"]).select(
    pl.col("w").unit.add(pl.col("v")).ext.storage()).item())
attempt("polars-units", "min + h, plain operator", lambda: ext([30.0], "min")["w"] + ext([1.0], "h")["w"])
attempt("polars-units", "concat min and h", lambda: pl.concat([ext([30.0], "min"), ext([1.0], "h")]))
attempt("polars-units", "sum", lambda: ext([30.0], "min").select(pl.col("w").sum()))


def parquet():
    ext([30.0], "min").write_parquet(tmp / "u")
    return pl.read_parquet(tmp / "u").schema


attempt("polars-units", "Parquet round trip", parquet)
attempt("polars-units", "to pandas, dtype", lambda: ext([30.0], "min").to_pandas()["w"].dtype)


def config_meta():
    a, b = pl.DataFrame({"w": [70.0]}), pl.DataFrame({"w": [154.0]})
    a.config_meta.set(w="kg")
    b.config_meta.set(w="lb")
    out = pl.concat([a, b])
    return f"sum {out['w'].sum()}, metadata {out.config_meta.get_metadata()}"


attempt("polars-config-meta", "concat kg and lb", config_meta)
(Path(__file__).parent / "rivals.json").write_text(json.dumps(results, indent=1, ensure_ascii=False) + "\n", encoding="utf8")
