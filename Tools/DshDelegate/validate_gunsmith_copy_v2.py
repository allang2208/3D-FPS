#!/usr/bin/env python3
"""Zero-LLM L0 structural & V2 copy validator for FPSGAME gunsmith catalogs.

Compares every staged JSON in <stage_dir>/outputs/ against its exact baseline in
Content/ColdSteelData/ and enforces:
  1. Strict structural lock: NO non-copy field may be added, removed, or modified
     (id, name, stats, dict-type effects, base, cost, icon, mesh, sockets, transforms, etc.).
  2. V2 copy budgets:
     - appearance: <= 24 chars, no ASCII/snake_case IDs, not duplicating description
     - description: <= 32 chars, single line, no %, no hand-written numeric delta, no forbidden terms
     - list-type effects: every text <= 16 chars (zero UI pill truncation), no essays, valid benefit
     - special_effects: every item uses '短标题｜正文', <= 3 paragraphs (<= 4 if baseline >= 4),
       single paragraph <= 68 chars, total <= 175 chars, non-empty if baseline non-empty.
  3. Cross-weapon consistency for gunsmith.json (same slot/id keeps identical effects except
     known weapon-specific overrides).

Exit code: 0 = PASS, 1 = FAIL, 2 = config error.
"""

from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

FORBIDDEN_TERMS = [
    "瞄准耗时",
    "ADS瞄准",
    "开镜时间",
    "正常换弹",
    "后坐力控制",
    "后坐力减少",
    "枪械稳定性增加",
    "改造暴击率",
    "暴击率加成",
    "暴击伤害加成",
    "百分点",
    "百分之",
    "TODO",
    "TBD",
    "FIXME",
]

ASCII_ID_RE = re.compile(r"^[A-Za-z0-9_.\-/]+$")
DESC_DELTA_RE = re.compile(r"(增加|减少|提高|降低)\s*[0-9]")
MECH_NUM_RE = re.compile(r"[0-9]+(?:\.[0-9]+)?(?:%|秒|层|次|米|厘米|×|倍)")

# Hard semantic-constraint preservation guard for special_effects compression
SEMANTIC_GUARDS = [
    ("不重置", ["不重置", "冷却不重", "不刷新冷却"]),
    ("不叠加", ["不叠加", "不可叠加"]),
    ("不触发", ["不触发", "无法触发"]),
    ("挥空", ["挥空"]),
    ("破韧", ["破韧"]),
    ("精英", ["精英", "普通或已破韧"]),
    ("首领", ["首领", "普通或已破韧"]),
    ("双持", ["双持"]),
    ("目标死亡", ["目标死亡"]),
    ("不消耗", ["不消耗", "不额外耗", "不耗", "免耗"]),
    ("不返还", ["不返还", "不退还", "直接丢弃"]),
    ("暴击", ["暴击"]),
]

# Documented cross-weapon exceptions in gunsmith.json (stats/effects intentionally differ per gun)
GUNSMITH_CROSS_EXCEPTIONS = {
    ("magazine", "ext_mag"),
    ("reload_device", "false"),
    ("reload_device", "super90_tube_loader"),
    ("stock", "sniper_skeleton_stock"),
}


def is_module_appearance_only(filename: str) -> bool:
    return filename.endswith("-modules.json") or filename == "shared-sword-pommels.json"


def strip_copy_fields(obj: Any, module_only: bool) -> Any:
    """Return a deep copy with ONLY allowed copy fields normalized away for structural equality."""
    if isinstance(obj, list):
        return [strip_copy_fields(x, module_only) for x in obj]
    if isinstance(obj, dict):
        out: dict[str, Any] = {}
        is_option = "id" in obj and any(k in obj for k in ("description", "appearance", "special_effects", "effects"))
        for k, v in obj.items():
            if module_only:
                if k == "appearance" and isinstance(v, str):
                    out[k] = "__COPY_APPEARANCE__"
                else:
                    out[k] = strip_copy_fields(v, module_only)
            else:
                if k == "appearance" and isinstance(v, str):
                    out[k] = "__COPY_APPEARANCE__"
                elif k == "description" and isinstance(v, str) and is_option:
                    out[k] = "__COPY_DESC__"
                elif k == "special_effects" and isinstance(v, list) and is_option:
                    out[k] = "__COPY_SE__"
                elif k == "effects" and isinstance(v, list) and is_option:
                    # List-type UI effects are copy-editable; dict-type effects (staff) stay strictly locked!
                    out[k] = "__COPY_EFFECTS_LIST__"
                else:
                    out[k] = strip_copy_fields(v, module_only)
        return out
    return obj


