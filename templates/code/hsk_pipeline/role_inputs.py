"""Capture the bytes used for a run and read the approved columns from that snapshot."""
from __future__ import annotations

import argparse
import csv
from contextlib import ExitStack
from copy import deepcopy
from dataclasses import dataclass
from datetime import date, datetime
from hashlib import sha256
from io import BytesIO, StringIO
import json
import math
from pathlib import Path
import re
import struct
from zipfile import BadZipFile, ZipFile



MAX_FILES = 64
MAX_INPUT_BYTES = 128 * 1024 * 1024
MAX_CELLS = 2_000_000
MAX_SHEET_COLUMNS = 1024
ROLE = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,62}\Z")
TYPES = {"text", "number", "integer", "boolean", "date", "datetime"}


def _field_names(spec):
    fields, keys = spec.get("fields", []), spec.get("keys", [])
    if not isinstance(fields, list) or len(fields) > MAX_SHEET_COLUMNS:
        raise ValueError("invalid selected field count")
    for field in fields:
        if not isinstance(field, dict) or set(field) != {"name", "type", "unit"}:
            raise ValueError("each field needs a name, type and unit")
        if not all(isinstance(v, str) and v for v in field.values()) or field["type"] not in TYPES:
            raise ValueError("invalid field name, type or unit")
    names = [f["name"] for f in fields]
    if (len(set(names)) != len(names) or not isinstance(keys, list)
            or any(not isinstance(k, str) or k not in names for k in keys) or len(set(keys)) != len(keys)):
        raise ValueError("duplicate fields or invalid keys")
    return names


def _validate_spec(spec):
    kind, fmt = spec.get("kind"), spec.get("format")
    if kind not in ("raw", "auxiliary", "preprocessing_workbook") or fmt not in ("bytes", "csv", "xlsx"):
        raise ValueError("invalid input kind or format")
    allowed = {"role", "kind", "format", "distributable", "acquisition"}
    if fmt != "bytes":
        allowed.update(("fields", "keys", "format_sensitive", "rows"))
        _field_names(spec)
    if fmt == "xlsx":
        allowed.add("sheet")
        if not isinstance(spec.get("sheet"), str) or not spec["sheet"].strip():
            raise ValueError("declare the actual worksheet")
    if set(spec) - allowed:
        raise ValueError("unsupported input read policy")
    for flag in ("distributable", "format_sensitive"):
        if flag in spec and type(spec[flag]) is not bool:
            raise ValueError(f"{flag} must be Boolean")
    if "acquisition" in spec and (not isinstance(spec["acquisition"], str) or not spec["acquisition"].strip()):
        raise ValueError("acquisition must describe how to obtain the source")
    if "rows" in spec:
        interval = spec["rows"]
        if (not isinstance(interval, list) or len(interval) != 2 or any(type(v) is not int for v in interval)
                or not 2 <= interval[0] <= interval[1] <= MAX_CELLS):
            raise ValueError("rows must be inclusive first and last data row (header = 1)")


def validate_roles(roles):
    if (not isinstance(roles, list) or not 0 < len(roles) <= MAX_FILES
            or any(not isinstance(spec, dict) for spec in roles)):
        raise ValueError("input_roles must declare a bounded nonempty list of roles")
    names = set()
    for spec in roles:
        role = spec.get("role")
        if not isinstance(role, str) or not ROLE.fullmatch(role) or role.casefold() in names:
            raise ValueError("invalid or duplicate role")
        names.add(role.casefold())
        _validate_spec(spec)
    if sum(spec["kind"] == "preprocessing_workbook" for spec in roles) > 1:
        raise ValueError("only one accepted preprocessing workbook may be selected")


def _number(value, kind, fmt):
    if fmt == "csv":
        if kind == "integer":
            if not re.fullmatch(r"[+-]?\d+", value):
                raise ValueError("integer expected")
            return int(value)
        value = float(value)
    if type(value) in (int, float) and math.isfinite(value):
        if kind == "number":
            return float(value)
        if int(value) == value:
            return int(value)
    raise ValueError(f"expected {kind}, found {value!r}")


def _coerce(value, kind, fmt):
    if value is None or (fmt == "csv" and value == ""):
        return None
    if kind in ("number", "integer"):
        return _number(value, kind, fmt)
    if kind == "text" and isinstance(value, str):
        return value
    if kind == "boolean":
        if type(value) is bool:
            return value
        if fmt == "csv" and value in ("true", "false"):
            return value == "true"
    if kind in ("date", "datetime"):
        cls = date if kind == "date" else datetime
        if fmt == "csv":
            value = cls.fromisoformat(value)
        if kind == "date" and type(value) is datetime and value.time() == datetime.min.time():
            return value.date()
        if type(value) is cls:
            return value
    raise ValueError(f"expected {kind}, found {type(value).__name__}")


