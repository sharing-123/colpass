"""A frame whose columns keep their passports through the operations below."""

import math
import numbers
import sys
import warnings
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path

import narwhals as nw

from . import units as U
from .passport import Passport, is_index, read_field, stamp

ENGINES = ("pandas", "polars", "pyarrow", "duckdb")
AGGREGATES = ("sum", "mean", "median", "min", "max", "std", "var", "count", "n_unique")


class UnknownUnitWarning(UserWarning):
    """A known unit met a column without one, so the result has no unit."""


def _warn(message):
    # Point at the caller's line, whatever the depth inside this package.
    depth, frame = 1, sys._getframe(0)
    here = str(Path(__file__).parent)
    while frame.f_back and str(Path(frame.f_code.co_filename).parent) == here:
        frame, depth = frame.f_back, depth + 1
    warnings.warn(message, UnknownUnitWarning, stacklevel=depth)


def _where(passport, fallback):
    return " and ".join(passport.source) or fallback


def _unsure(name_a, a, name_b, b, outcome):
    """Warn when exactly one of two units is known."""
    if bool(a.unit) == bool(b.unit):
        return
    known, blank = ((name_a, a), (name_b, b)) if a.unit else ((name_b, b), (name_a, a))
    _warn(
        f"{blank[0]!r} has no unit ({_where(blank[1], 'no source recorded')}) and {known[0]!r} is in "
        f"{known[1].unit}, so {outcome}. Tag it if you know its unit."
    )


def _refuse(action, name_a, a, name_b, b, sides=("the left side", "the right side")):
    """Build the error for two known units that do not match."""
    text = (
        f"Cannot {action}. {name_a!r} is in {a.unit} ({_where(a, sides[0])}) "
        f"and {name_b!r} is in {b.unit} ({_where(b, sides[1])})."
    )
    if U.is_currency_clash(a.unit, b.unit):
        return U.CurrencyMismatch(
            f"{text} Currencies have no fixed factor. Convert one side with "
            f"convert({name_b}={a.unit!r}, rate=colpass.Rate(...)), which asks for the rate and its date."
        )
    try:
        scale, shift = U.linear(b.unit, a.unit)
    except U.UnitError:
        return U.UnitMismatch(f"{text} They measure different things, so no conversion exists.")
    how = f"multiplies by {scale:.9g}" + (f" and adds {shift:.9g}" if shift else "")
    return U.UnitMismatch(f"{text} convert({name_b}={a.unit!r}) on the second one {how}.")


@dataclass(frozen=True)
class Rate:
    """An exchange rate, `one unit of base = value units of quote`, on a date."""

    base: str
    quote: str
    value: float
    on: str | date

    def __post_init__(self):
        for code in (self.base, self.quote):
            if code not in U.CURRENCIES:
                raise U.UnitError(f"{code!r} is not a currency code colpass knows.")
        if not (isinstance(self.value, numbers.Real) and math.isfinite(self.value) and self.value > 0):
            raise U.UnitError(f"An exchange rate must be a positive number, got {self.value!r}.")
        day = self.on if isinstance(self.on, date) else date.fromisoformat(self.on)
        object.__setattr__(self, "on", day.isoformat()[:10])

    def __str__(self):
        return f"1 {self.base} = {self.value:g} {self.quote} on {self.on}"

    def linear(self, a, b):
        step = f"{self.quote}/{self.base}"
        for power, factor in ((1, self.value), (-1, 1 / self.value)):
            middle = U.multiply(a, step, power)
            if U.parse(middle).dimensionality == U.parse(b).dimensionality:
                return factor * U.linear(middle, b)[0], 0.0
        raise U.CurrencyMismatch(f"The rate {self} does not take {a} to {b}.")


def quantity(value, unit):
    """A number with a unit, for use next to a column."""
    return U.registry().Quantity(value, U.parse(unit))


