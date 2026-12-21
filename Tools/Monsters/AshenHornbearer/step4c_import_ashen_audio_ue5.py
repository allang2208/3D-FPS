"""Step 4c: Import 19 finalized AshenHornbearer Lord body SoundWaves into UE 5.8
(/Game/Monsters/AshenHornbearer/Audio/S_AshenHornbearer_*) AND export local
AnimalVarietyPack Wolf_Run & DeerDoe_Run FBXs for Track 1 real-animation retarget comparison.

Excludes the 3 custom impact hits (12/14/16) because AAshenHornbearerLord directly reuses
the project's player melee hit SFX (/Game/Audio/WeaponHit20260916/S_MeleeHit_Quick).
Keeps BOTH AggroRoar A/B and Death A/B for random playback!
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

AUDITION_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/AshenHornbearer/Audio/Audition_R1")
DEST_PKG = "/Game/Monsters/AshenHornbearer/Audio"
R20_DIR = Path(r"F:/FPSGAMEData/ArtProduction/AshenHornbearer/R20_RunResearch")
R20_DIR.mkdir(parents=True, exist_ok=True)

# 19 finalized body audio assets (Roar A/B & Death A/B both imported for random playback; hits reuse S_MeleeHit_Quick!)
IMPORT_MAP = [
    ("01_HoofWalk_01.wav",               "S_AshenHornbearer_HoofWalk_01"),
    ("02_HoofWalk_02.wav",               "S_AshenHornbearer_HoofWalk_02"),
    ("03_HoofWalk_03.wav",               "S_AshenHornbearer_HoofWalk_03"),
    ("04_HoofWalk_04.wav",               "S_AshenHornbearer_HoofWalk_04"),
    ("05_HoofGallop_01.wav",             "S_AshenHornbearer_HoofGallop_01"),
    ("06_HoofGallop_02.wav",             "S_AshenHornbearer_HoofGallop_02"),
    ("07_HoofGallop_03.wav",             "S_AshenHornbearer_HoofGallop_03"),
    ("08_HoofGallop_04.wav",             "S_AshenHornbearer_HoofGallop_04"),
    ("09_AggroRoar_A_SacredStag.wav",    "S_AshenHornbearer_AggroRoar_A"),
    ("09_AggroRoar_B_DeepHollowLord.wav","S_AshenHornbearer_AggroRoar_B"),
    ("10_ChargeStart.wav",               "S_AshenHornbearer_ChargeStart"),
    ("11_ChargeImpact_Swing.wav",        "S_AshenHornbearer_ChargeImpact_Swing"),
    ("13_MeleeStomp_Swing.wav",          "S_AshenHornbearer_MeleeStomp_Swing"),
    ("15_SpinHindKick_Swing.wav",        "S_AshenHornbearer_SpinHindKick_Swing"),
    ("17_BrazierCast_Shake.wav",         "S_AshenHornbearer_BrazierCast_Shake"),
    ("18_HitReact.wav",                  "S_AshenHornbearer_HitReact"),
    ("19_Stun.wav",                      "S_AshenHornbearer_Stun"),
    ("20_Death_A_SacredBellowCollapse.wav", "S_AshenHornbearer_Death_A"),
    ("20_Death_B_DeepRattleCollapse.wav",   "S_AshenHornbearer_Death_B"),
]

LOCAL_RUN_EXPORTS = [
    ("/Game/AnimalVarietyPack/Wolf/Animations/ANIM_Wolf_Run",           "AVP_Wolf_Run.fbx"),
    ("/Game/AnimalVarietyPack/DeerStagAndDoe/Animations/ANIM_DeerDoe_Run", "AVP_DeerDoe_Run.fbx"),
    ("/Game/AnimalVarietyPack/Fox/Animations/ANIM_Fox_Run",             "AVP_Fox_Run.fbx"),
]


def import_audio() -> list[dict]:
    asset_tools = u.AssetToolsHelpers.get_asset_tools()
    tasks = []
    meta = []
    for wav_name, dst_name in IMPORT_MAP:
        src = AUDITION_DIR / wav_name
        if not src.exists():
            raise FileNotFoundError(f"Missing WAV: {src}")
        t = u.AssetImportTask()
        t.set_editor_property("filename", str(src))
        t.set_editor_property("destination_path", DEST_PKG)
        t.set_editor_property("destination_name", dst_name)
        t.set_editor_property("replace_existing", True)
        t.set_editor_property("automated", True)
        t.set_editor_property("save", True)
        tasks.append(t)
        meta.append((wav_name, dst_name))

    asset_tools.import_asset_tasks(tasks)

    results = []
    for (wav_name, dst_name) in meta:
        pkg = f"{DEST_PKG}/{dst_name}"
        obj = u.load_asset(pkg)
        ok = obj is not None
        dur = float(obj.get_editor_property("duration")) if ok else 0.0
        if ok:
            u.EditorAssetLibrary.save_loaded_asset(obj, only_if_is_dirty=False)
        print(f"[AUDIO-IMPORT] {dst_name:38s} ok={ok} dur={dur:.2f}s <- {wav_name}", flush=True)
        results.append({"asset": f"{pkg}.{dst_name}", "src": wav_name, "ok": ok, "duration_s": round(dur, 3)})
    return results


def export_local_runs() -> list[dict]:
    out = []
    fbx_opts = u.FbxExportOption()
    fbx_opts.set_editor_property("ascii", False)
    fbx_opts.set_editor_property("force_front_x_axis", False)
    fbx_opts.set_editor_property("export_morph_targets", False)
    fbx_opts.set_editor_property("export_preview_mesh", True)
    fbx_opts.set_editor_property("collision", False)

    for pkg, out_name in LOCAL_RUN_EXPORTS:
        obj = u.load_asset(pkg)
        if not obj:
            print(f"[RUN-EXPORT-MISS] {pkg}", flush=True)
            out.append({"asset": pkg, "ok": False})
            continue
        dst = R20_DIR / out_name
        task = u.AssetExportTask()
        task.set_editor_property("object", obj)
        task.set_editor_property("filename", str(dst))
        task.set_editor_property("selected", False)
        task.set_editor_property("replace_identical", True)
        task.set_editor_property("prompt", False)
        task.set_editor_property("automated", True)
        task.set_editor_property("use_file_archive", False)
        task.set_editor_property("write_empty_files", False)
        task.set_editor_property("options", fbx_opts)
        ok = bool(u.Exporter.run_asset_export_task(task))
        sz = dst.stat().st_size if dst.exists() else 0
        print(f"[RUN-EXPORT] {out_name:24s} ok={ok} bytes={sz}", flush=True)
        out.append({"asset": pkg, "fbx": str(dst), "ok": ok and sz > 1000, "bytes": sz})
    return out


def main():
    audio_res = import_audio()
    run_res = export_local_runs()
    receipt = {
        "audio_imported": sum(1 for r in audio_res if r["ok"]),
        "audio_total": len(audio_res),
        "audio": audio_res,
        "local_runs": run_res,
    }
    receipt_path = Path(r"F:/FPSGAMEData/ArtProduction/AshenHornbearer/R1/ue5_audio_import_receipt.json")
    receipt_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[DONE] AUDIO_IMPORT={receipt['audio_imported']}/{receipt['audio_total']} RUN_EXPORT={sum(1 for r in run_res if r['ok'])}/{len(run_res)}", flush=True)
    u.SystemLibrary.quit_editor()


if __name__ == "__main__":
    main()
