import pyarrow as pa
import pytest

import colpass as cp

ENGINES = ["pandas", "polars", "pyarrow", "duckdb"]


@pytest.fixture(params=ENGINES)
def engine(request):
    return request.param


@pytest.fixture
def make(engine):
    def build(data, units=None, source=None):
        return cp.from_arrow(pa.table(data), engine).tag(units, source=source)

    return build


@pytest.fixture
def rows():
    """Values as a dict of lists, sorted, because DuckDB promises no order."""

    def read(frame):
        got = cp.from_arrow(frame.to_arrow(), "pyarrow").native.to_pylist()
        return sorted((tuple(r.values()) for r in got), key=repr)

    return read