class Column:
    """One column of a Frame, lazy, with units checked as expressions are built."""

    __hash__ = None
    __array_ufunc__ = None  # numpy scalars must defer to the reflected operators

    def __init__(self, frame, expr, passport, name):
        self._frame, self._expr, self.passport, self._name = frame, expr, passport, name

    @property
    def unit(self):
        return self.passport.unit

    def __repr__(self):
        return f"<Column {self._name} [{self.unit or 'unknown'}]>"

    def __bool__(self):
        raise TypeError("A Column has no single truth value. Use & and | to combine conditions.")

    def _new(self, expr, passport, name):
        return Column(self._frame, expr, passport, name)

    def _operand(self, other, verb):
        """Return (expr, passport, name), passport None for a bare number."""
        if isinstance(other, Column):
            if other._frame is not self._frame:
                raise ValueError(
                    f"Cannot {verb} columns of two different frames, their rows may not line up. Join them first."
                )
            return other._expr, other.passport, other._name
        if hasattr(other, "magnitude") and hasattr(other, "units"):
            unit = U.spell(other.units)
            value = other.magnitude
            # A literal states its own unit, so bringing it over is not a guess.
            if verb in ("add", "subtract", "compare") and self.unit and unit != self.unit:
                offset = U.has_offset(self.unit) or U.has_offset(unit)
                if not offset and U.parse(unit).dimensionality == U.parse(self.unit).dimensionality:
                    value, unit = value * U.linear(unit, self.unit)[0], self.unit
            return nw.lit(value), Passport(unit), f"{other:~C}"
        return other, None, repr(other)

    def _sum(self, other, sign, flip=False):
        verb = "add" if sign > 0 else "subtract"
        expr, p, name = self._operand(other, verb)
        label = f"{self._name} {'+' if sign > 0 else '-'} {name}"
        if p is None:
            if isinstance(other, numbers.Number) and other != 0 and self.unit not in (None, "1"):
                raise U.UnitMismatch(
                    f"Cannot {verb} the bare number {other!r} and {self._name!r}, which is in {self.unit}. "
                    f"Say what it measures with colpass.quantity({other!r}, {self.unit!r})."
                )
            p, unit = Passport(), self.unit
            if flip and sign < 0 and unit and U.has_offset(unit):
                raise U.UnitMismatch(f"Cannot negate {self._name!r}, {unit} has an arbitrary zero.")
        elif self.unit is None or p.unit is None:
            unit = None
            _unsure(self._name, self.passport, name, p, "the result has no unit")
        else:
            try:
                unit = U.add(self.unit, p.unit, sign)
            except U.UnitMismatch as exc:
                if U.same(self.unit, p.unit):
                    raise U.UnitMismatch(f"Cannot {verb} {self._name!r} and {name!r}. {exc}") from None
                raise _refuse(verb, self._name, self.passport, name, p) from None
        left, right = (expr, self._expr) if flip else (self._expr, expr)
        return self._new(left + right if sign > 0 else left - right, self.passport.derive(unit, p), label)

    def _product(self, other, power, flip=False):
        verb = "multiply" if power > 0 else "divide"
        expr, p, name = self._operand(other, verb)
        label = f"{self._name} {'*' if power > 0 else '/'} {name}"
        a, b = self.unit, "1" if p is None else p.unit
        if a is None or b is None:
            unit = None
            if p is not None:
                _unsure(self._name, self.passport, name, p, "the result has no unit")
        else:
            try:
                unit = U.multiply(b, a, power) if flip else U.multiply(a, b, power)
            except U.UnitMismatch as exc:
                raise U.UnitMismatch(f"Cannot {verb} {self._name!r} and {name!r}. {exc}") from None
        left, right = (expr, self._expr) if flip else (self._expr, expr)
        return self._new(left * right if power > 0 else left / right, self.passport.derive(unit, p or Passport()), label)

    def _compare(self, other, op):
        expr, p, name = self._operand(other, "compare")
        if p is not None and self.unit and p.unit and not U.same(self.unit, p.unit):
            raise _refuse("compare", self._name, self.passport, name, p)
        if p is not None:
            _unsure(self._name, self.passport, name, p, "the comparison cannot be checked")
        return self._new(getattr(self._expr, op)(expr), self.passport.derive(None, p or Passport()), "condition")

    def _logic(self, other, op):
        if not isinstance(other, Column) or other._frame is not self._frame:
            raise TypeError("Conditions combine only with conditions on the same frame.")
        return self._new(
            getattr(self._expr, op)(other._expr), self.passport.derive(None, other.passport), "condition"
        )

    def __add__(self, o): return self._sum(o, 1)
    def __radd__(self, o): return self._sum(o, 1, flip=True)
    def __sub__(self, o): return self._sum(o, -1)
    def __rsub__(self, o): return self._sum(o, -1, flip=True)
    def __mul__(self, o): return self._product(o, 1)
    def __rmul__(self, o): return self._product(o, 1, flip=True)
    def __truediv__(self, o): return self._product(o, -1)
    def __rtruediv__(self, o): return self._product(o, -1, flip=True)
    def __eq__(self, o): return self._compare(o, "__eq__")
    def __ne__(self, o): return self._compare(o, "__ne__")
    def __lt__(self, o): return self._compare(o, "__lt__")
    def __le__(self, o): return self._compare(o, "__le__")
    def __gt__(self, o): return self._compare(o, "__gt__")
    def __ge__(self, o): return self._compare(o, "__ge__")
    def __and__(self, o): return self._logic(o, "__and__")
    def __or__(self, o): return self._logic(o, "__or__")
    def __invert__(self): return self._new(~self._expr, self.passport, "condition")


