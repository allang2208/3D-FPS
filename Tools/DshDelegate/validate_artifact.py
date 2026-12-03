#!/usr/bin/env python3
"""Zero-LLM deterministic L0 validator for DSH-delegated numeric tables and copywriting assets.

Supports JSON (list, nested path, or id->object map), CSV, and plain text/Markdown.
Exit code: 0 = PASS, 1 = FAIL, 2 = invocation/config error.
"""

from __future__ import annotations

import argparse
import ast
import collections
import csv
import json
import math
import operator
import re
import sys
from pathlib import Path
from typing import Any

PLACEHOLDER_RE = re.compile(r"(\{[^{}]+\}|%(?:\d+\$)?[-+#0 ]*\d*(?:\.\d+)?[diouxXeEfFgGcrs]|<[^<>\s][^<>]*>)")

SAFE_BINOPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
SAFE_UNARYOPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}
SAFE_FUNCS = {
    "min": min,
    "max": max,
    "abs": abs,
    "round": round,
    "sqrt": math.sqrt,
}


def safe_eval_expr(expr: str, env: dict[str, float]) -> float:
    tree = ast.parse(expr, mode="eval")

    def _eval(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return _eval(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.Name):
            if node.id not in env:
                raise KeyError(f"missing variable '{node.id}'")
            return float(env[node.id])
        if isinstance(node, ast.BinOp) and type(node.op) in SAFE_BINOPS:
            return float(SAFE_BINOPS[type(node.op)](_eval(node.left), _eval(node.right)))
        if isinstance(node, ast.UnaryOp) and type(node.op) in SAFE_UNARYOPS:
            return float(SAFE_UNARYOPS[type(node.op)](_eval(node.operand)))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in SAFE_FUNCS:
            args = [_eval(a) for a in node.args]
            return float(SAFE_FUNCS[node.func.id](*args))
        raise ValueError(f"unsupported expression node: {type(node).__name__}")

    return _eval(tree)


def detect_format(file_path: Path, fmt: str) -> str:
    if fmt and fmt != "auto":
        return fmt.lower()
    ext = file_path.suffix.lower()
    if ext == ".json":
        return "json"
    if ext == ".csv":
        return "csv"
    return "text"


def extract_json_records(data: Any, records_path: str | None) -> list[dict[str, Any]]:
    cur = data
    if records_path:
        for part in records_path.split("."):
            if not isinstance(cur, dict) or part not in cur:
                raise ValueError(f"records_path '{records_path}' not found at '{part}'")
            cur = cur[part]
    if isinstance(cur, list):
        records: list[dict[str, Any]] = []
        for idx, item in enumerate(cur):
            if not isinstance(item, dict):
                raise ValueError(f"record at index {idx} is {type(item).__name__}, expected object")
            records.append(item)
        return records
    if isinstance(cur, dict):
        records = []
        for k, v in cur.items():
            if not isinstance(v, dict):
                raise ValueError(f"record for key '{k}' is {type(v).__name__}, expected object")
            row = dict(v)
            row.setdefault("_key", k)
            records.append(row)
        return records
    raise ValueError(f"expected list or object for JSON records, got {type(cur).__name__}")


def load_records(file_path: Path, fmt: str, records_path: str | None) -> tuple[list[dict[str, Any]], str]:
    raw_text = file_path.read_text(encoding="utf-8-sig")
    if fmt == "json":
        data = json.loads(raw_text)
        return extract_json_records(data, records_path), raw_text
    if fmt == "csv":
        reader = csv.DictReader(raw_text.splitlines())
        if not reader.fieldnames:
            raise ValueError("CSV file has no header row")
        return [dict(r) for r in reader], raw_text
    return [], raw_text


def parse_number(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        if math.isnan(val) or math.isinf(val):
            return None
        return float(val)
    if isinstance(val, str):
        s = val.strip()
        if not s:
            return None
        try:
            num = float(s)
            if math.isnan(num) or math.isinf(num):
                return None
            return num
        except ValueError:
            return None
    return None


def extract_placeholders(text: str) -> collections.Counter[str]:
    return collections.Counter(PLACEHOLDER_RE.findall(text))


def resolve_path(path_str: str, base_dir: Path) -> Path:
    p = Path(path_str)
    return p if p.is_absolute() else (base_dir / p).resolve()


def validate_text_file(raw_text: str, rules: dict[str, Any], errors: list[str], stats: dict[str, Any]) -> None:
    lines = raw_text.splitlines()
    stats["lines"] = len(lines)
    stats["chars"] = len(raw_text)

    min_lines = rules.get("min_lines")
    max_lines = rules.get("max_lines")
    if min_lines is not None and len(lines) < int(min_lines):
        errors.append(f"line count {len(lines)} < min_lines {min_lines}")
    if max_lines is not None and len(lines) > int(max_lines):
        errors.append(f"line count {len(lines)} > max_lines {max_lines}")

    min_chars = rules.get("min_chars")
    max_chars = rules.get("max_chars")
    if min_chars is not None and len(raw_text) < int(min_chars):
        errors.append(f"char count {len(raw_text)} < min_chars {min_chars}")
    if max_chars is not None and len(raw_text) > int(max_chars):
        errors.append(f"char count {len(raw_text)} > max_chars {max_chars}")

    for sub in rules.get("forbidden_substrings", []):
        if sub in raw_text:
            errors.append(f"forbidden substring found: {sub!r}")
    for pat in rules.get("required_regex", []):
        if not re.search(pat, raw_text, flags=re.MULTILINE):
            errors.append(f"required pattern missing: {pat!r}")
    for pat in rules.get("forbidden_regex", []):
        if re.search(pat, raw_text, flags=re.MULTILINE):
            errors.append(f"forbidden pattern matched: {pat!r}")


def validate_structured(
    records: list[dict[str, Any]],
    rules: dict[str, Any],
    base_dir: Path,
    fmt: str,
    errors: list[str],
    stats: dict[str, Any],
) -> None:
    stats["record_count"] = len(records)

    min_rec = rules.get("min_records")
    max_rec = rules.get("max_records")
    if min_rec is not None and len(records) < int(min_rec):
        errors.append(f"record_count {len(records)} < min_records {min_rec}")
    if max_rec is not None and len(records) > int(max_rec):
        errors.append(f"record_count {len(records)} > max_records {max_rec}")

    id_field: str | None = rules.get("id_field")
    required_fields: list[str] = list(rules.get("required_fields", []))
    non_empty_fields: list[str] = list(rules.get("non_empty_fields", []))
    forbidden_subs: list[str] = list(rules.get("forbidden_substrings", []))
    numeric_fields: dict[str, dict[str, Any]] = rules.get("numeric_fields", {})
    text_fields: dict[str, dict[str, Any]] = rules.get("text_fields", {})
    formulas: list[dict[str, Any]] = list(rules.get("formulas", []))

    # Optional baseline
    baseline_by_id: dict[str, dict[str, Any]] = {}
    if rules.get("baseline_file"):
        bpath = resolve_path(rules["baseline_file"], base_dir)
        if not bpath.exists():
            errors.append(f"baseline_file does not exist: {bpath}")
        else:
            bfmt = detect_format(bpath, rules.get("baseline_format", fmt))
            brecords, _ = load_records(bpath, bfmt, rules.get("baseline_records_path", rules.get("records_path")))
            if id_field:
                for br in brecords:
                    bid = br.get(id_field)
                    if bid is not None:
                        baseline_by_id[str(bid)] = br
            stats["baseline_record_count"] = len(brecords)

    seen_ids: set[str] = set()
    unique_text_seen: dict[str, dict[str, str]] = {f: {} for f, cfg in text_fields.items() if cfg.get("unique")}

    for idx, row in enumerate(records):
        row_label = f"row[{idx}]"
        row_id: str | None = None
        if id_field:
            raw_id = row.get(id_field)
            if raw_id is None or str(raw_id).strip() == "":
                errors.append(f"{row_label}: missing id_field '{id_field}'")
            else:
                row_id = str(raw_id)
                row_label = f"id={row_id}"
                if row_id in seen_ids:
                    errors.append(f"{row_label}: duplicate id_field '{id_field}'")
                seen_ids.add(row_id)

        for field in required_fields:
            if field not in row or row[field] is None:
                errors.append(f"{row_label}: missing required field '{field}'")

        for field in non_empty_fields:
            val = row.get(field)
            if val is None or str(val).strip() == "":
                errors.append(f"{row_label}: field '{field}' must be non-empty")

        # Numeric checks
        numeric_env: dict[str, float] = {}
        for k, v in row.items():
            parsed = parse_number(v)
            if parsed is not None:
                numeric_env[k] = parsed

        b_row = baseline_by_id.get(row_id) if (row_id and baseline_by_id) else None

        for field, cfg in numeric_fields.items():
            val = row.get(field)
            if val is None or (isinstance(val, str) and val.strip() == ""):
                if not cfg.get("allow_null", False):
                    errors.append(f"{row_label}.{field}: missing numeric value")
                continue
            num = parse_number(val)
            if num is None:
                errors.append(f"{row_label}.{field}: non-numeric value {val!r}")
                continue
            if cfg.get("integer_only") and not float(num).is_integer():
                errors.append(f"{row_label}.{field}: expected integer, got {num}")
            if "min" in cfg and num < float(cfg["min"]):
                errors.append(f"{row_label}.{field}: {num} < min {cfg['min']}")
            if "max" in cfg and num > float(cfg["max"]):
                errors.append(f"{row_label}.{field}: {num} > max {cfg['max']}")
            if "max_rel_delta" in cfg and b_row is not None and field in b_row:
                b_num = parse_number(b_row.get(field))
                if b_num is not None and abs(b_num) > 1e-12:
                    rel = abs(num - b_num) / abs(b_num)
                    if rel > float(cfg["max_rel_delta"]):
                        errors.append(
                            f"{row_label}.{field}: rel delta {rel:.3f} > max_rel_delta {cfg['max_rel_delta']} "
                            f"({b_num} -> {num})"
                        )

        # Formula checks
        for fcfg in formulas:
            fname = fcfg.get("name", fcfg.get("expr", "formula"))
            try:
                val = safe_eval_expr(str(fcfg["expr"]), numeric_env)
            except Exception as exc:
                errors.append(f"{row_label} formula '{fname}': eval error ({exc})")
                continue
            if "min" in fcfg and val < float(fcfg["min"]):
                errors.append(f"{row_label} formula '{fname}': {val:.4g} < min {fcfg['min']}")
            if "max" in fcfg and val > float(fcfg["max"]):
                errors.append(f"{row_label} formula '{fname}': {val:.4g} > max {fcfg['max']}")

        # Text checks
        for field, cfg in text_fields.items():
            raw_val = row.get(field)
            if raw_val is None:
                if not cfg.get("allow_null", False):
                    errors.append(f"{row_label}.{field}: missing text field")
                continue
            text = str(raw_val)
            tlen = len(text)
            if "min_chars" in cfg and tlen < int(cfg["min_chars"]):
                errors.append(f"{row_label}.{field}: len {tlen} < min_chars {cfg['min_chars']}")
            if "max_chars" in cfg and tlen > int(cfg["max_chars"]):
                errors.append(f"{row_label}.{field}: len {tlen} > max_chars {cfg['max_chars']}")
            for sub in forbidden_subs + list(cfg.get("forbidden_terms", [])):
                if sub and sub in text:
                    errors.append(f"{row_label}.{field}: forbidden term {sub!r}")
            for pat in cfg.get("required_regex", []):
                if not re.search(pat, text):
                    errors.append(f"{row_label}.{field}: missing regex {pat!r}")
            for pat in cfg.get("forbidden_regex", []):
                if re.search(pat, text):
                    errors.append(f"{row_label}.{field}: matched forbidden regex {pat!r}")
            if cfg.get("unique"):
                prev = unique_text_seen[field].get(text)
                if prev is not None:
                    errors.append(f"{row_label}.{field}: duplicate text (same as {prev})")
                else:
                    unique_text_seen[field][text] = row_label
            if cfg.get("preserve_placeholders_from_baseline") and b_row is not None and field in b_row:
                b_ph = extract_placeholders(str(b_row.get(field, "")))
                n_ph = extract_placeholders(text)
                if b_ph != n_ph:
                    errors.append(f"{row_label}.{field}: placeholders changed {dict(b_ph)} -> {dict(n_ph)}")

    # Baseline ID preservation checks
    if id_field and baseline_by_id:
        if rules.get("preserve_all_baseline_ids", False):
            missing = sorted(set(baseline_by_id.keys()) - seen_ids)
            if missing:
                errors.append(f"missing {len(missing)} baseline ids: {missing[:5]}")
        if rules.get("forbid_new_ids", False):
            added = sorted(seen_ids - set(baseline_by_id.keys()))
            if added:
                errors.append(f"unexpected {len(added)} new ids: {added[:5]}")

    # Monotonic group checks
    for mcfg in rules.get("monotonic_groups", []):
        group_by = mcfg.get("group_by")
        order_by = mcfg["order_by"]
        target_field = mcfg["field"]
        direction = mcfg.get("direction", "non_decreasing")

        groups: dict[str, list[tuple[float, float, str]]] = collections.defaultdict(list)
        for idx, row in enumerate(records):
            gkey = str(row.get(group_by, "__all__")) if group_by else "__all__"
            okey = parse_number(row.get(order_by))
            val = parse_number(row.get(target_field))
            if okey is None or val is None:
                continue
            rlabel = str(row.get(id_field, f"row[{idx}]")) if id_field else f"row[{idx}]"
            groups[gkey].append((okey, val, rlabel))

        for gkey, items in groups.items():
            items.sort(key=lambda x: x[0])
            for a, b in zip(items, items[1:]):
                if a[0] == b[0]:
                    continue
                ok = True
                if direction == "non_decreasing":
                    ok = b[1] >= a[1]
                elif direction == "increasing":
                    ok = b[1] > a[1]
                elif direction == "non_increasing":
                    ok = b[1] <= a[1]
                elif direction == "decreasing":
                    ok = b[1] < a[1]
                if not ok:
                    errors.append(
                        f"monotonic({group_by}={gkey}, {order_by}->{target_field} {direction}): "
                        f"{a[2]}({a[0]}:{a[1]}) -> {b[2]}({b[0]}:{b[1]})"
                    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Deterministic L0 validator for DSH outputs")
    parser.add_argument("--file", required=True, help="Target output file to validate")
    parser.add_argument("--rules", required=True, help="Path to JSON validation rules")
    parser.add_argument("--report", help="Optional path to write full JSON validation report")
    parser.add_argument("--max-print-errors", type=int, default=8, help="Max errors printed to stdout")
    args = parser.parse_args()

    target = Path(args.file).resolve()
    rules_path = Path(args.rules).resolve()
    if not rules_path.exists():
        print(f"STATUS: ERROR\nDETAIL: rules file not found: {rules_path}")
        return 2

    rules = json.loads(rules_path.read_text(encoding="utf-8-sig"))
    errors: list[str] = []
    stats: dict[str, Any] = {"file": str(target), "exists": target.exists()}

    if not target.exists():
        errors.append(f"target file not found: {target}")
    elif target.stat().st_size == 0:
        errors.append(f"target file is empty: {target}")
    else:
        fmt = detect_format(target, rules.get("format", "auto"))
        stats["format"] = fmt
        stats["bytes"] = target.stat().st_size
        try:
            records, raw_text = load_records(target, fmt, rules.get("records_path"))
            if fmt == "text":
                validate_text_file(raw_text, rules, errors, stats)
            else:
                validate_structured(records, rules, rules_path.parent, fmt, errors, stats)
        except Exception as exc:
            errors.append(f"parse/load error ({fmt}): {exc}")

    status = "PASS" if not errors else "FAIL"
    max_report = int(rules.get("max_errors_reported", 30))
    report = {
        "status": status,
        "error_count": len(errors),
        "errors": errors[:max_report],
        "stats": stats,
    }
    if args.report:
        rpath = Path(args.report).resolve()
        rpath.parent.mkdir(parents=True, exist_ok=True)
        rpath.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"L0_STATUS: {status} (errors={len(errors)}, format={stats.get('format', 'n/a')}, records={stats.get('record_count', stats.get('lines', 0))})")
    for err in errors[: args.max_print_errors]:
        print(f"  - {err}")
    if len(errors) > args.max_print_errors:
        print(f"  ... (+{len(errors) - args.max_print_errors} more errors)")

    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