def _value_bytes(v):
    # Prefix every payload with its type and length. Floating point uses binary64.
    if v is None:
        return b"m"
    if type(v) is bool:
        return b"b1" if v else b"b0"
    if type(v) is float:
        return b"n" + struct.pack(">d", v)
    if type(v) is int:
        return b"i" + str(v).encode("ascii")
    if type(v) is date:
        return b"d" + v.isoformat().encode("ascii")
    if type(v) is datetime:
        return b"t" + v.isoformat(timespec="microseconds").encode("ascii")
    return b"s" + v.encode("utf-8")


def _record(digest, value):
    raw = json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True, allow_nan=False).encode("utf-8")
    digest.update(len(raw).to_bytes(8, "big"))
    digest.update(raw)


def _open_rows(raw, spec, resources):
    if spec["format"] == "csv":
        return csv.reader(StringIO(raw.decode("utf-8-sig"), newline=""), strict=True), None
    import openpyxl
    try:
        with ZipFile(BytesIO(raw)) as archive:
            if len(archive.infolist()) > 4096 or sum(f.file_size for f in archive.infolist()) > MAX_INPUT_BYTES:
                raise ValueError("XLSX exceeds the input read budget")
        tables = []
        for cached in (True, False):
            book = openpyxl.load_workbook(BytesIO(raw), read_only=True, data_only=cached, keep_links=False)
            resources.callback(book.close)
            table = book[spec["sheet"]]
            table.reset_dimensions()
            tables.append(table)
    except (BadZipFile, KeyError, SyntaxError) as exc:
        raise ValueError(f"cannot read worksheet {spec['sheet']}") from exc
    return tables[0].values, tables[1].iter_rows()


def _columns(rows, formulas, spec):
    header = next(rows, ())
    if not header or len(header) > MAX_SHEET_COLUMNS:
        raise ValueError("the first row must contain field names")
    names = [f["name"] for f in spec.get("fields", [])]
    selected = set(names) if spec["format"] == "xlsx" else set()
    columns = {}
    for index, name in enumerate(header):
        if selected and name not in selected:
            continue
        if not isinstance(name, str) or not name:
            raise ValueError("the first row must contain field names")
        if name in columns:
            raise ValueError("input contains duplicate field names")
        columns[name] = index
    if not names:
        names = list(header)
    missing = [name for name in names if name not in columns]
    if missing:
        raise ValueError(f"missing input fields: {missing}")
    positions = [columns[name] for name in names]
    if formulas is not None:
        cells = next(formulas)
        if any(cells[p].data_type in ("e", "f") for p in positions):
            raise ValueError("selected field names must be literal header cells")
    return header, names, positions


def _table_row(row, cells, positions, fields, fmt):
    values = [row[p] if p < len(row) else None for p in positions]
    formula = False
    if cells is not None:
        for p, value in zip(positions, values):
            typ = cells[p].data_type if p < len(cells) else None
            if typ == "e" or (typ == "f" and value is None):
                raise ValueError("selected cell has an error or a formula without a cached result")
            formula |= typ == "f"
    if fields:
        values = [_coerce(value, f["type"], fmt) for value, f in zip(values, fields)]
    return values, formula


def _checked_width(width, row_size, index, selected_xlsx):
    # Formatting outside the selected fields can extend an XLSX row.
    if selected_xlsx:
        width = max(width, row_size)
    if row_size > width or width > MAX_SHEET_COLUMNS or index * width > MAX_CELLS:
        raise ValueError("input exceeds the read budget or header width")
    return width


def _read_rows(rows, formulas, header, names, positions, spec):
    keys = [names.index(name) for name in spec.get("keys", [])]
    interval = spec.get("rows")
    first, last = interval or (2, MAX_CELLS + 1)
    seen, contents = set(), []
    fields, fmt = spec.get("fields"), spec["format"]
    stable = bool(fields) and not spec.get("format_sensitive", False)
    values_digest = sha256()
    width = len(header)
    selected_xlsx = bool(fields) and fmt == "xlsx"
    for index, row in enumerate(rows, 2):
        if index > last:
            break
        width = _checked_width(width, len(row), index, selected_xlsx)
        cells = next(formulas) if formulas is not None else None
        if index < first:
            continue
        if fmt == "csv" and len(row) != len(header):
            raise ValueError("CSV row width differs from the header")
        values, formula = _table_row(row, cells, positions, fields, fmt)
        stable &= not formula
        if keys:
            key = tuple(values[k] for k in keys)
            if None in key or key in seen:
                raise ValueError(f"missing or duplicate input key at row {index}")
            seen.add(key)
        contents.append(values)
        if fields:
            for value in values:
                atom = _value_bytes(value)
                values_digest.update(len(atom).to_bytes(4, "big"))
                values_digest.update(atom)
    if not contents or (interval and len(contents) != last - first + 1):
        raise ValueError("selected rows are missing")
    details = {"columns": names, "rows": len(contents), "column_count": len(names),
               "first_data_row": first, "last_data_row": first + len(contents) - 1}
    if fields:
        details["read_values_sha256"] = values_digest.hexdigest()
    if stable:
        digest = sha256()
        _record(digest, {k: v for k, v in spec.items() if k not in ("role", "kind", "distributable", "acquisition")})
        digest.update(values_digest.digest())
        details["canonical_value_sha256"] = digest.hexdigest()
    return contents, details


