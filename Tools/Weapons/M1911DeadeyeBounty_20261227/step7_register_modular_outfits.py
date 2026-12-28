"""Step 7: Back up modular_outfits.json (SHA-256 + restore_before.ps1) and register all 6 Deadeye Bounty rigs (Male + Female)."""
import copy
import hashlib
import json
import shutil
from pathlib import Path

ROOT = Path(r"D:\FPS3D\FPSGAME")
BEFORE = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911DeadeyeBounty_20261227\Before")
REL = Path(r"Content\ColdSteelData\modular_outfits.json")
SRC = ROOT / REL
DST = BEFORE / REL

DST.parent.mkdir(parents=True, exist_ok=True)
if not DST.exists():
    shutil.copy2(SRC, DST)
    h = hashlib.sha256(SRC.read_bytes()).hexdigest().upper()
    mf = BEFORE / "backup_manifest.json"
    man = json.loads(mf.read_text(encoding="utf-8-sig"))
    if not any(x["rel"] == str(REL) for x in man):
        man.append({"rel": str(REL), "sha256": h, "bytes": SRC.stat().st_size})
        mf.write_text(json.dumps(man, indent=2, ensure_ascii=False), encoding="utf-8")
    rp = BEFORE / "restore_before.ps1"
    line = f'Copy-Item -LiteralPath "{DST}" -Destination "{SRC}" -Force'
    txt = rp.read_text(encoding="utf-8-sig")
    if line not in txt:
        rp.write_text(txt.rstrip() + "\r\n" + line + "\r\n", encoding="utf-8")

PAIRS = [
    ("/Game/Weapons/M1911/SplitBolt_20261227/SK_N9_SplitBolt_Manny.SK_N9_SplitBolt_Manny",
     "/Game/Weapons/M1911/DeadeyeBounty_20261227/SK_N9_DeadeyeBounty_Manny.SK_N9_DeadeyeBounty_Manny"),
    ("/Game/Weapons/M1911/SplitBolt_20261227/SK_N9_SplitBolt_Left.SK_N9_SplitBolt_Left",
     "/Game/Weapons/M1911/DeadeyeBounty_20261227/SK_N9_DeadeyeBounty_Left.SK_N9_DeadeyeBounty_Left"),
    ("/Game/Weapons/M1911/SplitBolt_20261227/SK_Dual_N9_SplitBolt_r.SK_Dual_N9_SplitBolt_r",
     "/Game/Weapons/M1911/DeadeyeBounty_20261227/SK_Dual_N9_DeadeyeBounty_r.SK_Dual_N9_DeadeyeBounty_r"),
    ("/Game/Weapons/M1911/SplitBolt_20261227/SK_Dual_N9_SplitBolt_l.SK_Dual_N9_SplitBolt_l",
     "/Game/Weapons/M1911/DeadeyeBounty_20261227/SK_Dual_N9_DeadeyeBounty_l.SK_Dual_N9_DeadeyeBounty_l"),
    ("/Game/Weapons/M1911/SplitBolt_20261227/SK_Dual_N9_SplitBolt_MW19_r.SK_Dual_N9_SplitBolt_MW19_r",
     "/Game/Weapons/M1911/DeadeyeBounty_20261227/SK_Dual_N9_DeadeyeBounty_MW19_r.SK_Dual_N9_DeadeyeBounty_MW19_r"),
    ("/Game/Weapons/M1911/SplitBolt_20261227/SK_Dual_N9_SplitBolt_MW19_l.SK_Dual_N9_SplitBolt_MW19_l",
     "/Game/Weapons/M1911/DeadeyeBounty_20261227/SK_Dual_N9_DeadeyeBounty_MW19_l.SK_Dual_N9_DeadeyeBounty_MW19_l"),
]

data = json.loads(SRC.read_text(encoding="utf-8"))
added = 0


def walk(obj):
    global added
    if isinstance(obj, dict):
        for v in list(obj.values()):
            walk(v)
        for sb, de in PAIRS:
            if sb in obj and de not in obj:
                obj[de] = copy.deepcopy(obj[sb])
                added += 1
    elif isinstance(obj, list):
        for x in obj:
            walk(x)


walk(data)
assert added == 12, f"Expected 12 (6 male + 6 female), got {added}"
SRC.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
# Re-parse verify
chk = json.loads(SRC.read_text(encoding="utf-8"))
cnt = SRC.read_text(encoding="utf-8").count("DeadeyeBounty_20261227")
assert cnt == 12, cnt
print(f"MODULAR_OUTFITS_OK added={added} total_refs={cnt}")
