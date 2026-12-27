"""Validate a local CSV collection against an explicit JSON contract."""
import csv
import json
import math
from datetime import date
from pathlib import Path


class ContractError(ValueError):
    """Invalid contract or inaccessible input."""


def _names(value, label):
    if not isinstance(value, list) or not all(isinstance(x, str) and x.strip() for x in value) or len(set(value)) != len(value):
        raise ContractError(f"{label} must be a list of distinct nonempty strings")
    return value


def _contract(path):
    try:
        spec = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise ContractError("Cannot read JSON contract") from exc
    if not isinstance(spec, dict) or set(spec) - {"tables", "foreign_keys"}:
        raise ContractError("Expected a contract with tables and optional foreign_keys")
    tables = spec.get("tables")
    if not isinstance(tables, dict) or not tables:
        raise ContractError("tables must be a nonempty object")
    for name, t in tables.items():
        if not name.strip() or not isinstance(t, dict) or set(t) - {"file", "columns", "primary_key"}:
            raise ContractError("Invalid table definition")
        if not isinstance(t.get("file"), str) or not t["file"].strip():
            raise ContractError(f"{name}: missing filename")
        cols = t.get("columns")
        if not isinstance(cols, dict) or not cols:
            raise ContractError(f"{name}: columns must be a nonempty object")
        for col, rule in cols.items():
            if not col.strip() or not isinstance(rule, dict) or set(rule) - {"type", "required", "min", "max", "choices"}:
                raise ContractError(f"{name}: invalid column definition")
            typ = rule.get("type", "text")
            if typ not in ("text", "integer", "number", "date", "boolean"):
                raise ContractError(f"{name}: unknown type")
            if "required" in rule and type(rule["required"]) is not bool:
                raise ContractError("required must be boolean")
            for bound in ("min", "max"):
                if bound in rule and (typ not in ("integer","number") or type(rule[bound]) not in (int,float) or not math.isfinite(rule[bound])):
                    raise ContractError("Numeric bounds require finite numbers")
            if "min" in rule and "max" in rule and rule["min"] > rule["max"]:
                raise ContractError("min must not exceed max")
            if "choices" in rule:
                _names(rule["choices"], "choices")
        pk = _names(t.get("primary_key", []), "primary_key")
        if any(c not in cols for c in pk):
            raise ContractError("Unknown primary key column")
    fks = spec.get("foreign_keys", [])
    if not isinstance(fks, list):
        raise ContractError("foreign_keys must be a list")
    for fk in fks:
        if not isinstance(fk, dict) or set(fk) != {"table", "columns", "references", "target_columns"}:
            raise ContractError("Invalid foreign key")
        a, b = fk["table"], fk["references"]
        if not isinstance(a, str) or not isinstance(b, str) or a not in tables or b not in tables:
            raise ContractError("Unknown foreign key table")
        src, dst = _names(fk["columns"], "columns"), _names(fk["target_columns"], "target_columns")
        if not src or len(src) != len(dst) or any(c not in tables[a]["columns"] for c in src) or dst != tables[b].get("primary_key", []):
            raise ContractError("Foreign keys must target the complete primary key in declared order")
    return tables, fks


def _typed(value, rule):
    typ = rule.get("type", "text")
    if typ == "integer":
        if not value.lstrip("+-").isdigit():
            raise ValueError()
        v = int(value)
    elif typ == "number":
        v = float(value)
        if not math.isfinite(v):
            raise ValueError()
    elif typ == "date":
        v = date.fromisoformat(value)
        if v.isoformat() != value:
            raise ValueError()
    elif typ == "boolean":
        if value.casefold() not in ("true", "false"):
            raise ValueError()
        v = value
    else:
        v = value
    return v


def validate(contract, root=None):
    """Return a JSON-compatible report; do not disclose cell values.

    Row numbers are logical CSV records (header is record 1).
    Keys are compared as trimmed strings, preserving leading zeroes.
    """
    path = Path(contract)
    root = Path(root or path.parent).resolve()
    tables, fks = _contract(path)
    issues, data, keys, complete, counts = [], {}, {}, {}, {}
    def issue(table, row, column, code):
        issues.append({"table": table, "row": row, "column": column, "code": code})
    for name, t in tables.items():
        source = (root / t["file"]).resolve()
        if not source.is_relative_to(root):
            raise ContractError("Input paths must stay inside the data root")
        rows, keyset = [], set()
        complete[name] = False
        data[name], keys[name], counts[name] = rows, keyset, 0
        try:
            with source.open(encoding="utf-8-sig", newline="") as f:
                reader = csv.reader(f, strict=True)
                header = next(reader, [])
                if not header or any(not c.strip() for c in header) or len(header) != len(set(header)):
                    issue(name, 1, None, "invalid_header")
                    continue
                missing = set(t["columns"]) - set(header)
                for col in sorted(missing):
                    issue(name, 1, col, "missing_column")
                for col in sorted(set(header) - set(t["columns"])):
                    issue(name, 1, col, "unexpected_column")
                if missing:
                    continue
                malformed = False
                for i, values in enumerate(reader, 2):
                    counts[name] += 1
                    if len(values) != len(header):
                        issue(name, i, None, "row_width")
                        malformed = True
                        continue
                    row = dict(zip(header, (v.strip() for v in values)))
                    rows.append((i, row))
                    for col, rule in t["columns"].items():
                        value = row[col]
                        if not value:
                            if rule.get("required", False):
                                issue(name, i, col, "required")
                            continue
                        try:
                            v = _typed(value, rule)
                        except (ValueError, OverflowError):
                            issue(name, i, col, "type")
                            continue
                        if ("min" in rule and v < rule["min"]) or ("max" in rule and v > rule["max"]):
                            issue(name, i, col, "range")
                        if "choices" in rule and value not in rule["choices"]:
                            issue(name, i, col, "choice")
                    pk = t.get("primary_key", [])
                    if pk:
                        key = tuple(row[c] for c in pk)
                        if not all(key):
                            issue(name, i, ",".join(pk), "empty_primary_key")
                        elif key in keyset:
                            issue(name, i, ",".join(pk), "duplicate_primary_key")
                        else:
                            keyset.add(key)
                complete[name] = not malformed
        except (OSError, UnicodeError, csv.Error):
            issue(name, None, None, "unreadable_csv")
    for fk in fks:
        name, target = fk["table"], fk["references"]
        cols = fk["columns"]
        if not complete[name] or not complete[target]:
            issue(name, None, ",".join(cols), "foreign_key_check_incomplete")
            continue
        for i, row in data[name]:
            key = tuple(row[c] for c in cols)
            if not any(key):
                continue
            if not all(key):
                issue(name, i, ",".join(cols), "partial_foreign_key")
            elif key not in keys[target]:
                issue(name, i, ",".join(cols), "orphan_foreign_key")
    return {"valid": not issues, "row_counts": counts, "issue_count": len(issues), "issues": issues}