class Frame:
    """A native table plus one passport per column. The table is never modified."""

    def __init__(self, native, passports=None):
        if isinstance(native, Frame):
            raise TypeError("This is already a colpass Frame.")
        _check_names(native)
        self._nw = nw.from_native(native)
        self.columns = list(self._nw.collect_schema().names())
        given = dict(passports or {})
        self._require(given)
        self.passports = {c: given.get(c, Passport()) for c in self.columns}

    @property
    def native(self):
        """The pandas, Polars, PyArrow or DuckDB object underneath."""
        return nw.to_native(self._nw)

    @property
    def units(self):
        return {c: p.unit for c, p in self.passports.items()}

    def __repr__(self):
        kind = str(self._nw.implementation).lower()
        width = max((len(c) for c in self.columns), default=0)
        rows = [f"<colpass.Frame on {kind}, {len(self.columns)} columns>"]
        for c, p in self.passports.items():
            rows.append(f"  {c:<{width}}  {p.unit or 'unknown':<10} {', '.join(p.source)}".rstrip())
        return "\n".join(rows)

    def _require(self, names):
        missing = [n for n in names if n not in self.columns]
        if missing:
            raise KeyError(f"No column {missing[0]!r}. This frame has {', '.join(map(repr, self.columns))}.")

    def _with(self, frame, passports):
        return Frame(nw.to_native(frame), passports)

    def __getitem__(self, name):
        self._require([name])
        return Column(self, nw.col(name), self.passports[name], name)

    def tag(self, units=None, *, source=None, descriptions=None):
        """State units, a source, or descriptions. Values are not touched."""
        units, descriptions = dict(units or {}), dict(descriptions or {})
        self._require([*units, *descriptions])
        out = dict(self.passports)
        for c, u in units.items():
            unit = None if u is None else U.canonical(u)
            old = out[c].unit
            if old and unit and not U.same(old, unit):
                raise U.UnitMismatch(
                    f"{c!r} already says {old}. tag() only labels, it does not convert. Use convert({c}={unit!r}), "
                    f"or clear a wrong label first with tag({{{c!r}: None}})."
                )
            out[c] = replace(out[c], unit=unit)
        for c, text in descriptions.items():
            out[c] = replace(out[c], description=text)
        if source is not None:
            out = {c: replace(p, source=(str(source),)) for c, p in out.items()}
        return self._with(self._nw, out)

    def select(self, *names):
        self._require(names)
        return self._with(self._nw.select(*names), {n: self.passports[n] for n in names})

    def drop(self, *names):
        self._require(names)
        return self.select(*(c for c in self.columns if c not in names))

    def rename(self, mapping):
        self._require(mapping)
        new = [mapping.get(c, c) for c in self.columns]
        if len(set(new)) != len(new):
            raise ValueError("Renaming would leave two columns with the same name.")
        return self._with(self._nw.rename(dict(mapping)), dict(zip(new, self.passports.values())))

    def filter(self, condition):
        self._own(condition)
        return self._with(self._nw.filter(condition._expr), self.passports)

    def assign(self, **columns):
        for c in columns.values():
            self._own(c)
        # Every expression refers to the frame as it was, so one call is enough.
        frame = self._nw.with_columns(**{n: c._expr for n, c in columns.items()})
        return self._with(frame, {**self.passports, **{n: c.passport for n, c in columns.items()}})

    def _own(self, column):
        if not isinstance(column, Column):
            raise TypeError(f"Expected a column of this frame such as frame['x'], got {type(column).__name__}.")
        if column._frame is not self:
            raise ValueError("That column belongs to another frame. Build it from this one.")

    def convert(self, *, rate=None, **units):
        """Rescale columns to new units, and record the exchange rate if one is used."""
        self._require(units)
        exprs, passports = {}, dict(self.passports)
        for c, target in units.items():
            p, target = self.passports[c], U.canonical(target)
            if p.unit is None:
                raise U.UnitError(f"{c!r} has no unit, so there is nothing to convert from. Tag it first.")
            used = ()
            if rate is not None and U.is_currency_clash(p.unit, target):
                scale, shift = rate.linear(p.unit, target)
                used = (str(rate),)
            else:
                try:
                    scale, shift = U.linear(p.unit, target)
                except U.CurrencyMismatch:
                    raise U.CurrencyMismatch(
                        f"{c!r} is in {p.unit} and there is no fixed factor to {target}. "
                        f"Pass rate=colpass.Rate(base, quote, value, date)."
                    ) from None
                except U.UnitMismatch as exc:
                    raise U.UnitMismatch(f"Cannot convert {c!r}. {exc}") from None
            if (scale, shift) != (1.0, 0.0):
                exprs[c] = nw.col(c) * scale + shift if shift else nw.col(c) * scale
            passports[c] = replace(p.derive(target), rates=(*p.rates, *used))
        return self._with(self._nw.with_columns(**exprs) if exprs else self._nw, passports)

    def join(self, other, on, how="inner"):
        """Join on equal keys. Overlapping names from `other` gain `_right`."""
        if how not in ("inner", "left"):
            raise ValueError(f"how must be 'inner' or 'left', got {how!r}.")
        keys = [on] if isinstance(on, str) else list(on)
        self._require(keys)
        other._require(keys)
        _same_engine([self, other])
        out = dict(self.passports)
        for k in keys:
            a, b = self.passports[k], other.passports[k]
            if a.unit and b.unit and not U.same(a.unit, b.unit):
                raise _refuse("join", k, a, k, b)
            _unsure(k, a, k, b, "the join key cannot be checked")
        for c, p in other.passports.items():
            if c not in keys:
                name = f"{c}_right" if c in self.columns else c
                if name in out:
                    raise ValueError(f"The join would produce {name!r} twice. Rename {c!r} on one side first.")
                out[name] = p
        frame = self._nw.join(other._nw, on=keys, how=how, suffix="_right")
        return self._with(frame, out)

    def agg(self, by=(), **outputs):
        """Aggregate, e.g. agg("site", total=("weight", "sum"))."""
        by = [by] if isinstance(by, str) else list(by)
        self._require(by)
        exprs, passports = [], {k: self.passports[k] for k in by}
        for name, (col, how) in outputs.items():
            self._require([col])
            if how not in AGGREGATES:
                raise ValueError(f"Unknown aggregate {how!r}. Use one of {', '.join(AGGREGATES)}.")
            if name in by:
                raise ValueError(f"{name!r} is already a grouping column.")
            p = self.passports[col]
            try:
                passports[name] = p.derive(U.aggregate(p.unit, how))
            except U.UnitMismatch as exc:
                raise U.UnitMismatch(f"Cannot take the {how} of {col!r}. {exc}") from None
            exprs.append(getattr(nw.col(col), how)().alias(name))
        if by and self._nw.implementation.is_pyarrow() and "median" in {how for _, how in outputs.values()}:
            raise NotImplementedError(
                "PyArrow only estimates a grouped median and can be far off on small groups. "
                "Move the frame first, for example with to('polars')."
            )
        if not exprs:
            raise ValueError("Name at least one output, such as total=('weight', 'sum').")
        frame = self._nw.group_by(*by).agg(*exprs) if by else self._nw.select(*exprs)
        return self._with(frame, passports)

    def adopt(self, native, keep=()):
        """Wrap a table made outside colpass. Only the columns in `keep` stay vouched for."""
        self._require(keep)
        out = Frame(native, {c: self.passports[c] for c in keep})
        everything = Passport().derive(None, *self.passports.values())
        return Frame(native, {c: p if c in keep else replace(everything, rates=()) for c, p in out.passports.items()})

    def to_arrow(self):
        """A pyarrow Table with the passports in its field metadata."""
        import pyarrow as pa

        frame = self._nw.collect("pyarrow") if isinstance(self._nw, nw.LazyFrame) else self._nw
        native = nw.to_native(frame)
        # from_pandas keeps the index description that pandas needs on the way back.
        table = pa.Table.from_pandas(native) if frame.implementation.is_pandas() else frame.to_arrow()
        return pa.Table.from_arrays(table.columns, schema=stamp(table.schema, self.passports))

    def to(self, engine):
        """The same frame on another engine, passports included."""
        return from_arrow(self.to_arrow(), engine)

    def write_parquet(self, path):
        import pyarrow.parquet as pq

        pq.write_table(self.to_arrow(), path)


