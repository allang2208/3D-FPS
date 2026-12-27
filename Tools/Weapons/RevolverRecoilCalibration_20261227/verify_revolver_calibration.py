"""Verify 100% GunplayRecoil::ShotMotion coverage across all 6 handguns x all wield modes."""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

PROJECT = Path(r"D:\FPS3D\FPSGAME")
WEAP = PROJECT / "Source/FPSGAME/Weapons"
GUNSMITH = {w["id"]: w["base"] for w in json.loads((PROJECT / "Content/ColdSteelData/gunsmith.json").read_text(encoding="utf-8-sig"))["weapons"]}

# Parse all 5 .inl track tables exactly like GunplayRecoil::FindTrack
INL_FILES = [
    "RevolverSingleRecoil.inl",
    "DualAkimboMW19Recoil.inl",
    "DualRevolversMW19Recoil.inl",
    "X13Recoil.inl",
    "PistolRecoilCalibration.inl",
]

tracks = []
for fn in INL_FILES:
    txt = (WEAP / fn).read_text(encoding="utf-8")
    for m in re.finditer(
        r'TEXT\("([^"]+)"\)\s*,\s*(\w+)\s*,\s*UE_ARRAY_COUNT\(\w+\)\s*,\s*(\d+)\s*,\s*([0-9.]+)f?\s*,\s*([0-9.]+)f?\s*,\s*([0-9.]+)f?\s*,\s*([0-9.]+)f?(?:\s*,\s*(nullptr|TEXT\("([^"]+)"\)))?',
        txt,
    ):
        path, arr, peak, hz, rec, shk, stab, def_raw, def_str = m.groups()
        tracks.append({
            "file": fn,
            "path": path.lower(),
            "definition": def_str.lower() if def_str else None,
            "peak": int(peak),
            "recoil": float(rec),
            "shake": float(shk),
            "stab": float(stab),
        })


def find_track(path: str, definition: str | None = None):
    pl = path.lower()
    dl = definition.lower() if definition else None
    if dl:
        for t in tracks:
            if t["file"] == "RevolverSingleRecoil.inl" and t["definition"] == dl and t["path"] == pl:
                return t
    for t in tracks:
        if t["file"] == "RevolverSingleRecoil.inl" and t["definition"] is None and t["path"] == pl:
            return t
    for t in tracks:
        if t["path"] == pl:
            return t
    return None


