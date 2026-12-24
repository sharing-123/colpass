"""The two rivals that need an environment of their own. Adds to showcase/rivals.json.

    uv run --no-project --python 3.12 --with df_file_interchange,typedframes showcase/rivals_files.py
"""

import json
import re
import subprocess
import sys
import tempfile
import warnings
from importlib.metadata import version
from pathlib import Path

import df_file_interchange as fi
import pandas as pd
import pyarrow.parquet as pq
from df_file_interchange.ci.extra.std_extra import FIStdExtraInfo
from df_file_interchange.ci.structured import FIStructuredCustomInfo, generate_default_context
from df_file_interchange.ci.unit.base import FIGenericUnit

warnings.simplefilter("ignore")
tmp = Path(tempfile.mkdtemp())
results = {}


def attempt(package, question, run):
    try:
        answer = " ".join(str(run()).split())
    except Exception as exc:
        answer = f"raises {type(exc).__name__}, {' '.join(str(exc).split())[:160]}"
    results.setdefault(f"{package} {version(package)}", {})[question] = re.sub(r" at 0x\w+| \(\d+ms\)| in \d+ms", "", answer.replace(str(tmp), "")).strip()
    print(f"{package:<20} {question:<34} {results[f'{package} {version(package)}'][question]}")


def write(name, values, unit):
    info = FIStructuredCustomInfo(extra_info=FIStdExtraInfo(author="demo", source=name), col_units={"weight": FIGenericUnit(unit_desc=unit)})
    return fi.write_df_to_parquet(pd.DataFrame({"weight": values}), tmp / f"{name}.parquet", custom_info=info)


def read(metafile):
    # Kilograms need the generic unit class, and the default context leaves that class out.
    context = generate_default_context()
    context["clss_col_units"]["FIGenericUnit"] = FIGenericUnit
    return fi.read_df(metafile, context_metainfo=context)


def unit_of(info):
    return info.custom_info.col_units["weight"].unit_desc


files = write("rotterdam", [70.0], "kg"), write("memphis", [154.0], "lb")
attempt("df_file_interchange", "read kg without a context", lambda: unit_of(fi.read_df(files[0])[1]))
frames = [read(f) for f in files]
attempt("df_file_interchange", "units after a round trip", lambda: [unit_of(i) for _, i in frames])
attempt("df_file_interchange", "type of the frame it returns", lambda: type(frames[0][0]).__module__ + "." + type(frames[0][0]).__name__)
attempt("df_file_interchange", "concat kg and lb, sum", lambda: pd.concat([df for df, _ in frames])["weight"].sum())
attempt("df_file_interchange", "kg + lb", lambda: (frames[0][0]["weight"] + frames[1][0]["weight"]).tolist())
attempt("df_file_interchange", "attrs on the frame", lambda: frames[0][0].attrs)
attempt("df_file_interchange", "unit in the Parquet field", lambda: pq.read_schema(tmp / "rotterdam.parquet").field("weight").metadata)
attempt("df_file_interchange", "where the unit is", lambda: sorted(p.name for p in tmp.iterdir() if "kg" in p.read_text("utf8", "ignore")))
attempt("df_file_interchange", "a unit called banana", lambda: unit_of(read(write("odd", [1.0], "banana"))[1]))

SOURCE = '''from typing import Annotated

import pandas as pd
from typedframes import BaseSchema, Column


class Rotterdam(BaseSchema):
    weight = Column(type=float, description="kg")


class Memphis(BaseSchema):
    weight = Column(type=float, description="lb")


a: Annotated[pd.DataFrame, Rotterdam] = pd.read_parquet("rotterdam.parquet")
b: Annotated[pd.DataFrame, Memphis] = pd.read_parquet("memphis.parquet")
total = a["weight"] + b["weight"]
both = pd.concat([a, b])
print(both["weight"].sum())
'''


def lint(name, source):
    (tmp / name).write_text(source, encoding="utf8")
    got = subprocess.run([sys.executable, "-m", "typedframes", "check", "--strict", str(tmp / name)], capture_output=True, encoding="utf8", cwd=tmp)
    return f"exit {got.returncode}, {got.stdout}{got.stderr}"


attempt("typedframes", "adds and stacks kg and lb", lambda: lint("mixed.py", SOURCE))
# The control shows that the linter did read the file.
attempt("typedframes", "same file with a misspelt column", lambda: lint("typo.py", SOURCE + 'print(a["wieght"])\n'))

path = Path(__file__).parent / "rivals.json"
merged = {**json.loads(path.read_text(encoding="utf8")), **results}
path.write_text(json.dumps(merged, indent=1, ensure_ascii=False) + "\n", encoding="utf8", newline="\n")
