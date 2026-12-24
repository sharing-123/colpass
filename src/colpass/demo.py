"""Two warehouses report parcel weights. One of them uses pounds."""

import tempfile
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

import colpass as cp

ROTTERDAM = {"parcel": [1, 2, 3, 4], "weight": [12.4, 8.1, 15.0, 9.7]}
MEMPHIS = {"parcel": [5, 6, 7, 8], "weight": [21.6, 30.2, 17.9, 25.3]}


def write(folder):
    paths = Path(folder) / "rotterdam.parquet", Path(folder) / "memphis.parquet"
    for path, data, unit in zip(paths, (ROTTERDAM, MEMPHIS), ("kg", "lb")):
        cp.tag(pa.table(data), {"weight": unit}, source=path.name).write_parquet(path)
    return paths


def numbers(paths):
    """The mean without colpass, the error with it, and the mean after converting."""
    plain = pa.concat_tables([pa.table(pq.read_table(p).to_pydict()) for p in paths])
    naive = sum(plain["weight"].to_pylist()) / plain.num_rows
    a, b = (cp.read_parquet(p, "pyarrow") for p in paths)
    try:
        cp.concat([a, b])
        raise AssertionError("the mismatch went through")
    except cp.UnitMismatch as exc:
        error = str(exc)
    fixed = cp.concat([a, b.convert(weight="kg")]).agg(mean=("weight", "mean"))
    return naive, error, fixed.native["mean"][0].as_py()


def run():
    with tempfile.TemporaryDirectory() as folder:
        naive, error, fixed = numbers(write(folder))
    print(f"Stacked without colpass, the mean weight is {naive:.2f}. Nothing complains.\n")
    print(f"UnitMismatch: {error}\n")
    print(f"After convert(weight='kg') the mean is {fixed:.2f} kg.")
    print(f"The first number was {100 * (naive / fixed - 1):.0f}% too high.")
    return 0
