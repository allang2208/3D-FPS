#!/usr/bin/env python3
"""Zero-LLM L0 validator for FPSGAME Gunsmith Rebalance Round 2 (17 numeric JSON catalogs).

Checks:
  1. All 17 target JSON catalogs exist in <stage_dir>/outputs/ and parse as clean UTF-8.
  2. Strict structural & asset lock against Content/ColdSteelData/ baselines (only stats,
     effects, description, special_effects, bow traits, and ue_super90 base.fire_interval may change).
  3. Zero UNPARSED_STAT_KEY & zero COPY_STAT_MISMATCH via C++-faithful extract_gunsmith_stat_facts.py.
  4. V2 UI copy budgets (pill length, description length, no forbidden terms, special_effects guards,
     hidden stat sync for swift_grip & mountain_rune, cross-weapon consistency in gunsmith.json).
  5. Hard anti-trap locks (m249 side-mag reload untouched, ue_super90 fire_interval=0.24,
     ji_lei_seat<=1.15, no_lanyard/thermal_scope non-empty, saiga12k_drum20/lmg_stability_foregrip/
     frontier_aurora inversions fixed, open_quick_rest & shade_compact fixed).
  6. Ecosystem stacking envelopes & dual-playstyle bow separation & +10/S60 DPS anti-kite bounds.

Exit code: 0 = PASS, 1 = FAIL, 2 = config error.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

TOOLS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS_DIR))
import extract_gunsmith_stat_facts as extractor  # noqa: E402

TARGET_FILES = [
    "gunsmith.json",
    "bow-gunsmith.json",
    "melee-gunsmith.json",
    "warhammer-gunsmith.json",
    "runebound-warhammer-gunsmith.json",
    "thunder-god-hammer-gunsmith.json",
    "common-hammer-heads.json",
    "common-hammer-seats.json",
    "common-hammer-grips.json",
    "common-hammer-pommels.json",
    "kukri-gunsmith.json",
    "tactical-hatchet-gunsmith.json",
    "shared-knife-blade-options.json",
    "shared-knife-component-options.json",
    "shared-axe-blade-options.json",
    "staff-gunsmith.json",
    "tool-gunsmith.json",
]

FORBIDDEN_TERMS = [
    "瞄准耗时", "ADS瞄准", "开镜时间", "正常换弹", "后坐力控制",
    "后坐力减少", "枪械稳定性增加", "改造暴击率", "暴击率加成",
    "暴击伤害加成", "百分点", "百分之", "TODO", "TBD", "FIXME",
]

SEMANTIC_GUARDS = [
    ("不重置", ["不重置", "冷却不重", "不刷新冷却"]),
    ("不叠加", ["不叠加", "不可叠加"]),
    ("不触发", ["不触发", "无法触发"]),
    ("挥空", ["挥空"]),
    ("破韧", ["破韧"]),
    ("双持", ["双持"]),
    ("目标死亡", ["目标死亡"]),
    ("不消耗", ["不消耗", "不额外耗", "不耗", "免耗"]),
    ("不返还", ["不返还", "不退还", "直接丢弃"]),
]

GUNSMITH_CROSS_EXCEPTIONS = {
    ("magazine", "ext_mag"),
    ("reload_device", "false"),
    ("reload_device", "super90_tube_loader"),
    ("stock", "sniper_skeleton_stock"),
}

REQUIRED_DAMAGE_MUZZLES = {
    "brake", "titanium_brake", "true", "tactical_suppressor",
    "multi_caliber_suppressor", "ash12_tactical_brake", "ash12_tactical_suppressor",
    "dw715_compact_compensator", "dw715_muzzle_brake", "dw715_target_muzzle_weight",
    "pit_viper_si_compensator", "rsh12_large_caliber_brake", "rsh12_heavy_suppressor",
    "m24_factory_suppressor", "sniper_heavy_suppressor", "sniper_zhiming",
    "shotgun_choke", "shotgun_duckbill", "shotgun_suppressor",
}


def strip_editable(obj: Any, fname: str, path: str = "$") -> Any:
    if isinstance(obj, list):
        return [strip_editable(x, fname, f"{path}[{i}]") for i, x in enumerate(obj)]
    if isinstance(obj, dict):
        out: dict[str, Any] = {}
        is_opt = (
            "id" in obj
            and not isinstance(obj.get("allowed"), list)
            and any(k in obj for k in ("stats", "effects", "description", "special_effects"))
        )
        is_super90 = fname == "gunsmith.json" and obj.get("id") == "ue_super90" and isinstance(obj.get("base"), dict)
        for k, v in obj.items():
            if is_opt and k in ("stats", "effects", "description", "special_effects"):
                out[k] = f"__EDIT_{k}__"
            elif fname == "bow-gunsmith.json" and k == "traits" and isinstance(v, list):
                out[k] = "__EDIT_traits__"
            elif is_super90 and k == "base" and isinstance(v, dict):
                bcopy = dict(v)
                if "fire_interval" in bcopy:
                    bcopy["fire_interval"] = "__EDIT_super90_fi__"
                out[k] = strip_editable(bcopy, fname, f"{path}.{k}")
            else:
                out[k] = strip_editable(v, fname, f"{path}.{k}")
        return out
    return obj


def first_diff(a: Any, b: Any, path: str = "$") -> str | None:
    if type(a) is not type(b):
        return f"{path}: type {type(a).__name__} != {type(b).__name__}"
    if isinstance(a, dict):
        ak, bk = set(a.keys()), set(b.keys())
        if ak != bk:
            return f"{path}: keys differ (missing={sorted(ak-bk)[:4]}, added={sorted(bk-ak)[:4]})"
        for k in sorted(a):
            d = first_diff(a[k], b[k], f"{path}.{k}")
            if d:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}: list len {len(a)} != {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            d = first_diff(x, y, f"{path}[{i}]")
            if d:
                return d
        return None
    if a != b:
        return f"{path}: {a!r} != {b!r}"
    return None


def collect_options(base_obj: Any, new_obj: Any, path: str = "") -> list[tuple[str, dict[str, Any], dict[str, Any]]]:
    out = []
    if isinstance(base_obj, dict) and isinstance(new_obj, dict):
        is_opt = (
            "id" in base_obj
            and not isinstance(base_obj.get("allowed"), list)
            and any(k in base_obj for k in ("stats", "effects", "description", "special_effects"))
        )
        if is_opt:
            out.append((f"{path}/{base_obj['id']}", base_obj, new_obj))
        for k in base_obj:
            if k in new_obj and isinstance(base_obj[k], (dict, list)):
                if is_opt and k in ("stats", "effects", "special_effects"):
                    continue
                out.extend(collect_options(base_obj[k], new_obj[k], f"{path}.{k}" if path else k))
    elif isinstance(base_obj, list) and isinstance(new_obj, list):
        for i, (b, n) in enumerate(zip(base_obj, new_obj)):
            if isinstance(b, (dict, list)):
                out.extend(collect_options(b, n, f"{path}[{i}]"))
    return out


def check_v2_copy(fname: str, base_data: Any, new_data: Any, errors: list[str]) -> None:
    for where, bopt, nopt in collect_options(base_data, new_data):
        oid = str(bopt.get("id", ""))
        desc = nopt.get("description")
        if isinstance(desc, str):
            for term in FORBIDDEN_TERMS:
                if term in desc:
                    errors.append(f"{fname}:{where}.description: 含禁用词 {term!r}")
            if "\n" in desc or "\r" in desc:
                errors.append(f"{fname}:{where}.description: 不可换行")
            if len(desc) > 36 and desc != bopt.get("description"):
                errors.append(f"{fname}:{where}.description: 长度 {len(desc)} > 36")

        effs = nopt.get("effects")
        if isinstance(effs, list):
            for idx, e in enumerate(effs):
                if not isinstance(e, dict) or "text" not in e or "benefit" not in e:
                    errors.append(f"{fname}:{where}.effects[{idx}]: 结构非法")
                    continue
                txt = str(e["text"]).strip()
                ben = e["benefit"]
                if ben not in (-1, 0, 1):
                    errors.append(f"{fname}:{where}.effects[{idx}]: benefit={ben} 非 -1/0/1")
                if len(txt) == 0 or len(txt) > 18:
                    errors.append(f"{fname}:{where}.effects[{idx}]: '{txt}' 长度 {len(txt)} 超出 1..18")
                for term in FORBIDDEN_TERMS:
                    if term in txt:
                        errors.append(f"{fname}:{where}.effects[{idx}]: '{txt}' 含禁用词 {term!r}")

        bse = bopt.get("special_effects")
        nse = nopt.get("special_effects")
        if isinstance(bse, list) and isinstance(nse, list):
            if bse and not nse:
                errors.append(f"{fname}:{where}.special_effects: 不可清空基线特技")
            bjoined = "\n".join(str(x) for x in bse)
            njoined = "\n".join(str(x) for x in nse)
            for idx, item in enumerate(nse):
                s = str(item).strip()
                if "｜" not in s and len(s) > 16:
                    errors.append(f"{fname}:{where}.special_effects[{idx}]: 缺少 '短标题｜正文' 分隔符")
                if len(s) > 76 and s not in bse:
                    errors.append(f"{fname}:{where}.special_effects[{idx}]: 长度 {len(s)} > 76")
                for term in FORBIDDEN_TERMS:
                    if term in s:
                        errors.append(f"{fname}:{where}.special_effects[{idx}]: 含禁用词 {term!r}")
            for kw, aliases in SEMANTIC_GUARDS:
                if kw in bjoined and not any(a in njoined for a in aliases):
                    errors.append(f"{fname}:{where}.special_effects: 丢失语义护栏 '{kw}'")

        # Specific hidden-stat copy sync requirements from Round 1 audit
        if fname == "melee-gunsmith.json" and oid == "swift_grip" and isinstance(effs, list):
            joined = " ".join(str(e.get("text", "")) for e in effs)
            st = nopt.get("stats", {})
            if st.get("combo_second_damage_mult", 1.0) != 1.0 and ("二段" not in joined and "连段" not in joined):
                errors.append(f"{fname}:swift_grip: effects[] 缺少二段连段增伤说明")
            if st.get("combo_third_damage_mult", 1.0) != 1.0 and ("三段" not in joined and "连段" not in joined):
                errors.append(f"{fname}:swift_grip: effects[] 缺少三段连段增伤说明")
        if fname == "melee-gunsmith.json" and oid == "mountain_rune" and isinstance(effs, list):
            joined = " ".join(str(e.get("text", "")) for e in effs)
            st = nopt.get("stats", {})
            if st.get("toughness_damage_mult", 1.0) != 1.0 and "削韧" not in joined:
                errors.append(f"{fname}:mountain_rune: effects[] 缺少削韧倍率说明")


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate FPSGAME Gunsmith Rebalance R2 outputs")
    parser.add_argument("--stage-dir", required=True)
    parser.add_argument("--project-root", default=r"D:\FPS3D\FPSGAME")
    parser.add_argument("--max-errors", type=int, default=40)
    args = parser.parse_args()

    stage_dir = Path(args.stage_dir).resolve()
    outputs_dir = stage_dir / "outputs"
    project_root = Path(args.project_root).resolve()
    data_dir = project_root / "Content" / "ColdSteelData"

    errors: list[str] = []

    # 1. File existence + UTF-8 JSON + structural lock + V2 copy checks
    staged_data: dict[str, Any] = {}
    for fname in TARGET_FILES:
        out_p = outputs_dir / fname
        base_p = data_dir / fname
        if not out_p.exists():
            errors.append(f"MISSING_FILE: outputs/{fname}")
            continue
        raw = out_p.read_bytes()
        if raw.startswith(b"\xef\xbb\xbf"):
            errors.append(f"BOM_FORBIDDEN: outputs/{fname} must be UTF-8 without BOM")
        try:
            ndata = json.loads(raw.decode("utf-8"))
        except Exception as exc:
            errors.append(f"JSON_PARSE_ERROR: outputs/{fname}: {exc}")
            continue
        bdata = json.loads(base_p.read_text(encoding="utf-8-sig"))
        staged_data[fname] = ndata

        diff = first_diff(strip_editable(bdata, fname), strip_editable(ndata, fname))
        if diff:
            errors.append(f"STRUCTURAL_LOCK:{fname}: {diff}")
        check_v2_copy(fname, bdata, ndata, errors)

    if len(staged_data) < len(TARGET_FILES):
        print(f"R2_VALIDATOR: FAIL (missing/unparseable files, errors={len(errors)})")
        for e in errors[: args.max_errors]:
            print(f"  - {e}")
        return 1

    # 2. Cross-weapon consistency inside gunsmith.json + Super90 fire_interval + required damage muzzles
    gs = staged_data["gunsmith.json"]
    gs_cross: dict[tuple[str, str], tuple[str, Any, Any]] = {}
    muzzle_stats_seen: dict[str, dict[str, Any]] = {}
    found_super90 = False
    for w in gs.get("weapons", []):
        wid = w["id"]
        if wid == "ue_super90":
            found_super90 = True
            fi = float(w.get("base", {}).get("fire_interval", 0.0))
            if not (0.22 <= fi <= 0.26):
                errors.append(f"TRAP_SUPER90: ue_super90 base.fire_interval={fi} must be in [0.22, 0.26] (target 0.24)")
        for slot, opts in w.get("options", {}).items():
            for o in opts:
                oid = o["id"]
                if oid == "false":
                    continue
                st = o.get("stats", {})
                ef = o.get("effects", [])
                if slot == "muzzle":
                    muzzle_stats_seen[oid] = st
                key = (slot, oid)
                if key not in GUNSMITH_CROSS_EXCEPTIONS:
                    if key in gs_cross:
                        w0, st0, ef0 = gs_cross[key]
                        if st != st0:
                            errors.append(f"CROSS_INCONSISTENT:{slot}/{oid}: {wid} stats {st} != {w0} stats {st0}")
                        elif ef != ef0:
                            errors.append(f"CROSS_INCONSISTENT:{slot}/{oid}: {wid} effects != {w0} effects")
                    else:
                        gs_cross[key] = (wid, st, ef)
                # Specific anti-trap checks
                if oid == "m249_side_mag_30":
                    rm = float(st.get("reload_mult", 0))
                    erm = float(st.get("empty_reload_mult", 0))
                    if abs(rm - 0.43181818181818177) > 0.005 or abs(erm - 0.5208333333333334) > 0.005:
                        errors.append(f"TRAP_M249_SIDE_MAG_30: must preserve animation-synced reload_mult~0.4318 / empty~0.5208 (got {rm}/{erm})")
                if oid == "m249_side_mag_45":
                    rm = float(st.get("reload_mult", 0))
                    erm = float(st.get("empty_reload_mult", 0))
                    if abs(rm - 0.4886363636363636) > 0.005 or abs(erm - 0.5729166666666667) > 0.005:
                        errors.append(f"TRAP_M249_SIDE_MAG_45: must preserve animation-synced reload_mult~0.4886 / empty~0.5729 (got {rm}/{erm})")
                if oid == "saiga12k_drum20":
                    rm = float(st.get("reload_mult", 9.9))
                    if rm > 1.40:
                        errors.append(f"TRAP_SAIGA12K_DRUM20: Legendary reload_mult={rm} must be <= 1.40")
                if oid == "iron_sturgeon_red_ridge":
                    pdm = float(st.get("physical_damage_mult", 0))
                    cdb = float(st.get("crit_damage_bonus", 0))
                    fis = float(st.get("fire_interval_seconds", 0))
                    if abs(pdm - 3.5) > 0.01 or abs(cdb - 1.0) > 0.01 or abs(fis - 0.43) > 0.01:
                        errors.append(f"TRAP_RED_RIDGE: preserve iron_sturgeon_red_ridge untouched (physical_damage_mult=3.5, crit_damage_bonus=1.0, fire_interval_seconds=0.43; got {pdm}/{cdb}/{fis})")

    if not found_super90:
        errors.append("MISSING_WEAPON: ue_super90 not found in gunsmith.json")

    for mid in sorted(REQUIRED_DAMAGE_MUZZLES):
        if mid not in muzzle_stats_seen:
            errors.append(f"MISSING_MUZZLE: {mid}")
        else:
            pdm = float(muzzle_stats_seen[mid].get("physical_damage_mult", 1.0))
            if pdm < 1.04:
                errors.append(f"MUZZLE_DAMAGE_MISSING:{mid}: physical_damage_mult={pdm} must be >= 1.04 (User Tweak #2)")

    # Common & LMG option checks in gunsmith.json
    for opt in gs.get("common_options", {}).get("optic", []):
        if opt.get("id") == "thermal_scope":
            cdb = float(opt.get("stats", {}).get("crit_damage_bonus", 0.0))
            if cdb < 0.10:
                errors.append(f"TRAP_THERMAL_SCOPE: Legendary thermal_scope must grant crit_damage_bonus >= 0.10 (got {cdb})")
    for opt in gs.get("lmg_options", {}).get("underbarrel", []):
        if opt.get("id") == "lmg_stability_foregrip":
            pdm = float(opt.get("stats", {}).get("physical_damage_mult", 1.0))
            if pdm < 1.05:
                errors.append(f"TRAP_LMG_GRIP: Special lmg_stability_foregrip must grant physical_damage_mult >= 1.05 (got {pdm})")

    # Thunder god hammer ji_lei_seat check
    for col in staged_data["thunder-god-hammer-gunsmith.json"].get("columns", []):
        for o in col.get("options", []):
            if o.get("id") == "ji_lei_seat":
                spd = float(o.get("stats", {}).get("attack_speed_mult", 1.0))
                if spd > 1.15:
                    errors.append(f"TRAP_JI_LEI_SEAT: attack_speed_mult={spd} must be <= 1.15 (do not buff to 1.25)")

    # Kukri no_lanyard check
    for col in staged_data["kukri-gunsmith.json"].get("columns", []):
        for o in col.get("options", []):
            if o.get("id") == "no_lanyard":
                if not o.get("stats") or not o.get("effects"):
                    errors.append("TRAP_NO_LANYARD: no_lanyard must have non-empty lightweight trade-off stats & effects")

    # Bow dual-playstyle structural separation checks
    bg = staged_data["bow-gunsmith.json"]
    bow_opts: dict[str, dict[str, Any]] = {}
    for col in bg.get("columns", []):
        for o in col.get("options", []):
            bow_opts[o["id"]] = o.get("stats", {})
    for bid in ("heavy_limb", "highland_far_peak", "highland_cloudpiercer"):
        st = bow_opts.get(bid, {})
        if float(st.get("draw_speed_bonus", 0.0)) > -0.20:
            errors.append(f"BOW_SEPARATION:{bid}: sniper riser must have draw_speed_bonus <= -0.20")
        if float(st.get("spread_mult", 1.0)) < 1.15:
            errors.append(f"BOW_SEPARATION:{bid}: sniper riser must have spread_mult >= 1.15")
        if float(st.get("stamina_mult", 1.0)) < 1.30:
            errors.append(f"BOW_SEPARATION:{bid}: sniper riser must have stamina_mult >= 1.30")
    for bid in ("swift_limb", "steady_limb"):
        st = bow_opts.get(bid, {})
        if float(st.get("range_mult", 1.0)) > 0.80:
            errors.append(f"BOW_SEPARATION:{bid}: hipfire rapid riser must have range_mult <= 0.80")
        if float(st.get("crit_damage_bonus", 0.0)) > 0.0:
            errors.append(f"BOW_SEPARATION:{bid}: hipfire rapid riser must NOT carry sniper crit_damage_bonus")
    oqr = bow_opts.get("open_quick_rest", {})
    if not (0.55 <= float(oqr.get("nock_mult", 1.0)) <= 0.78):
        errors.append(f"BOW_TRAP:open_quick_rest nock_mult={oqr.get('nock_mult')} must be in [0.55, 0.78]")
    sc = bow_opts.get("shade_compact", {})
    if float(sc.get("spread_mult", 1.0)) > 0.90:
        errors.append(f"BOW_TRAP:shade_compact spread_mult={sc.get('spread_mult')} must be <= 0.90")
    fa = bow_opts.get("frontier_aurora", {})
    if float(fa.get("magic_damage_mult", 1.0)) < 1.18 or (float(fa.get("crit_damage_bonus", 0.0)) < 0.15 and float(fa.get("range_mult", 1.0)) < 1.10):
        errors.append(f"BOW_TRAP:frontier_aurora Legendary must have magic_damage_mult>=1.18 and crit>=0.15 or range>=1.10 (got {fa})")

    # 3. Run C++-faithful extractor on staged outputs!
    weapons, preflags = extractor.resolve_all_weapons(project_root, override_dir=outputs_dir)
    for pf in preflags:
        kind = pf["kind"]
        if kind == "UNPARSED_STAT_KEY":
            errors.append(f"UNPARSED_STAT_KEY: {pf['weapon_id']}/{pf['slot']}/{pf['option_id']}: {pf['detail']}")
        elif kind == "COPY_STAT_MISMATCH":
            # Known false positive from Round 1: highland_gale_wing has both sprint_stamina_mult & stamina_mult
            if pf["option_id"] == "highland_gale_wing" and "sprint" in pf["detail"].lower():
                continue
            if pf["option_id"] == "highland_gale_wing" and "奔跑" in pf["detail"]:
                continue
            errors.append(f"COPY_STAT_MISMATCH: {pf['weapon_id']}/{pf['slot']}/{pf['option_id']}: {pf['detail']}")

    # 4. Multi-slot stacking & dominance checks
    stacking_by_wid: dict[str, dict[str, Any]] = {}
    for w in weapons:
        wid = w["weapon_id"]
        cat = w["category"]
        st = extractor.compute_weapon_stacking(w)
        stacking_by_wid[wid] = st
        ex = st["extremes"]

        # Same-slot strict dominance (same or cheaper tier)
        for d in extractor.find_same_slot_dominance(w):
            if d["same_or_cheaper_tier"]:
                errors.append(
                    f"DOMINANCE:{wid}/{d['slot']}: {d['dominant_id']}({d['dominant_tier']}) dominates {d['dominated_id']}({d['dominated_tier']})"
                )

        if cat.startswith("firearm"):
            min_rec = float(ex.get("min_recoil_mult", 1.0))
            min_hip = float(ex.get("min_hip_spread_mult", 1.0))
            max_pdm = float(ex.get("max_physical_damage_mult", 1.0))
            max_crit = float(ex.get("max_crit_damage_bonus", 0.0))
            if min_rec < 0.48:
                errors.append(f"STACK_RECOIL:{wid}: min_recoil_mult={min_rec:.3f} < 0.48")
            if min_hip < 0.34:
                errors.append(f"STACK_HIP:{wid}: min_hip_spread_mult={min_hip:.3f} < 0.34")
            if cat == "firearm_ar":
                if wid == "ue_akm":
                    if not (3.60 <= max_pdm <= 4.65):
                        errors.append(f"STACK_DMG:{wid}: max_physical_damage_mult={max_pdm:.3f} outside [3.60, 4.65]")
                    if not (1.15 <= max_crit <= 1.65):
                        errors.append(f"STACK_CRIT:{wid}: max_crit_damage_bonus={max_crit:.3f} outside [1.15, 1.65]")
                else:
                    if not (1.14 <= max_pdm <= 1.32):
                        errors.append(f"STACK_DMG:{wid}: max_physical_damage_mult={max_pdm:.3f} outside [1.14, 1.32]")
                    if not (0.20 <= max_crit <= 0.55):
                        errors.append(f"STACK_CRIT:{wid}: max_crit_damage_bonus={max_crit:.3f} outside [0.20, 0.55]")
            elif cat == "firearm_lmg":
                if not (1.14 <= max_pdm <= 1.32):
                    errors.append(f"STACK_DMG:{wid}: max_physical_damage_mult={max_pdm:.3f} outside [1.14, 1.32]")
                if not (0.18 <= max_crit <= 0.50):
                    errors.append(f"STACK_CRIT:{wid}: max_crit_damage_bonus={max_crit:.3f} outside [0.18, 0.50]")
            elif cat == "firearm_sniper":
                if not (1.10 <= max_pdm <= 1.32):
                    errors.append(f"STACK_DMG:{wid}: max_physical_damage_mult={max_pdm:.3f} outside [1.10, 1.32]")
                if not (0.35 <= max_crit <= 0.70):
                    errors.append(f"STACK_CRIT:{wid}: max_crit_damage_bonus={max_crit:.3f} outside [0.35, 0.70]")
            elif cat == "firearm_shotgun":
                if not (1.04 <= max_pdm <= 1.22):
                    errors.append(f"STACK_DMG:{wid}: max_physical_damage_mult={max_pdm:.3f} outside [1.04, 1.22]")
            elif cat == "firearm_pistol":
                if not (1.08 <= max_pdm <= 1.28):
                    errors.append(f"STACK_DMG:{wid}: max_physical_damage_mult={max_pdm:.3f} outside [1.08, 1.28]")
                if wid in ("ue_dan_wesson715", "ue_rsh12") and max_crit < 0.25:
                    errors.append(f"STACK_CRIT:{wid}: revolver max_crit_damage_bonus={max_crit:.3f} < 0.25")

        elif cat == "melee_greatsword":
            max_spd = float(ex.get("max_attack_speed_mult", 1.0))
            min_stam = float(ex.get("min_stamina_mult", 1.0))
            max_tough = float(ex.get("max_toughness_mult", 1.0))
            max_dmg = float(ex.get("max_panel_damage_mult", 1.0))
            if max_spd > 1.45:
                errors.append(f"STACK_MELEE_SPD:{wid}: max_attack_speed_mult={max_spd:.3f} > 1.45")
            if min_stam < 0.64:
                errors.append(f"STACK_MELEE_STAM:{wid}: min_stamina_mult={min_stam:.3f} < 0.64")
            if max_tough > 1.65:
                errors.append(f"STACK_MELEE_TOUGH:{wid}: max_toughness_mult={max_tough:.3f} > 1.65")
            if max_dmg > 1.45:
                errors.append(f"STACK_MELEE_DMG:{wid}: max_panel_damage_mult={max_dmg:.3f} > 1.45")

        elif cat == "melee_warhammer":
            max_spd = float(ex.get("max_attack_speed_mult", 1.0))
            min_stam = float(ex.get("min_stamina_mult", 1.0))
            max_tough = float(ex.get("max_toughness_mult", 1.0))
            max_dmg = float(ex.get("max_panel_damage_mult", 1.0))
            if max_spd > 1.45:
                errors.append(f"STACK_MELEE_SPD:{wid}: max_attack_speed_mult={max_spd:.3f} > 1.45")
            if min_stam < 0.62:
                errors.append(f"STACK_MELEE_STAM:{wid}: min_stamina_mult={min_stam:.3f} < 0.62")
            if max_tough > 1.72:
                errors.append(f"STACK_MELEE_TOUGH:{wid}: max_toughness_mult={max_tough:.3f} > 1.72")
            if max_dmg > 1.48:
                errors.append(f"STACK_MELEE_DMG:{wid}: max_panel_damage_mult={max_dmg:.3f} > 1.48")

        elif cat == "melee_onehand":
            max_spd = float(ex.get("max_attack_speed_mult", 1.0))
            min_stam = float(ex.get("min_stamina_mult", 1.0))
            max_dmg = float(ex.get("max_panel_damage_mult", 1.0))
            if max_spd > 1.38:
                errors.append(f"STACK_MELEE_SPD:{wid}: max_attack_speed_mult={max_spd:.3f} > 1.38")
            if min_stam < 0.65:
                errors.append(f"STACK_MELEE_STAM:{wid}: min_stamina_mult={min_stam:.3f} < 0.65")
            if max_dmg > 1.40:
                errors.append(f"STACK_MELEE_DMG:{wid}: max_panel_damage_mult={max_dmg:.3f} > 1.40")

        elif cat == "bow":
            min_dt = float(ex.get("min_draw_time_mult", 1.0))
            min_stm = float(ex.get("min_stamina_mult", 1.0))
            max_dmg = float(ex.get("max_damage_mult", 1.0))
            max_crit = float(ex.get("max_crit_damage_bonus", 0.0))
            max_rng = float(ex.get("max_range_mult", 1.0))
            # Compute min_spread_mult & min_nock_mult directly across slots
            min_sp = 1.0
            min_nk = 1.0
            for sl, opts in w["options_by_slot"].items():
                best_sp = min((float(o["stats"].get("spread_mult", 1.0)) for o in opts), default=1.0)
                best_nk = min((float(o["stats"].get("nock_mult", 1.0)) for o in opts), default=1.0)
                min_sp *= best_sp
                min_nk *= best_nk
            ex["min_spread_mult"] = round(min_sp, 4)
            ex["min_nock_mult"] = round(min_nk, 4)
            if min_dt > 0.62:
                errors.append(f"BOW_RAPID:{wid}: min_draw_time_mult={min_dt:.3f} > 0.62")
            if min_sp > 0.50:
                errors.append(f"BOW_RAPID:{wid}: min_spread_mult={min_sp:.3f} > 0.50")
            if min_nk > 0.72:
                errors.append(f"BOW_RAPID:{wid}: min_nock_mult={min_nk:.3f} > 0.72")
            if min_stm > 0.72:
                errors.append(f"BOW_RAPID:{wid}: min_stamina_mult={min_stm:.3f} > 0.72")
            if max_dmg < 1.28:
                errors.append(f"BOW_SNIPER:{wid}: max_damage_mult={max_dmg:.3f} < 1.28")
            crit_min = 0.85 if wid == "bow_woodsteel" else 0.55
            if max_crit < crit_min:
                errors.append(f"BOW_SNIPER:{wid}: max_crit_damage_bonus={max_crit:.3f} < {crit_min}")
            rng_min = 1.60 if wid == "bow_woodsteel" else 1.42
            if max_rng < rng_min:
                errors.append(f"BOW_SNIPER:{wid}: max_range_mult={max_rng:.3f} < {rng_min}")

    # 5. Summary & exit
    summary_path = stage_dir / "outputs" / "r2_stacking_snapshot.json"
    summary_payload = {
        "weapon_count": len(weapons),
        "error_count": len(errors),
        "weapons": {wid: st["extremes"] for wid, st in sorted(stacking_by_wid.items())},
    }
    summary_path.write_text(json.dumps(summary_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if errors:
        print(f"R2_VALIDATOR: FAIL (files={len(TARGET_FILES)}, weapons={len(weapons)}, errors={len(errors)})")
        for e in errors[: args.max_errors]:
            print(f"  - {e}")
        if len(errors) > args.max_errors:
            print(f"  ... (+{len(errors) - args.max_errors} more errors)")
        return 1

    print(f"R2_VALIDATOR: PASS (files={len(TARGET_FILES)}, weapons={len(weapons)}, zero_unparsed=True, zero_copy_mismatch=True, zero_dominance=True)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
