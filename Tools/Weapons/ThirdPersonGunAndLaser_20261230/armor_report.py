"""Summarize the paired heavy-armor probe. Keep independent cases visible."""
from pathlib import Path
from collections import Counter
from itertools import product
import argparse
import json
import csv
import statistics

ROOT = Path(__file__).resolve().parents[3]
POSES = ("HipIdle", "ADSIdle", "CrouchIdle", "LookDown30", "LookUp30", "Sprint")
ACTIONS = ("reload", "empty", "bash")
LABELS = dict(zip(POSES + ACTIONS, ("腰射", "瞄准", "蹲姿", "俯视", "仰视", "冲刺", "战术换弹", "空仓换弹", "快速近战")))
CHECKS = ("identity", "armor", "authority", "schema", "codec", "expiry", "old")


def collect(folder):
    raw = json.loads((folder/"audit_report.json").read_bytes())
    cases = raw["idle"] + raw["reload_match"]
    def key(x):
        return (x["weapon"], x.get("receiver",""), x["body"], x["armored"], x.get("case",x.get("stance")))
    rows = {key(c): c for c in cases}
    if len(rows) != len(cases):
        raise ValueError("Ambiguous duplicate case")
    return rows


def peak(x, prefix=""):
    return max(x[prefix+"cross_r_cm"],x[prefix+"cross_l_cm"])


