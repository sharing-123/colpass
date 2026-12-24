"""The passport itself and its encoding in Arrow field metadata."""

import json
import re
from dataclasses import dataclass, field, replace

from . import units as U

KEY = b"colpass"
VERSION = 1


class PassportError(ValueError):
    """Field metadata claims to be a passport but cannot be read as one."""


@dataclass(frozen=True)
class Passport:
    """What is known about one column. A unit of None means nobody has said."""

    unit: str | None = None
    source: tuple[str, ...] = ()
    description: str | None = None
    rates: tuple[str, ...] = ()
    extra: dict = field(default_factory=dict, hash=False)

    def __post_init__(self):
        if self.unit is not None:
            object.__setattr__(self, "unit", U.canonical(self.unit))

    def __bool__(self):
        return bool(self.unit or self.source or self.description or self.rates or self.extra)

    def derive(self, unit, *others):
        """Passport of a column computed from this one and `others`."""
        everyone = (self, *others)
        return Passport(
            unit=unit,
            source=_union(p.source for p in everyone),
            rates=_union(p.rates for p in everyone),
        )

    def merge(self, *others):
        """Passport of the same column stacked from several frames."""
        everyone = (self, *others)
        known = [p.unit for p in everyone]
        out = self.derive(None if None in known else self.unit, *others)
        if all(p.description == self.description for p in others):
            out = replace(out, description=self.description)
        if all(p.extra == self.extra for p in others):
            out = replace(out, extra=self.extra)
        return out

    def encode(self):
        body = {"v": VERSION}
        if self.unit is not None:
            body["unit"] = self.unit
        if self.source:
            body["source"] = list(self.source)
        if self.description:
            body["description"] = self.description
        if self.rates:
            body["rates"] = list(self.rates)
        body.update({k: v for k, v in self.extra.items() if k not in body})
        return json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()

    @classmethod
    def decode(cls, raw):
        try:
            body = json.loads(raw)
        except ValueError as exc:
            raise PassportError(f"The passport is not valid JSON ({exc}).") from exc
        if not isinstance(body, dict):
            raise PassportError("The passport is not a JSON object.")
        version = body.pop("v", None)
        if type(version) is not int or version < 1:
            raise PassportError(f"The passport has no usable version, found {version!r}.")
        if version > VERSION:
            raise PassportError(
                f"The passport is version {version} and this colpass reads up to {VERSION}. Upgrade colpass."
            )
        unit, text = body.pop("unit", None), body.pop("description", None)
        source, rates = body.pop("source", []), body.pop("rates", [])
        for name, value in (("unit", unit), ("description", text)):
            if value is not None and not isinstance(value, str):
                raise PassportError(f"The passport field {name!r} must be a string.")
        for name, value in (("source", source), ("rates", rates)):
            if not isinstance(value, list) or not all(isinstance(s, str) for s in value):
                raise PassportError(f"The passport field {name!r} must be a list of strings.")
        try:
            return cls(unit, tuple(source), text, tuple(rates), body)
        except U.UnitError as exc:
            raise PassportError(str(exc)) from exc


def _union(groups):
    return tuple(dict.fromkeys(item for group in groups for item in group))


def is_index(name):
    """True for the column pandas adds to carry an index that has no name."""
    return re.fullmatch(r"__index_level_\d+__", name) is not None


def read_field(f):
    """Passport stored on an Arrow field, blank when there is none."""
    raw = (f.metadata or {}).get(KEY)
    if raw is None:
        return Passport()
    try:
        return Passport.decode(raw)
    except PassportError as exc:
        raise PassportError(f"Column {f.name!r}. {exc}") from exc


def stamp(schema, passports):
    """Return `schema` with passports written on its fields, other metadata kept."""
    import pyarrow as pa

    out = []
    for f in schema:
        p = passports.get(f.name)
        if p:
            f = f.with_metadata({**(f.metadata or {}), KEY: p.encode()})
        out.append(f)
    return pa.schema(out, metadata=schema.metadata)
