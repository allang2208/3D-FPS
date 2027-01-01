"""Read a ShotgunAttachmentAudit gun_matrix report without starting Unreal."""
from pathlib import Path
import argparse
import json
from itertools import product

ROOT = Path(__file__).resolve().parents[3]
BODIES = ("jason", "kaitlin")
POSES = ("HipIdle", "ADSIdle", "CrouchIdle", "LookDown30", "LookUp30", "Sprint")
ACTIONS = ("reload", "empty", "bash")


def read(path):
    raw = path.read_bytes()
    return json.loads(raw.decode("utf-16" if raw.startswith(b"\xff\xfe") else "utf-8-sig"))


def peak(rows, keys):
    values = [x[k] for x in rows for k in keys if k in x]
    return f"{max(values):.2f}" if values else "—"


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("report", type=Path)
    args = cli.parse_args()
    report = read(args.report)
    guns = read(ROOT / "Content/ColdSteelData/gunsmith.json")["weapons"]
    missing = []
    multi = any("cross_r_cm" in r for r in report["idle"])
    def overlap(items, legacy):
        return peak(items, ["cross_r_cm", "cross_l_cm"] if multi else legacy)
    rows = ["# 第三人称枪械逐枪记录", "",
            "Jason 和 Kaitlin 各测无甲与重甲。持枪含腰射、瞄准、蹲姿、俯仰各 30° 及冲刺。动作含战术换弹、空仓换弹及一次快速近战。仅列请求与装备一致的记录。", "",
            "深度单位为厘米，取两臂中的最大值。旧探针沿身体 Y 轴取最前和最后表面，接缝、层间空隙、衣物可能造成误报。动作按 60 Hz 推进，每段约采样 12 次蒙皮。数值表示需关注的姿势，不能直接当作可见穿模深度。", "",
            "| 枪械 | 持枪 | 动作 | 持枪峰值 | 战术换弹 | 空仓换弹 | 快速近战 | 出光 | 最大偏轴角 | 工作台残留 |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    if multi:
        rows[4] = "下表为双臂顶点在 X、Y、Z 三向均落入身体或背心包络时，三个方向中较小的重叠距离的峰值（厘米）。原始 JSON 还保留旧 Y 轴值。包络会包含衣层间空隙，无法据此确定可见穿模深度。动作按 60 Hz 推进，每段约采样 12 次蒙皮。"
        rows[2] += " AKM 另测魔晶护盾系统持枪和双槽，出光列含该枪身，持枪列按基础枪型统计。"
    for gun in guns:
        name = gun["id"]
        idle = [r for r in report["idle"] if r["weapon"] == name == r["equipped"]]
        action = [r for r in report["reload_match"] if r["weapon"] == name == r["equipped"]]
        counts = []
        for collection, col, labels in [(idle, "stance", POSES), (action, "case", ACTIONS)]:
            actual = {(r["body"].lower(), r["armored"], r[col]) for r in collection}
            expected = set(product(BODIES, (True, False), labels))
            for item in sorted(expected - actual):
                missing.append(f"{name} {item}")
            counts.append(f"{len(actual & expected)}/{len(expected)}")
        entries = [gun["name"], *counts, overlap(idle, ["clip_r_max_cm", "clip_l_max_cm"])]
        for label in ACTIONS:
            entries.append(overlap([r for r in action if r["case"] == label], ["reload_clip_r_cm", "reload_clip_l_cm"]))
        lit = [r for r in idle if r.get("emitted")]
        stow = [r for r in lit if "residual" in r]
        entries.extend([f"{len(lit)}/{len(idle)}", peak(lit, ["barrel_deg"]),
                        f"{sum(r['residual'] or r['stale_sample'] for r in stow)}/{len(stow)}"])
        rows.append("| " + " | ".join(entries) + " |")
    rows += ["", "偏轴角以第三人称手中标定瞄线为参照，单位为度。红色与赐福镭射分别随无甲与重甲采样。工作台列的分母仅含切换前有光的冲刺样本。未覆盖真实多人连接、骑乘交接的画面、全部配件组合和逐帧人工审片。"]
    if any("ride_off" in x for x in report["idle"]):
        rows += ["", "## 镭射与骑乘", "",
                 "骑乘列在同一隔离角色上依次写入上马、在鞍、下马三个阶段，分别统计两槽均熄灭、回到步行后恢复。副槽只在允许双挂的枪型上配置。M24 出光检查使用先进枪机系统。AKM 原厂为单槽，安装魔晶护盾系统后开放双槽。725 在开合及近战时还逐帧比较实际枪管轴。", "",
                 "| 枪械 | 副槽出光 | 发光口最大偏差 mm | 挂件轴最大偏差 ° | 骑乘熄灭 | 离开骑乘恢复 |",
                 "|---|---:|---:|---:|---:|---:|"]
        for gun in guns:
            group = [x for x in report["idle"] if x["weapon"] == gun["id"]]
            second = [r for r in group if "secondary" in r]
            equipped = f"{sum(x['secondary'] for x in second)}/{len(second)}" if second else "—"
            mounted = [x for x in group if "ride_off" in x]
            gates = [f"{sum(x[k] for x in mounted)}/{3*len(mounted)}" for k in ("ride_off","ride_restore")]
            origin = [x["origin_cm"] * 10 for x in group if "origin_cm" in x]
            axis = [x["guide_deg"] for x in group if "guide_deg" in x]
            rows.append("| " + " | ".join([gun["name"], equipped,
                f"{max(origin):.4f}" if origin else "—", f"{max(axis):.5f}" if axis else "—", *gates]) + " |")
    rows += ["", "## 实际选片及动作交接", "",
             "首列后的三项为本次隔离角色取到的片段名。快近取一次非命中动作。末列为三项中收势后 12 帧内左手相邻帧最大位移，单位为厘米。", "",
             "| 枪械 | 换弹 | 空仓 | 快近 | 左手收势最大位移 |",
             "|---|---|---|---|---:|"]
    for gun in guns:
        group = [x for x in report["reload_match"] if x["weapon"] == gun["id"]]
        names = [", ".join(sorted({x["clip"] for x in group if x["case"] == label})) or "—" for label in ACTIONS]
        rows.append("| " + " | ".join([gun["name"], *names, peak(group, ["exit_max_hl_cm"])]) + " |")
    if missing:
        rows.extend(["", "## 缺项", "", *("- " + m for m in missing)])
    output = args.report.with_name("PerGun.md")
    output.write_text("\n".join(rows) + "\n", encoding="utf-8")
    print(output, "missing", len(missing))


if __name__ == "__main__":
    main()