def failed(x):
    flags = [k for k in CHECKS if not x["net_"+k]]
    if x["net_matched"] != x["net_frames"] or x["net_frames"] != x.get("frames",0):
        flags.append("frame")
    if not x["net_probes"]:
        flags.append("probe")
    if x["weapon"] != x["equipped"]:
        flags.append("equip")
    return flags


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder",type=Path)
    parser.add_argument("--baseline",type=Path)
    args = parser.parse_args()
    ref = collect(args.baseline or (args.folder.parent/"Matrix6"))
    live = collect(args.folder)
    guns = json.loads((ROOT/"Content/ColdSteelData/gunsmith.json").read_bytes())["weapons"]
    names = {x["id"]:x["name"] for x in guns}
    expected = set(product(names,[""],["jason","kaitlin"],[True,False],POSES+ACTIONS))
    expected.update(product(["ue_akm"],["black_falcon_chassis"],["jason","kaitlin"],[True,False],POSES))
    notes = []
    for k in sorted(expected ^ live.keys()):
        notes.append(f"覆盖差异 {k}")
    for k,x in live.items():
        flags=failed(x)
        if flags:
            notes.append(f"{k} / {', '.join(flags)}")
    rows=["# 重甲枪械逐枪复查","",
        "每种姿势均测 Jason 和 Kaitlin。主表显示装备重型战术背心时两种体型、左右臂的最大三向包络重叠量，单位为厘米。每格按 R7 本机 → 本次本机 / 本次远端的顺序排列。动作以 60 Hz 推进，蒙皮深度取约 12 个阶段样本的峰值。该值包含衣层间空隙，只用于定位风险。","",
        "| 枪械 | 冲刺 | 战术换弹 | 空仓换弹 | 快近 | 远端记录正常 / 总计 |",
        "|---|---|---|---|---|---:|"]
    for gun,title in names.items():
        samples = [k for k in live if k[0]==gun]
        row=[title]
        for action in ("Sprint",*ACTIONS):
            sel=[k for k in samples if k[-2] and k[-1]==action and not k[1] and k in ref]
            row.append("—" if not sel else "%.2f → %.2f / %.2f"%(max(peak(ref[k]) for k in sel),max(peak(live[k]) for k in sel),max(peak(live[k],"net_") for k in sel)))
        row.append(f"{sum(not failed(live[k]) for k in samples)}/{len(samples)}")
        rows.append("| "+" | ".join(row)+" |")
    rows+=["","AKM 魔晶护盾系统另测 24 组持枪姿势，列入远端记录和明细表。明细包含所有历史及本轮数值。","",
           "## 联机路径","",
           "同一无界面 UE 世界内创建独立远端控制器、服务端影子档案和身体组件。动作接触使用项目 NetSerialize 编解码，随后交给服务端接收函数。按 25 Hz 取样、60 Hz 解算，跳过部分周期样本，插入旧序号、错武器实例和超时。检查了装备、体型、护甲、控制方向、动作、配件布局及手腕归属。未测真实 UDP 连接、登录、地图切换和 GPU 绘制。",""]
    for f,caption in zip(("sent","skipped","frames","matched","probes"), ("送达动作样本","主动跳过的周期样本","本机动作帧","远端动作类型、手腕及双手标志一致的帧","远端蒙皮采样")):
        rows.append(f"- {caption} {sum(x['net_'+f] for x in live.values()):,}")
    rows+=["", f"覆盖及远端检查异常记录数为 {len(notes)}。", *("- "+txt for txt in notes)]
    rows+=["", "## 四项重点与其余持枪姿势", "",
           "| 枪械和姿势 | R7 本机 | 本次本机 | 本次远端 |", "|---|---:|---:|---:|"]
    for gun, action in [("ue_pkm_lowpoly","Sprint"), ("ue_qbz191","reload"), ("ue_g18","empty"), ("ue_m4a1","bash")]+[(None,p) for p in POSES]:
        sel=[k for k in live if (not gun or k[0]==gun) and k[3] and k[4]==action and k in ref]
        if not sel:
            continue
        label=(names[gun] if gun else "全部枪械")+" "+LABELS[action]
        rows.append("| "+label+" | %.2f | %.2f | %.2f |" % (max(peak(ref[k]) for k in sel),max(peak(live[k]) for k in sel),max(peak(live[k],"net_") for k in sel)))
    rows+=["", "## 无甲对照", "", "各列为所有武器与体型的最大重叠量，单位为厘米。", "",
           "| 姿势 | R7 本机 | 本次本机 | 本次远端 |", "|---|---:|---:|---:|"]
    for action in (*POSES,*ACTIONS):
        sel=[k for k in live if k[4]==action and not k[3] and k in ref]
        if sel:
            rows.append("| "+LABELS[action]+" | %.2f | %.2f | %.2f |" % (max(peak(ref[k]) for k in sel),max(peak(live[k]) for k in sel),max(peak(live[k],"net_") for k in sel)))
    rows+=["", "## 本机和远端需关注的重甲样本", ""]
    keys=sorted([k for k in live if k[-2]],key=lambda k:-max(peak(live[k]),peak(live[k],"net_")))
    for k in keys[:12]:
        x=live[k]
        rows.append(f"- {names.get(k[0],k[0])} {k[2].title()} {LABELS[k[-1]]}，本机 {peak(x):.2f} cm，远端 {peak(x,'net_'):.2f} cm")
    (args.folder/"Armor.md").write_text("\n".join(rows)+"\n",encoding="utf-8")
    with (args.folder/"Armor.csv").open("w",encoding="utf-8-sig",newline="") as f:
        cols=['cross_r_cm','cross_l_cm','net_cross_r_cm','net_cross_l_cm','net_frames','net_matched','net_probes','net_sent','net_skipped']
        w=csv.writer(f)
        w.writerow(["武器","枪身","体型","重甲","姿势","R7 右臂","R7 左臂",*cols,"异常"])
        for k,x in sorted(live.items()):
            w.writerow([names.get(k[0],k[0]),k[1],k[2],int(k[3]),LABELS[k[4]],ref.get(k,{}).get("cross_r_cm"),ref.get(k,{}).get("cross_l_cm"),*(x[c] for c in cols),",".join(failed(x))])
    print("rows",len(live),"coverage/peer issues",len(notes),Counter(k for x in live.values() for k in failed(x)))
    for label in ("Sprint",*ACTIONS):
        keys=[k for k in live if k[3] and k[4]==label and k in ref]
        print(label,[(round(statistics.mean(s),2),round(max(s),2)) for s in [[peak(rr[k],name) for k in keys] for rr,name in ((ref,""),(live,""),(live,"net_"))]])

if __name__=="__main__":
    main()