# Exhaustive matrix: all 6 handguns x (Single Hip, Single ADS, LeftTwoHand, Dual Right, Dual Left, Mixed Offhand Left)
MATRIX = [
    # M1911
    ("ue_m1911", "Single Hip", "/Game/Weapons/NightjarN9/R5/Single/Animations/A_N9_fire.A_N9_fire"),
    ("ue_m1911", "Single ADS", "/Game/Weapons/NightjarN9/R5/Single/Animations/A_N9_aim_fire.A_N9_aim_fire"),
    ("ue_m1911", "LeftTwoHand", "/Game/Weapons/PistolFamily/R3/M1911/Left/Animations/A_N9_fire.A_N9_fire"),
    ("ue_m1911", "Dual Right (MW19)", "/Game/Weapons/DualAkimboMW19_20261220/M1911/r/Animations/A_Dual_N9_r_fire.A_Dual_N9_r_fire"),
    ("ue_m1911", "Dual Left (MW19)", "/Game/Weapons/DualAkimboMW19_20261220/M1911/l/Animations/A_Dual_N9_l_fire.A_Dual_N9_l_fire"),
    ("ue_m1911", "Mixed Offhand", "/Game/Weapons/PistolFamily/R3/M1911/l/Animations/A_Dual_N9_l_fire.A_Dual_N9_l_fire"),
    # Pit Viper 2011
    ("ue_pit_viper2011", "Single Hip", "/Game/Weapons/PistolFamily/R3/PitViper2011/Single/Animations/A_PitViper2011_fire.A_PitViper2011_fire"),
    ("ue_pit_viper2011", "Single ADS", "/Game/Weapons/PistolFamily/R3/PitViper2011/Single/Animations/A_PitViper2011_aim_fire.A_PitViper2011_aim_fire"),
    ("ue_pit_viper2011", "LeftTwoHand", "/Game/Weapons/PistolFamily/R3/PitViper2011/Left/Animations/A_PitViper2011_fire.A_PitViper2011_fire"),
    ("ue_pit_viper2011", "Dual Right (MW19)", "/Game/Weapons/DualAkimboMW19_20261220/PitViper2011/r/Animations/A_Dual_PitViper2011_r_fire.A_Dual_PitViper2011_r_fire"),
    ("ue_pit_viper2011", "Dual Left (MW19)", "/Game/Weapons/DualAkimboMW19_20261220/PitViper2011/l/Animations/A_Dual_PitViper2011_l_fire.A_Dual_PitViper2011_l_fire"),
    ("ue_pit_viper2011", "Mixed Offhand", "/Game/Weapons/PistolFamily/R3/PitViper2011/l/Animations/A_Dual_PitViper2011_l_fire.A_Dual_PitViper2011_l_fire"),
    # G18
    ("ue_g18", "Single Hip", "/Game/Weapons/G18/X13_R2_20261218/Single/Animations/A_G18_fire.A_G18_fire"),
    ("ue_g18", "Single ADS", "/Game/Weapons/G18/X13_R2_20261218/Single/Animations/A_G18_aim_fire.A_G18_aim_fire"),
    ("ue_g18", "LeftTwoHand", "/Game/Weapons/G18/X13_R2_20261218/Left/Animations/A_G18_fire.A_G18_fire"),
    ("ue_g18", "Dual Right (MW19)", "/Game/Weapons/DualAkimboMW19_20261220/G18/r/Animations/A_Dual_G18_r_fire.A_Dual_G18_r_fire"),
    ("ue_g18", "Dual Left (MW19)", "/Game/Weapons/DualAkimboMW19_20261220/G18/l/Animations/A_Dual_G18_l_fire.A_Dual_G18_l_fire"),
    ("ue_g18", "Mixed Offhand", "/Game/Weapons/G18/X13_R2_20261218/Dual/l/Animations/A_Dual_G18_l_fire.A_Dual_G18_l_fire"),
    # Desert Eagle
    ("ue_desert_eagle", "Single Hip/ADS", "/Game/Weapons/DesertEagle/R12/Single/Animations/A_DE50_fire.A_DE50_fire"),
    ("ue_desert_eagle", "Dual Right (MW19)", "/Game/Weapons/DualAkimboMW19_20261220/DesertEagle/r/Animations/A_Dual_DE50_r_fire.A_Dual_DE50_r_fire"),
    ("ue_desert_eagle", "Dual Left (MW19)", "/Game/Weapons/DualAkimboMW19_20261220/DesertEagle/l/Animations/A_Dual_DE50_l_fire.A_Dual_DE50_l_fire"),
    ("ue_desert_eagle", "Mixed Offhand", "/Game/Weapons/PistolFamily/R3/DesertEagle/l/Animations/A_Dual_DE50_l_fire.A_Dual_DE50_l_fire"),
    # Dan-Wesson 715
    ("ue_dan_wesson715", "Single Hip", "/Game/Weapons/DanWesson715/BasiliskFullR1/Animations/A_DW715_fire.A_DW715_fire"),
    ("ue_dan_wesson715", "Single ADS", "/Game/Weapons/DanWesson715/BasiliskFullR1/Animations/A_DW715_fire_ads.A_DW715_fire_ads"),
    ("ue_dan_wesson715", "LeftTwoHand", "/Game/Weapons/PistolLeftTwoHand20261020/DW715/A_LeftTwoHand_DW715_fire.A_LeftTwoHand_DW715_fire"),
    ("ue_dan_wesson715", "Dual Right (MW19)", "/Game/Weapons/DualRevolversMW19_20261220/DW715/r/Animations/A_Dual_DW715_r_fire.A_Dual_DW715_r_fire"),
    ("ue_dan_wesson715", "Dual Left (MW19)", "/Game/Weapons/DualRevolversMW19_20261220/DW715/l/Animations/A_Dual_DW715_l_fire.A_Dual_DW715_l_fire"),
    ("ue_dan_wesson715", "Mixed Offhand", "/Game/Weapons/PistolDualWield20260914/DW715/l/NaturalAimV3/Animations/A_Dual_DW715_l_fire.A_Dual_DW715_l_fire"),
    # RSH-12
    ("ue_rsh12", "Single Hip/ADS", "/Game/Weapons/DanWesson715/BasiliskFullR1/Animations/A_DW715_fire.A_DW715_fire"),
    ("ue_rsh12", "LeftTwoHand", "/Game/Weapons/PistolLeftTwoHand20261020/RSH12/A_LeftTwoHand_RSH12_fire.A_LeftTwoHand_RSH12_fire"),
    ("ue_rsh12", "Dual Right (MW19)", "/Game/Weapons/DualRevolversMW19_20261220/RSH12/r/Animations/A_Dual_RSH12_r_fire.A_Dual_RSH12_r_fire"),
    ("ue_rsh12", "Dual Left (MW19)", "/Game/Weapons/DualRevolversMW19_20261220/RSH12/l/Animations/A_Dual_RSH12_l_fire.A_Dual_RSH12_l_fire"),
    ("ue_rsh12", "Mixed Offhand", "/Game/Weapons/PistolDualWield20260914/DW715/l/NaturalAimV3/Animations/A_Dual_DW715_l_fire.A_Dual_DW715_l_fire"),
]

missing = 0
for wid, mode, path in MATRIX:
    t = find_track(path, wid)
    if not t:
        print(f"MISSING: {wid:18s} | {mode:18s} | {path}")
        missing += 1
    else:
        b = GUNSMITH[wid]
        bare_gain = math.sqrt(b["recoil"] / t["recoil"])
        print(f"OK     : {wid:18s} | {mode:18s} | {t['file']:28s} | ref={t['recoil']:.0f}/{t['shake']:.0f}/{t['stab']:.2f} | bareGain={bare_gain:.3f}")

# Verify RevolverSingleTracks bareGain == 1.000 for ALL DW715 & RSH12 entries
for wid, mode, path in MATRIX:
    if wid in ("ue_dan_wesson715", "ue_rsh12"):
        t = find_track(path, wid)
        assert t is not None
        b = GUNSMITH[wid]
        assert abs(t["recoil"] - b["recoil"]) < 1e-4, f"Ref recoil mismatch {wid} {mode}"
        assert abs(t["shake"] - b["camera_shake"]) < 1e-4, f"Ref shake mismatch {wid} {mode}"
        assert abs(t["stab"] - b.get("stability_mult", 1.0)) < 1e-4, f"Ref stab mismatch {wid} {mode}"

print(f"\nHANDGUN_RECOIL_COVERAGE: {len(MATRIX) - missing}/{len(MATRIX)} PASS (missing={missing})")
assert missing == 0
