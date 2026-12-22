"""Register /Game/Weapons/M870_MW19_20261222/SK_M870_MW19_Manny in modular_outfits.json
(both base Jason profiles and every body_variant such as Kaitlin) reusing the approved M4 Manny
profile (SK_M4_BareArmsV7, SK_M4_FittedSleevesV1, SK_M4_FittedFieldGlovesV1, KaitlinView_M4)
with hide_source_materials=[1, 2, 3] (exact arm slots of SK_M870_MW19_Manny).
Leaves legacy SK_M870_V7 100% untouched."""
import copy, json, shutil
from pathlib import Path

JSON_PATH = Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData\modular_outfits.json")
BACKUP = Path(r"D:\FPS3D\FPSGAME\Work\M870_MW19_Game_20261222\MannyBuild\modular_outfits.before_manny.json")
M4_KEY = "/Game/Weapons/M4HK416Replica/SK_M4_FoldingSights_HK416.SK_M4_FoldingSights_HK416"
NEW_KEY = "/Game/Weapons/M870_MW19_20261222/SK_M870_MW19_Manny.SK_M870_MW19_Manny"

raw = JSON_PATH.read_bytes()
if not BACKUP.exists():
    BACKUP.parent.mkdir(parents=True, exist_ok=True)
    BACKUP.write_bytes(raw)

data = json.loads(raw.decode("utf-8-sig"))
assert M4_KEY in data["profiles"], f"Missing {M4_KEY} in base profiles"
p = copy.deepcopy(data["profiles"][M4_KEY])
p["hide_source_materials"] = [1, 2, 3]
data["profiles"][NEW_KEY] = p
print(f"REGISTERED base profile[{NEW_KEY}]: rig_profile={p['rig_profile']} base={p['base']} hide={p['hide_source_materials']}")

for vk, vd in data.get("body_variants", {}).items():
    vp = vd.get("profiles", {})
    if M4_KEY in vp:
        p2 = copy.deepcopy(vp[M4_KEY])
        p2["hide_source_materials"] = [1, 2, 3]
        vp[NEW_KEY] = p2
        print(f"REGISTERED body_variant[{vk}][{NEW_KEY}]: rig_profile={p2['rig_profile']} base={p2['base']} hide={p2['hide_source_materials']}")

JSON_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
# Validate round-trip JSON
chk = json.loads(JSON_PATH.read_text(encoding="utf-8"))
assert NEW_KEY in chk["profiles"] and NEW_KEY in chk["body_variants"]["kaitlin"]["profiles"]
print("MODULAR_OUTFITS_UPDATED_OK")