def _check_names(native):
    if hasattr(native, "iloc"):  # pandas
        names = native.columns
        if names.nlevels > 1:
            raise TypeError("Columns with a MultiIndex are not supported. Flatten the names first.")
        if not names.is_unique:
            raise ValueError(f"Column {names[names.duplicated()][0]!r} appears twice. Names must be unique.")
        bad = [n for n in names if not isinstance(n, str)]
        if bad:
            raise TypeError(f"Column names must be strings, found {bad[0]!r}.")


def _same_engine(frames):
    kinds = [str(f._nw.implementation).lower() for f in frames]
    if len(set(kinds)) > 1:
        raise TypeError(f"These frames live on {' and '.join(dict.fromkeys(kinds))}. Move one with to(...).")


def tag(native, units=None, *, source=None, descriptions=None):
    """Wrap a table and state the units of its columns."""
    return Frame(native).tag(units, source=source, descriptions=descriptions)


def from_arrow(table, engine="pandas"):
    """Wrap an Arrow table, reading passports from its field metadata."""
    if engine not in ENGINES:
        raise ValueError(f"Unknown engine {engine!r}. Use one of {', '.join(ENGINES)}.")
    passports = {f.name: read_field(f) for f in table.schema}
    if engine != "pandas":
        # An unnamed pandas index travels as a column that means nothing elsewhere.
        table = table.select([i for i, n in enumerate(table.column_names) if not is_index(n)])
    if engine == "pandas":
        native = table.to_pandas()
    elif engine == "polars":
        import polars as pl

        native = pl.from_arrow(table)
    elif engine == "duckdb":
        import duckdb

        # The default connection, so that two frames can meet in one query.
        native = duckdb.from_arrow(table)
    else:
        native = table
    names = nw.from_native(native).collect_schema().names()
    return Frame(native, {c: p for c, p in passports.items() if c in names})


