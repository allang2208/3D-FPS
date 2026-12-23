"""Register /Game/Weapons/FrontierBow_Apex_20261222/SK_FrontierBow_Apex_Manny in modular_outfits.json
(both base Jason profiles and body_variants such as Kaitlin) reusing the approved M4 Manny
profile (SK_M4_BareArmsV7, SK_M4_FittedSleevesV1, SK_M4_FittedFieldGlovesV1, KaitlinView_M4)
with hide_source_materials=[0, 1, 2] (exact 3 bare-arm slots of SK_FrontierBow_Apex_Manny).
Leaves legacy SK_Bow_BareArmsV7 100% untouched."""
import copy, json
from pathlib import Path

JSON_PATH = Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData\modular_outfits.json")
BACKUP = Path(r"D:\FPS3D\FPSGAME\Work\FrontierBow_Apex_Game_20261222\modular_outfits.before_frontier_bow.json")
M4_KEY = "/Game/Characters/ModularOutfit20260924/BarePalmV7/M4/SK_M4_BareArmsV7.SK_M4_BareArmsV7"
NEW_KEY = "/Game/Weapons/FrontierBow_Apex_20261222/SK_FrontierBow_Apex_Manny.SK_FrontierBow_Apex_Manny"

raw = JSON_PATH.read_bytes()
if not BACKUP.exists():
    BACKUP.parent.mkdir(parents=True, exist_ok=True)
    BACKUP.write_bytes(raw)

data = json.loads(raw.decode("utf-8-sig"))
assert M4_KEY in data["profiles"], f"Missing {M4_KEY} in base profiles"
p = copy.deepcopy(data["profiles"][M4_KEY])
p["hide_source_materials"] = [0, 1, 2]
data["profiles"][NEW_KEY] = p
print(f"REGISTERED base[{NEW_KEY}]: rig={p['rig_profile']} hide={p['hide_source_materials']}")

for vk, vd in data.get("body_variants", {}).items():
    vp = vd.get("profiles", {})
    if M4_KEY in vp:
        p2 = copy.deepcopy(vp[M4_KEY])
        p2["hide_source_materials"] = [0, 1, 2]
        vp[NEW_KEY] = p2
        print(f"REGISTERED body_variant[{vk}][{NEW_KEY}]: rig={p2['rig_profile']} hide={p2['hide_source_materials']}")

JSON_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
chk = json.loads(JSON_PATH.read_text(encoding="utf-8"))
assert NEW_KEY in chk["profiles"] and NEW_KEY in chk["body_variants"]["kaitlin"]["profiles"]
print("MODULAR_OUTFITS_UPDATED_OK")
