#!/usr/bin/env python3
"""Create a ready-to-paste DSH Desktop collaborative handoff pack under FPSGAME/Work/DshDelegate/<task_id>/.

Generates:
  - handoff_manifest.json (outputs, validation rules, destination mappings)
  - TASK_SPEC.md          (complete brief, constraints, Option-A staging boundary, self-check loop)
  - rules/*.rules.json    (copied or starter L0 validator rules)
  - validate.cmd          (ASCII batch runner calling validate_pack.py; DSH runs this directly)
  - START_PROMPT.txt      (1-line prompt for user to paste into DSH Desktop)
  - REVIEW_PROMPT.txt     (optional L1 cross-model review prompt for switching models in DSH)
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

MODE_DEFAULTS = {
    "copy": {
        "label": "批量文案 / 本地化 / 润色",
        "recommended_model": "workbuddy / deepseek-v4.1-flash (max)",
        "review_model": "workbuddy / kimi-k3.1-pro (max)",
    },
    "balance": {
        "label": "数值调参 / 平衡推演 / 源表批量生成",
        "recommended_model": "workbuddy / deepseek-v4-pro (max)",
        "review_model": "workbuddy / deepseek-v4.1-flash (max)",
    },
    "audit": {
        "label": "全库文本或数据审计 / 批量清洗",
        "recommended_model": "workbuddy / deepseek-v4.1-flash (max)",
        "review_model": "workbuddy / deepseek-v4-pro (max)",
    },
    "custom": {
        "label": "通用委托任务",
        "recommended_model": "workbuddy / deepseek-v4.1-flash (max)",
        "review_model": "workbuddy / deepseek-v4-pro (max)",
    },
}


def sanitize_task_id(raw: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", raw.strip())
    cleaned = re.sub(r"\.{2,}", "_", cleaned).strip(".")
    return cleaned or datetime.now().strftime("task_%Y%m%d_%H%M%S")


def default_rules_template(mode: str, staged_rel: str, baseline_abs: Path | None) -> dict[str, Any]:
    ext = Path(staged_rel).suffix.lower()
    fmt = "json" if ext == ".json" else ("csv" if ext == ".csv" else "text")
    rules: dict[str, Any] = {
        "format": fmt,
        "forbidden_substrings": ["TODO", "TBD", "FIXME"],
    }
    if fmt in ("json", "csv"):
        rules["min_records"] = 1
        rules["id_field"] = "id"
        rules["required_fields"] = ["id"]
        if baseline_abs is not None and baseline_abs.exists():
            rules["baseline_file"] = str(baseline_abs)
            rules["preserve_all_baseline_ids"] = True
        if mode == "balance":
            rules["numeric_fields"] = {}
            rules["monotonic_groups"] = []
            rules["formulas"] = []
        elif mode == "copy":
            rules["text_fields"] = {}
    else:
        rules["min_lines"] = 1
    return rules


def parse_output_spec(spec: str) -> tuple[str, str | None, str | None]:
    """Parse 'staged_rel[=dest_rel][|rules_path]'."""
    rules_part: str | None = None
    main = spec
    if "|" in spec:
        main, rules_part = spec.split("|", 1)
    if "=" in main:
        staged, dest = main.split("=", 1)
    else:
        staged, dest = main, None
    staged = staged.strip().replace("\\", "/")
    if not staged.startswith("outputs/"):
        staged = f"outputs/{staged}"
    dest = dest.strip().replace("\\", "/") if dest and dest.strip() else None
    rules_part = rules_part.strip() if rules_part and rules_part.strip() else None
    return staged, dest, rules_part


def copy_to_windows_clipboard(text: str) -> bool:
    try:
        proc = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                "[Console]::InputEncoding = [System.Text.UTF8Encoding]::new($false); "
                "$t = [Console]::In.ReadToEnd(); Set-Clipboard -Value $t",
            ],
            input=text,
            text=True,
            encoding="utf-8",
            capture_output=True,
            timeout=10,
        )
        return proc.returncode == 0
    except Exception:
        return False


def build_task_spec_md(
    task_id: str,
    title: str,
    mode: str,
    goal: str,
    stage_dir: Path,
    project_root: Path,
    inputs: list[Path],
    outputs: list[dict[str, Any]],
    extra_instructions: str,
) -> str:
    mode_info = MODE_DEFAULTS[mode]
    lines = [
        f"# DSH 协同任务单 · {title}",
        "",
        f"- **任务编号**：`{task_id}`",
        f"- **任务类型**：{mode_info['label']} (`{mode}`)",
        f"- **推荐模型**：`{mode_info['recommended_model']}`",
        f"- **工程根目录（只读参考）**：`{project_root.as_posix()}`",
        f"- **唯一允许写入目录（方案 A 暂存区）**：`{(stage_dir / 'outputs').as_posix()}`",
        "",
        "## 1. 任务目标",
        "",
        goal.strip(),
        "",
        "## 2. 严格边界（必须遵守）",
        "",
        f"1. **禁止直接修改工程正式文件**（`Source/`、`Content/`、`Config/`、`Docs/` 等一律只读）。",
        f"2. 所有产物**必须**写入暂存输出目录：`{(stage_dir / 'outputs').as_posix()}`。",
        "3. 不运行 UE 编辑器编译、不执行 `git commit` / `git push` / 删除操作。",
        "4. 保持既有 ID、字段结构、编码（UTF-8 无 BOM）与占位符（`{0}`、`%d`、富文本标签等）完整。",
        "",
        "## 3. 只读输入参考文件",
        "",
    ]
    if inputs:
        for p in inputs:
            lines.append(f"- `{p.as_posix()}`")
    else:
        lines.append("- （无额外指定参考文件；按需只读查阅工程内相关配置）")

    lines += ["", "## 4. 期望暂存产出清单", ""]
    for o in outputs:
        dest_note = f" → 验收后合入 `{o['dest']}`" if o.get("dest") else "（纯暂存分析产出）"
        rules_note = f"；校验规则 `{o['rules']}`" if o.get("rules") else ""
        lines.append(f"- 写入 `{(stage_dir / o['staged']).as_posix()}`{dest_note}{rules_note}")

    if extra_instructions.strip():
        lines += ["", "## 5. 详细约束与规范", "", extra_instructions.strip()]

    validate_cmd = (stage_dir / "validate.cmd").as_posix()
    lines += [
        "",
        "## 6. 交付前必做自检闭环（零主控 token）",
        "",
        f"1. 全部产物写完后，在终端执行：`\"{validate_cmd}\"`。",
        "2. 若输出 `PACK_STATUS: FAIL`，逐条按报错修复暂存文件并重跑 `validate.cmd`，直到出现 **`PACK_STATUS: PASS`**（最多自修 3 轮）。",
        "3. `PASS` 后，只需用 5 行以内中文汇报：改动条目数、关键变化摘要、是否有需要策划拍板的边界项。",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate a DSH Desktop collaborative handoff pack")
    parser.add_argument("--task-id", help="Task identifier (directory name under Work/DshDelegate/)")
    parser.add_argument("--mode", choices=sorted(MODE_DEFAULTS.keys()), default="copy", help="Task category")
    parser.add_argument("--title", required=True, help="Short human-readable task title")
    parser.add_argument("--goal", default="", help="Concise task goal description")
    parser.add_argument("--spec-file", help="Optional Markdown file containing detailed constraints/instructions")
    parser.add_argument("--input", dest="inputs", action="append", default=[], help="Read-only reference file path")
    parser.add_argument(
        "--output",
        dest="outputs",
        action="append",
        required=True,
        help="Output spec: 'staged_rel[=dest_rel][|rules_json_path]'. Repeatable.",
    )
    parser.add_argument("--project-root", default=str(Path(__file__).resolve().parents[2]), help="FPSGAME root dir")
    parser.add_argument("--copy-clipboard", action="store_true", help="Copy START_PROMPT.txt to Windows clipboard")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing stage directory if present")
    args = parser.parse_args()

    project_root = Path(args.project_root).resolve()
    tools_dir = Path(__file__).resolve().parent
    task_id = sanitize_task_id(args.task_id) if args.task_id else datetime.now().strftime(f"{args.mode}_%Y%m%d_%H%M%S")
    stage_dir = (project_root / "Work" / "DshDelegate" / task_id).resolve()

    if stage_dir.exists() and not args.overwrite:
        print(f"HANDOFF_ERROR: stage directory already exists: {stage_dir} (pass --overwrite to reuse)")
        return 2

    (stage_dir / "outputs").mkdir(parents=True, exist_ok=True)
    (stage_dir / "rules").mkdir(parents=True, exist_ok=True)

    resolved_inputs: list[Path] = []
    for inp in args.inputs:
        p = Path(inp)
        rp = p.resolve() if p.is_absolute() else (project_root / p).resolve()
        resolved_inputs.append(rp)

    manifest_outputs: list[dict[str, Any]] = []
    for idx, raw_out in enumerate(args.outputs):
        staged_rel, dest_rel, rules_src = parse_output_spec(raw_out)
        rule_name = f"{idx:02d}_{Path(staged_rel).stem}.rules.json"
        rule_rel = f"rules/{rule_name}"
        rule_dst = stage_dir / rule_rel

        if rules_src:
            rsrc_path = Path(rules_src)
            rsrc_abs = rsrc_path.resolve() if rsrc_path.is_absolute() else (project_root / rsrc_path).resolve()
            if not rsrc_abs.exists():
                print(f"HANDOFF_ERROR: rules file not found: {rsrc_abs}")
                return 2
            shutil.copy2(rsrc_abs, rule_dst)
        else:
            baseline_abs = (project_root / dest_rel).resolve() if dest_rel else None
            tmpl = default_rules_template(args.mode, staged_rel, baseline_abs)
            rule_dst.write_text(json.dumps(tmpl, ensure_ascii=False, indent=2), encoding="utf-8")

        manifest_outputs.append(
            {
                "name": Path(staged_rel).name,
                "staged": staged_rel,
                "dest": dest_rel,
                "rules": rule_rel,
            }
        )

    extra_instructions = ""
    if args.spec_file:
        sp = Path(args.spec_file)
        sp_abs = sp.resolve() if sp.is_absolute() else (project_root / sp).resolve()
        extra_instructions = sp_abs.read_text(encoding="utf-8-sig")

    goal_text = args.goal.strip() or f"按 TASK_SPEC.md 完成「{args.title}」并将产物落盘到暂存区。"
    task_spec_md = build_task_spec_md(
        task_id=task_id,
        title=args.title,
        mode=args.mode,
        goal=goal_text,
        stage_dir=stage_dir,
        project_root=project_root,
        inputs=resolved_inputs,
        outputs=manifest_outputs,
        extra_instructions=extra_instructions,
    )
    spec_path = stage_dir / "TASK_SPEC.md"
    spec_path.write_text(task_spec_md, encoding="utf-8")

    # ASCII-only validate.cmd (safe under Windows cmd.exe regardless of system codepage)
    validate_pack_py = (tools_dir / "validate_pack.py").resolve()
    validate_cmd_content = (
        "@echo off\r\n"
        "setlocal\r\n"
        f"python \"{validate_pack_py}\" --stage-dir \"%~dp0.\"\r\n"
        "exit /b %errorlevel%\r\n"
    )
    validate_cmd_path = stage_dir / "validate.cmd"
    validate_cmd_path.write_text(validate_cmd_content, encoding="ascii")

    mode_info = MODE_DEFAULTS[args.mode]
    start_prompt = (
        f"请阅读并严格执行任务单 `{spec_path.as_posix()}`。"
        f"所有产物只写入 `{(stage_dir / 'outputs').as_posix()}`，禁止修改正式目录文件。"
        f"完成后请执行 `{validate_cmd_path.as_posix()}` 自检；若 FAIL 请直接按报错修正并复跑直至 PACK_STATUS: PASS，"
        "最后用 5 行以内中文汇报完成摘要。"
    )
    start_prompt_path = stage_dir / "START_PROMPT.txt"
    start_prompt_path.write_text(start_prompt + "\n", encoding="utf-8")

    review_prompt = (
        f"请以只读审查者身份核对任务单 `{spec_path.as_posix()}` 与暂存产物目录 `{(stage_dir / 'outputs').as_posix()}`"
        "（不修改任何文件）。重点检查：文风/术语一致性、数值逻辑合理性、潜在边界漏洞。"
        "仅输出简明结论（PASS 或 FAIL）及最多 5 条具体问题清单。"
    )
    review_prompt_path = stage_dir / "REVIEW_PROMPT.txt"
    review_prompt_path.write_text(review_prompt + "\n", encoding="utf-8")

    manifest = {
        "task_id": task_id,
        "title": args.title,
        "mode": args.mode,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "recommended_model": mode_info["recommended_model"],
        "review_model": mode_info["review_model"],
        "project_root": str(project_root),
        "stage_dir": str(stage_dir),
        "inputs": [str(p) for p in resolved_inputs],
        "outputs": manifest_outputs,
        "custom_validators": [],
    }
    manifest_path = stage_dir / "handoff_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    copied = copy_to_windows_clipboard(start_prompt) if args.copy_clipboard else False

    print(f"HANDOFF_READY: {task_id}")
    print(f"STAGE_DIR: {stage_dir.as_posix()}")
    print(f"RECOMMENDED_MODEL: {mode_info['recommended_model']}")
    print(f"TASK_SPEC: {spec_path.as_posix()}")
    print(f"VALIDATE_CMD: {validate_cmd_path.as_posix()}")
    print(f"CLIPBOARD_COPIED: {copied}")
    print("START_PROMPT:")
    print(start_prompt)
    return 0


if __name__ == "__main__":
    sys.exit(main())