def read_parquet(path, engine="pandas"):
    """Read one file. Columns without a recorded source get the file's name."""
    import pyarrow.parquet as pq

    frame = from_arrow(pq.read_table(path), engine)
    name = Path(path).name
    return Frame(
        frame.native, {c: p if p.source else replace(p, source=(name,)) for c, p in frame.passports.items()}
    )


def concat(frames):
    """Stack frames that share columns. Every unit has to agree."""
    frames = list(frames)
    if not frames:
        raise ValueError("Nothing to concatenate.")
    _same_engine(frames)
    first = frames[0]
    sides = [f"frame {i + 1}" for i in range(len(frames))]
    for i, f in enumerate(frames[1:], 1):
        if set(f.columns) != set(first.columns):
            odd = sorted(set(f.columns) ^ set(first.columns))
            raise ValueError(f"Frame {i + 1} does not have the same columns as the first. They differ in {odd}.")
    passports = {}
    for c in first.columns:
        stack = [f.passports[c] for f in frames]
        known = [i for i, p in enumerate(stack) if p.unit]
        for i in known[1:]:
            if not U.same(stack[known[0]].unit, stack[i].unit):
                a, b = known[0], i
                raise _refuse("stack these frames", c, stack[a], c, stack[b], (sides[a], sides[b]))
        if known and len(known) < len(stack):
            blank = next(i for i, p in enumerate(stack) if not p.unit)
            _warn(
                f"{c!r} is in {stack[known[0]].unit} in {_where(stack[known[0]], sides[known[0]])} but has no unit in "
                f"{_where(stack[blank], sides[blank])}, so the stacked column has none. Tag it if you know its unit."
            )
        passports[c] = stack[0].merge(*stack[1:])
    stacked = nw.concat([f._nw.select(*first.columns) for f in frames], how="vertical")
    return Frame(nw.to_native(stacked), passports)