def read_table(raw, spec):
    import pandas as pd
    with ExitStack() as resources:
        rows, formulas = _open_rows(raw, spec, resources)
        header, names, positions = _columns(rows, formulas, spec)
        try:
            contents, details = _read_rows(rows, formulas, header, names, positions, spec)
        except csv.Error as exc:
            raise ValueError("invalid CSV input") from exc
    return pd.DataFrame(contents, columns=names, dtype=object), details


def member_digest(members, *, semantic=False):
    """Use declaration order. Names locate files and never contribute to this digest."""
    digest = sha256()
    for member in members:
        digest.update(member["role"].encode("ascii") + b"\0")
        value = member["byte_sha256"]
        if semantic:
            digest.update(member["kind"].encode("ascii") + b"\0")
            _record(digest, member["read_policy"])
            if member["kind"] != "preprocessing_workbook":
                value = member.get("canonical_value_sha256", value)
        digest.update(bytes.fromhex(value))
    return digest.hexdigest()


@dataclass
class RoleSnapshot:
    values: dict
    input_members: list
    trusted_members: list
    paths: dict
    raw: dict

    @property
    def data_sha256(self):
        return member_digest([m for m in self.trusted_members if m["kind"] != "auxiliary"])

    @property
    def auxiliary_data_sha256(self):
        members = [m for m in self.trusted_members if m["kind"] == "auxiliary"]
        return member_digest(members) if members else None

    def load_tables(self, config, audit):
        for member in self.input_members:
            audit.record("Info", member["role"], member["name"], member["byte_sha256"])
        return self.values

    def verify_current(self):
        for member in self.input_members:
            with self.paths[member["role"]].open("rb") as stream:
                digest = sha256()
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(block)
            if digest.hexdigest() != member["byte_sha256"]:
                raise ValueError(f"{member['role']}: input changed during execution")


def capture_roles(roles, bindings):
    """Read named attachments once. Computation and member identities use the same bytes."""
    validate_roles(roles)
    if not isinstance(bindings, dict) or set(bindings) != {s["role"] for s in roles}:
        raise ValueError("input bindings must match the declared roles")
    total = 0
    values, members, trusted, paths, originals = {}, [], [], {}, {}
    for spec in roles:
        role = spec["role"]
        path = Path(bindings[role]).absolute()
        if any(ch in path.name for ch in ("\\", ":", "\0")):
            raise ValueError("input name must be a portable basename")
        if not path.is_file() or any(path.samefile(p) for p in paths.values()):
            raise ValueError(f"{role}: expected an independent file")
        if path.stat().st_size > MAX_INPUT_BYTES - total:
            raise ValueError("inputs exceed the total byte budget")
        with path.open("rb") as stream:
            raw = stream.read(MAX_INPUT_BYTES - total + 1)
        total += len(raw)
        if total > MAX_INPUT_BYTES:
            raise ValueError("inputs exceed the total byte budget")
        identity = {"role": role, "name": path.name, "byte_sha256": sha256(raw).hexdigest()}
        fact = {**identity, "kind": spec["kind"], "read_policy": deepcopy({
            k: v for k, v in spec.items() if k not in ("distributable", "acquisition")})}
        if spec["format"] == "bytes":
            values[role] = raw
        else:
            values[role], table = read_table(raw, spec)
            fact.update(table)
            identity.update({key: val for key, val in table.items() if key != "canonical_value_sha256"})
        for key in ("distributable", "acquisition"):
            if key in spec:
                fact[key] = spec[key]
        members.append(identity)
        trusted.append(fact)
        paths[role] = path
        originals[role] = raw
    return RoleSnapshot(values, members, trusted, paths, originals)


def role_bindings_cli(roles):
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", action="append", metavar="ROLE=PATH", required=True)
    values = {}
    for arg in parser.parse_args().input:
        role, sep, path = arg.partition("=")
        if not sep or not path or role in values:
            parser.error("--input requires a unique ROLE=PATH")
        values[role] = Path(path)
    if set(values) != {s["role"] for s in roles}:
        parser.error("--input roles differ from the source declaration")
    return values