def first_diff_path(a: Any, b: Any, path: str = "$") -> str | None:
    if type(a) is not type(b):
        return f"{path}: type {type(a).__name__} != {type(b).__name__}"
    if isinstance(a, dict):
        ak, bk = set(a.keys()), set(b.keys())
        if ak != bk:
            missing = sorted(ak - bk)[:4]
            added = sorted(bk - ak)[:4]
            return f"{path}: keys differ (missing={missing}, added={added})"
        for k in sorted(a.keys()):
            d = first_diff_path(a[k], b[k], f"{path}.{k}")
            if d:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}: list len {len(a)} != {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            d = first_diff_path(x, y, f"{path}[{i}]")
            if d:
                return d
        return None
    if a != b:
        return f"{path}: {a!r} != {b!r}"
    return None


def collect_options_paired(base_obj: Any, new_obj: Any, path: str = "") -> list[tuple[str, dict[str, Any], dict[str, Any]]]:
    out: list[tuple[str, dict[str, Any], dict[str, Any]]] = []
    if isinstance(base_obj, dict) and isinstance(new_obj, dict):
        is_opt = (
            "id" in base_obj
            and not isinstance(base_obj.get("allowed"), list)
            and any(k in base_obj for k in ("description", "appearance", "special_effects", "effects"))
        )
        if is_opt:
            out.append((f"{path}/{base_obj['id']}", base_obj, new_obj))
        for k in base_obj:
            if k in new_obj and isinstance(base_obj[k], (dict, list)):
                if is_opt and k in ("effects", "special_effects"):
                    continue
                out.extend(collect_options_paired(base_obj[k], new_obj[k], f"{path}.{k}" if path else k))
    elif isinstance(base_obj, list) and isinstance(new_obj, list):
        for i, (b, n) in enumerate(zip(base_obj, new_obj)):
            if isinstance(b, (dict, list)):
                out.extend(collect_options_paired(b, n, f"{path}[{i}]"))
    return out


def collect_appearances_paired(base_obj: Any, new_obj: Any, path: str = "") -> list[tuple[str, str, str]]:
    out: list[tuple[str, str, str]] = []
    if isinstance(base_obj, dict) and isinstance(new_obj, dict):
        if "appearance" in base_obj and isinstance(base_obj["appearance"], str):
            label = str(base_obj.get("id") or path or "root")
            out.append((label, base_obj["appearance"], str(new_obj.get("appearance", ""))))
        for k in base_obj:
            if k in new_obj and isinstance(base_obj[k], (dict, list)):
                out.extend(collect_appearances_paired(base_obj[k], new_obj[k], f"{path}.{k}" if path else k))
    elif isinstance(base_obj, list) and isinstance(new_obj, list):
        for i, (b, n) in enumerate(zip(base_obj, new_obj)):
            if isinstance(b, (dict, list)):
                out.extend(collect_appearances_paired(b, n, f"{path}[{i}]"))
    return out


def check_forbidden(text: str, where: str, errors: list[str]) -> None:
    for term in FORBIDDEN_TERMS:
        if term in text:
            errors.append(f"{where}: 含禁用词 {term!r}")
    if re.search(r"。 [^\"\n]", text):
        errors.append(f"{where}: 含「。 」拼接残句")


def validate_file(fn: str, base_path: Path, staged_path: Path) -> tuple[list[str], list[str], dict[str, Any]]:
    errors: list[str] = []
    warnings: list[str] = []
    stats: dict[str, Any] = {"file": fn}

    if not staged_path.exists():
        return [f"{fn}: 暂存产出文件不存在 ({staged_path})"], [], stats
    if not base_path.exists():
        return [f"{fn}: 基线文件不存在 ({base_path})"], [], stats

    try:
        base_data = json.loads(base_path.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        return [f"{fn}: 基线 JSON 解析失败 ({exc})"], [], stats
    try:
        new_data = json.loads(staged_path.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        return [f"{fn}: 产出 JSON 解析失败 ({exc})"], [], stats

    module_only = is_module_appearance_only(fn)
    diff = first_diff_path(strip_copy_fields(base_data, module_only), strip_copy_fields(new_data, module_only))
    if diff:
        errors.append(f"{fn}: 非文案字段被改动（严禁修改数值/结构/资产路径）-> {diff}")
        return errors, warnings, stats

    if module_only:
        pairs = collect_appearances_paired(base_data, new_data)
        stats["appearances"] = len(pairs)
        for label, b_app, n_app in pairs:
            where = f"{fn}::{label}.appearance"
            if b_app.strip() and not n_app.strip():
                errors.append(f"{where}: 原有外观被清空")
                continue
            if "\n" in n_app or "\r" in n_app:
                errors.append(f"{where}: 不允许换行")
            if len(n_app) > 24:
                errors.append(f"{where}: 超过 24 字上限 ({len(n_app)}字): {n_app!r}")
            if n_app and ASCII_ID_RE.match(n_app):
                errors.append(f"{where}: 禁止填英文内部 ID {n_app!r}")
            check_forbidden(n_app, where, errors)
        return errors, warnings, stats

    pairs = collect_options_paired(base_data, new_data)
    stats["options"] = len(pairs)
    changed_opts = 0

    for label, b_opt, n_opt in pairs:
        where_opt = f"{fn}::{label}"
        b_desc = str(b_opt.get("description") or "")
        n_desc = str(n_opt.get("description") or "")
        b_app = str(b_opt.get("appearance") or "") if isinstance(b_opt.get("appearance"), str) else ""
        n_app = str(n_opt.get("appearance") or "") if isinstance(n_opt.get("appearance"), str) else ""
        b_se = b_opt.get("special_effects") if isinstance(b_opt.get("special_effects"), list) else []
        n_se = n_opt.get("special_effects") if isinstance(n_opt.get("special_effects"), list) else []
        b_eff = b_opt.get("effects") if isinstance(b_opt.get("effects"), list) else None
        n_eff = n_opt.get("effects") if isinstance(n_opt.get("effects"), list) else None

        if (b_desc, b_app, b_se, b_eff) != (n_desc, n_app, n_se, n_eff):
            changed_opts += 1

        # 1) appearance
        if "appearance" in n_opt and isinstance(n_opt["appearance"], str):
            if n_app:
                if "\n" in n_app or "\r" in n_app:
                    errors.append(f"{where_opt}.appearance: 不允许换行")
                if len(n_app) > 24:
                    errors.append(f"{where_opt}.appearance: 超过 24 字 ({len(n_app)}字): {n_app!r}")
                if ASCII_ID_RE.match(n_app):
                    errors.append(f"{where_opt}.appearance: 禁止填英文内部 ID {n_app!r}")
                if n_desc and (n_app == n_desc or (len(n_app) >= 8 and n_app in n_desc) or (len(n_desc) >= 8 and n_desc in n_app)):
                    errors.append(f"{where_opt}.appearance: 与 description 重复/包含，请区分外观标签与配件定位")
                check_forbidden(n_app, f"{where_opt}.appearance", errors)

        # 2) description
        if "description" in n_opt and isinstance(n_opt["description"], str):
            if b_desc.strip() and not n_desc.strip():
                errors.append(f"{where_opt}.description: 原有说明被清空")
            if "\n" in n_desc or "\r" in n_desc:
                errors.append(f"{where_opt}.description: 必须单句无换行")
            if len(n_desc) > 32:
                errors.append(f"{where_opt}.description: 超过 32 字 ({len(n_desc)}字): {n_desc!r}")
            if "%" in n_desc:
                errors.append(f"{where_opt}.description: 禁止手写 % 百分比: {n_desc!r}")
            if DESC_DELTA_RE.search(n_desc):
                errors.append(f"{where_opt}.description: 禁止手写增减数字: {n_desc!r}")
            check_forbidden(n_desc, f"{where_opt}.description", errors)

        # 3) list-type effects
        if b_eff is not None:
            if not isinstance(n_eff, list):
                errors.append(f"{where_opt}.effects: 必须保持为列表")
            else:
                b_is_dict = any(isinstance(x, dict) for x in b_eff)
                for idx, item in enumerate(n_eff):
                    if b_is_dict:
                        if not isinstance(item, dict) or "text" not in item or "benefit" not in item:
                            errors.append(f"{where_opt}.effects[{idx}]: 必须为 {{text, benefit}} 对象")
                            continue
                        if item["benefit"] not in (-1, 0, 1):
                            errors.append(f"{where_opt}.effects[{idx}]: benefit 必须为 -1/0/1")
                        txt = str(item["text"])
                    else:
                        if not isinstance(item, str):
                            errors.append(f"{where_opt}.effects[{idx}]: 必须为字符串")
                            continue
                        txt = item
                    if not txt.strip():
                        errors.append(f"{where_opt}.effects[{idx}]: 空文本")
                        continue
                    if len(txt) > 16:
                        errors.append(f"{where_opt}.effects[{idx}]: 超过 16 字将被 UI 截断 ({len(txt)}字): {txt!r}")
                    if "｜" in txt:
                        errors.append(f"{where_opt}.effects[{idx}]: 禁止在 effects 放「标题｜正文」机制段: {txt!r}")
                    check_forbidden(txt, f"{where_opt}.effects[{idx}]", errors)

                # Guard: if baseline option had non-empty stats and non-empty effects, don't wipe all stat effects
                b_stats = b_opt.get("stats") or {}
                if isinstance(b_stats, dict) and b_stats and b_eff and not n_eff:
                    errors.append(f"{where_opt}.effects: 含有 stats 数值却被清空了全部 effects")

        # 4) special_effects
        if "special_effects" in n_opt and isinstance(n_opt["special_effects"], list):
            if b_se and not n_se:
                errors.append(f"{where_opt}.special_effects: 原有特效被清空")
            max_paras = 4 if len(b_se) >= 4 else 3
            if len(n_se) > max_paras:
                errors.append(f"{where_opt}.special_effects: 段落数 {len(n_se)} > 上限 {max_paras}")
            total_se_chars = 0
            for idx, para in enumerate(n_se):
                if not isinstance(para, str) or not para.strip():
                    errors.append(f"{where_opt}.special_effects[{idx}]: 必须为非空字符串")
                    continue
                total_se_chars += len(para)
                if "\n" in para or "\r" in para:
                    errors.append(f"{where_opt}.special_effects[{idx}]: 单段内不允许换行")
                if "｜" not in para:
                    errors.append(f"{where_opt}.special_effects[{idx}]: 必须使用「短标题｜正文」格式: {para[:30]!r}")
                else:
                    head, body = para.split("｜", 1)
                    if not (2 <= len(head.strip()) <= 8):
                        errors.append(f"{where_opt}.special_effects[{idx}]: 短标题长度应为 2-8 字: {head!r}")
                    if not body.strip():
                        errors.append(f"{where_opt}.special_effects[{idx}]: 正文为空")
                if len(para) > 68:
                    errors.append(f"{where_opt}.special_effects[{idx}]: 单段超过 68 字 ({len(para)}字): {para[:36]!r}...")
                check_forbidden(para, f"{where_opt}.special_effects[{idx}]", errors)
            if total_se_chars > 175:
                errors.append(f"{where_opt}.special_effects: 总字数超过 175 字 ({total_se_chars}字)")

            # Soft audit warning if distinct mechanic numbers changed
            if b_se and n_se:
                b_joined = " ".join(str(x) for x in b_se)
                n_joined = " ".join(str(x) for x in n_se)
                b_nums = set(MECH_NUM_RE.findall(b_joined))
                n_nums = set(MECH_NUM_RE.findall(n_joined))
                dropped = sorted(b_nums - n_nums)
                if dropped:
                    warnings.append(f"{where_opt}.special_effects: 数值核对提示（原含 {dropped}，请确认非遗漏硬数值）")
                for label, syns in SEMANTIC_GUARDS:
                    if label in b_joined and not any(s in n_joined for s in syns):
                        errors.append(f"{where_opt}.special_effects: 压缩遗漏关键机制约束 {label!r}")

    # 5) Firearm cross-weapon consistency for gunsmith.json
    if fn == "gunsmith.json" and isinstance(new_data.get("weapons"), list):
        shared_eff: dict[tuple[str, str], dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
        for w in new_data["weapons"]:
            wid = w.get("id", "?")
            for slot, arr in (w.get("options") or {}).items():
                for o in arr:
                    oid = o.get("id", "?")
                    if (slot, oid) in GUNSMITH_CROSS_EXCEPTIONS:
                        continue
                    sig = json.dumps(o.get("effects") or [], ensure_ascii=False)
                    shared_eff[(slot, oid)][sig].append(wid)
        for (slot, oid), variants in sorted(shared_eff.items()):
            if len(variants) > 1:
                summary = {k[:40]: v[:3] for k, v in variants.items()}
                errors.append(f"gunsmith.json::cross({slot}/{oid}): 跨枪 effects 不一致 ({len(variants)} 种写法): {summary}")

    stats["changed_options"] = changed_opts
    return errors, warnings, stats


def main() -> int:
    parser = argparse.ArgumentParser(description="L0 V2 copy & structural lock validator for gunsmith catalogs")
    parser.add_argument("--stage-dir", required=True, help="Path to Work/DshDelegate/<task_id>")
    parser.add_argument("--project-root", default=str(Path(__file__).resolve().parents[2]), help="FPSGAME root dir")
    parser.add_argument("--max-print", type=int, default=20, help="Max errors to print to stdout")
    args = parser.parse_args()

    stage_dir = Path(args.stage_dir).resolve()
    project_root = Path(args.project_root).resolve()
    manifest_path = stage_dir / "handoff_manifest.json"
    if not manifest_path.exists():
        print(f"V2_CHECK_ERROR: missing {manifest_path}")
        return 2

    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    all_errors: list[str] = []
    all_warnings: list[str] = []
    file_stats: list[dict[str, Any]] = []

    for item in manifest.get("outputs", []):
        staged = (stage_dir / item["staged"]).resolve()
        dest_rel = item.get("dest")
        if not dest_rel:
            continue
        base_path = (project_root / dest_rel).resolve()
        fn = Path(dest_rel).name
        errs, warns, st = validate_file(fn, base_path, staged)
        all_errors.extend(errs)
        all_warnings.extend(warns)
        file_stats.append(st)

    detail_path = stage_dir / "v2_copy_audit.json"
    detail_path.write_text(
        json.dumps(
            {
                "status": "PASS" if not all_errors else "FAIL",
                "files_checked": len(file_stats),
                "error_count": len(all_errors),
                "warning_count": len(all_warnings),
                "errors": all_errors,
                "warnings": all_warnings,
                "stats": file_stats,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    status = "PASS" if not all_errors else "FAIL"
    print(f"V2_COPY_GATE: {status} (files={len(file_stats)}, errors={len(all_errors)}, mech_num_warnings={len(all_warnings)})")
    for e in all_errors[: args.max_print]:
        print(f"  [ERR] {e}")
    if len(all_errors) > args.max_print:
        print(f"  ... (+{len(all_errors) - args.max_print} more errors, see {detail_path.name})")
    if not all_errors and all_warnings:
        print(f"  [INFO] {len(all_warnings)} mechanic-number diff notes saved in {detail_path.name}")
    return 0 if not all_errors else 1


if __name__ == "__main__":
    sys.exit(main())
