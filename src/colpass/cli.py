"""The command line. Files are read for their schema, not their rows."""

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from . import units as U
from .passport import PassportError, is_index, read_field, stamp


def inspect(paths):
    """Compare the passports of one or more Parquet files."""
    import pyarrow.parquet as pq
    import pyarrow.types as t

    files, findings, seen = [], [], {}
    for path in paths:
        columns = []
        for f in pq.read_schema(path):
            if is_index(f.name):
                continue
            number = t.is_integer(f.type) or t.is_floating(f.type) or t.is_decimal(f.type)
            entry = {"name": f.name, "type": str(f.type), "unit": None, "source": [], "description": None}
            columns.append(entry)
            try:
                p = read_field(f)
            except PassportError as exc:
                findings.append({"kind": "unreadable", "column": f.name, "files": [str(path)], "message": str(exc)})
                continue
            entry.update(unit=p.unit, source=list(p.source), description=p.description)
            if p.unit:
                seen.setdefault(f.name, []).append((str(path), p.unit))
            elif number:
                findings.append({
                    "kind": "no_unit", "column": f.name, "files": [str(path)],
                    "message": f"{f.name!r} in {Path(path).name} is numeric and has no unit.",
                })
        files.append({"path": str(path), "columns": columns})
    for name, stated in seen.items():
        first_path, first = stated[0]
        for path, unit in stated[1:]:
            if U.same(first, unit):
                continue
            text = f"{name!r} is in {first} in {Path(first_path).name} and in {unit} in {Path(path).name}."
            kind = "currency" if U.is_currency_clash(first, unit) else "mismatch"
            try:
                scale, shift = U.linear(unit, first)
                text += f" One {unit} is {scale + shift:.9g} {first}."
            except U.CurrencyMismatch:
                text += " Combining them takes an exchange rate and its date."
            except U.UnitMismatch:
                text += " They measure different things."
            findings.append({"kind": kind, "column": name, "files": [first_path, path], "message": text})
    return {"files": files, "findings": findings}


def _check(args):
    report = inspect(args.files)
    bad = [f for f in report["findings"] if args.require_units or f["kind"] != "no_unit"]
    if args.json:
        print(json.dumps({"ok": not bad, **report}, indent=2, ensure_ascii=False))
        return int(bool(bad))
    for file in report["files"]:
        print(file["path"])
        width = max((len(c["name"]) for c in file["columns"]), default=0)
        for c in file["columns"]:
            print(f"  {c['name']:<{width}}  {c['unit'] or '-':<10} {', '.join(c['source'])}".rstrip())
    for f in report["findings"]:
        print(f"{'FAIL' if f in bad else 'note'}  {f['message']}")
    if not bad:
        print("ok")
    return int(bool(bad))


def _tag(args):
    import pyarrow as pa
    import pyarrow.parquet as pq

    from .frame import Frame

    pairs = [item.partition("=") for item in args.units]
    if not all(name and eq and unit for name, eq, unit in pairs):
        raise ValueError("Write units as column=unit, for example weight=kg.")
    out = Path(args.output)
    if out.exists():
        raise ValueError(f"{out} already exists and colpass will not overwrite it.")
    table = pq.read_table(args.file)
    old = {f.name: read_field(f) for f in table.schema}
    new = Frame(table, old).tag({name: unit for name, _, unit in pairs}, source=args.source or Path(args.file).name)
    pq.write_table(pa.Table.from_arrays(table.columns, schema=stamp(table.schema, new.passports)), out)
    print(f"Wrote {out}")
    return 0


def _demo(args):
    from .demo import run

    return run()


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    parser = argparse.ArgumentParser(prog="colpass", description="Column units and sources in Parquet files.")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(required=True)
    p = sub.add_parser("check", help="show units and fail when files disagree")
    p.add_argument("files", nargs="+")
    p.add_argument("--json", action="store_true")
    p.add_argument("--require-units", action="store_true", help="also fail on numeric columns without a unit")
    p.set_defaults(run=_check)
    p = sub.add_parser("tag", help="write a copy of a file with units on its columns")
    p.add_argument("file")
    p.add_argument("units", nargs="+", metavar="column=unit")
    p.add_argument("-o", "--output", required=True)
    p.add_argument("--source", help="recorded origin, the file name by default")
    p.set_defaults(run=_tag)
    p = sub.add_parser("demo", help="two teams, one in kg and one in lb")
    p.set_defaults(run=_demo)
    args = parser.parse_args(argv)
    try:
        return args.run(args)
    except (OSError, ValueError, KeyError) as exc:
        print(f"colpass: {exc.args[0] if isinstance(exc, KeyError) else exc}", file=sys.stderr)
        return 2
