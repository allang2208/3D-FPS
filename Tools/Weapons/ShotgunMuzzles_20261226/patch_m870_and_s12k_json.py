import copy, json
from pathlib import Path

gs_p = Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData\gunsmith.json")
gs = json.loads(gs_p.read_text(encoding="utf-8"))

targets = ("shotgun_choke", "shotgun_birdcage_flash_hider", "shotgun_suppressor", "shotgun_duckbill")
s90_muzzles = {}
for w in gs["weapons"]:
    if w.get("id") == "ue_super90":
        for m in w["options"]["muzzle"]:
            if m.get("id") in targets:
                s90_muzzles[m["id"]] = copy.deepcopy(m)
assert len(s90_muzzles) == 4, f"Missing super90 shotgun muzzles: {list(s90_muzzles)}"

m870_added = 0
s12k_removed = 0
for w in gs["weapons"]:
    if w.get("id") == "ue_m870":
        existing = {m.get("id") for m in w["options"]["muzzle"]}
        for tid in targets:
            if tid not in existing:
                w["options"]["muzzle"].append(copy.deepcopy(s90_muzzles[tid]))
                m870_added += 1
    elif w.get("id") == "ue_saiga12k":
        before = len(w["options"]["muzzle"])
        w["options"]["muzzle"] = [m for m in w["options"]["muzzle"] if m.get("id") != "vex_30m_heavy"]
        s12k_removed = before - len(w["options"]["muzzle"])

assert m870_added == 4, f"Expected 4 muzzles added to ue_m870, got {m870_added}"
assert s12k_removed == 1, f"Expected 1 vex_30m_heavy removed from ue_saiga12k, got {s12k_removed}"
gs_p.write_text(json.dumps(gs, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

it_p = Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData\items.json")
items = json.loads(it_p.read_text(encoding="utf-8"))
vex_plan = items["mod_plan_shared_muzzle_vex_30m_heavy"]
assert "ue_saiga12k" in vex_plan["mod_weapons"], "ue_saiga12k already absent from vex_30m_heavy plan"
vex_plan["mod_weapons"] = [x for x in vex_plan["mod_weapons"] if x != "ue_saiga12k"]
it_p.write_text(json.dumps(items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

cnt_w = len(vex_plan["mod_weapons"])
print(f"JSON_UPDATE_OK m870_added={m870_added} s12k_vex_removed={s12k_removed} vex_plan_weapons={cnt_w}")
