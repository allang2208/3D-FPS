#!/usr/bin/env python3
"""Consolidate all 15 user-approved Wooden Buckler Shield audio takes,
master to 48 kHz / 24-bit PCM Mono via Tools/AudioPipeline/master_audio.py,
and emit provenance.json + import_spec.json for headless UE5 import.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(r"D:\FPS3D\FPSGAME")
SHIELD_SRC = PROJECT_ROOT / r"SourceAssets\Weapons\Shields\WoodenBuckler"
BATCH_DIR = SHIELD_SRC / "AudioV2_Final"
RAW_DIR = BATCH_DIR / "SelectedRaw"
MASTERS_DIR = BATCH_DIR / "FinalMasters"
DEST_UE_PATH = "/Game/Weapons/Shields/WoodenBuckler20261128/Audio"

# Exact 15 user-approved takes across R2, R3, R5, R6 (Normal Block keeps existing S_RuneSword_Parry)
APPROVED = [
    # Parry Trigger (3 user-approved Ref02 direct optimizations)
    ("S_Shield_ParryTrigger_01",
     SHIELD_SRC / r"AudioR6_FinalFill\Audition\01_ParryTrigger_Ref02Opt\R6_01_Parry_V2_Ref02TightPunch.wav",
     {"highpass_hz": 30.0, "target_rms_dbfs": -12.0, "peak_ceiling_dbfs": -1.3, "trim_threshold_db": -48.0, "pre_pad_ms": 1.5, "post_pad_ms": 20.0},
     "local_user_directed_reference_derived",
     "Direct studio optimization of Ref02_Vindictus_HeavyStanderStance_t42.wav (V2 TightPunch) per user instruction; keep local, do not redistribute in public Git per WORKFLOW.md §5."),
    ("S_Shield_ParryTrigger_02",
     SHIELD_SRC / r"AudioR6_FinalFill\Audition\01_ParryTrigger_Ref02Opt\R6_01_Parry_V3_Ref02WarmOakWeight.wav",
     {"highpass_hz": 28.0, "target_rms_dbfs": -11.5, "peak_ceiling_dbfs": -1.3, "trim_threshold_db": -48.0, "pre_pad_ms": 1.5, "post_pad_ms": 20.0},
     "local_user_directed_reference_derived",
     "Direct studio optimization of Ref02_Vindictus_HeavyStanderStance_t42.wav (V3 WarmOakWeight) per user instruction; keep local, do not redistribute in public Git per WORKFLOW.md §5."),
    ("S_Shield_ParryTrigger_03",
     SHIELD_SRC / r"AudioR6_FinalFill\Audition\01_ParryTrigger_Ref02Opt\R6_01_Parry_V4_Ref02SubtleIronEdge.wav",
     {"highpass_hz": 30.0, "target_rms_dbfs": -11.8, "peak_ceiling_dbfs": -1.3, "trim_threshold_db": -48.0, "pre_pad_ms": 1.5, "post_pad_ms": 20.0},
     "local_user_directed_reference_derived",
     "Direct studio optimization of Ref02_Vindictus_HeavyStanderStance_t42.wav (V4 SubtleIronEdge) per user instruction; keep local, do not redistribute in public Git per WORKFLOW.md §5."),

    # Guard Raise / Brace (Heavy wrapped bundle / cloth gear shake)
    ("S_Shield_Brace_01",
     SHIELD_SRC / r"AudioR6_FinalFill\Audition\02_Brace_HeavyGear\R6_02_Brace_V1_HeavyBundleShake.wav",
     {"highpass_hz": 35.0, "target_rms_dbfs": -15.0, "peak_ceiling_dbfs": -1.5, "trim_threshold_db": -48.0, "pre_pad_ms": 2.0, "post_pad_ms": 25.0},
     "CC0-1.0",
     "Freesound CC0 1.0 real microphone recordings: fs_428337 Canvas Dropcloth Snap 1 + fs_530618 Backpack Shake (<1.25 kHz)."),

    # Guard Break (2 user-approved R3 oak beam/door smashes)
    ("S_Shield_GuardBreak_01",
     SHIELD_SRC / r"AudioR3\Audition\03_GuardBreak\R3_03_GuardBreak_V1.wav",
     {"highpass_hz": 32.0, "target_rms_dbfs": -13.0, "peak_ceiling_dbfs": -1.3, "trim_threshold_db": -46.0, "pre_pad_ms": 1.5, "post_pad_ms": 25.0},
     "Colab-MMAudio-MIT / Project-Owned",
     "Colab GPU MMAudio (MIT) oak beam heavy strike R3_03_GuardBreak_V1, approved by user."),
    ("S_Shield_GuardBreak_02",
     SHIELD_SRC / r"AudioR3\Audition\03_GuardBreak\R3_03_GuardBreak_V2.wav",
     {"highpass_hz": 32.0, "target_rms_dbfs": -13.0, "peak_ceiling_dbfs": -1.3, "trim_threshold_db": -46.0, "pre_pad_ms": 1.5, "post_pad_ms": 25.0},
     "Colab-MMAudio-MIT / Project-Owned",
     "Colab GPU MMAudio (MIT) oak door heavy strike R3_03_GuardBreak_V2, approved by user."),

    # Shield Whoosh (Muffled cut)
    ("S_Shield_Whoosh_01",
     SHIELD_SRC / r"AudioR6_FinalFill\Audition\03_ShieldWhoosh\R6_03_WhooshLight_V2_MuffledCut.wav",
     {"highpass_hz": 38.0, "target_rms_dbfs": -13.5, "peak_ceiling_dbfs": -1.5, "trim_threshold_db": -48.0, "pre_pad_ms": 2.0, "post_pad_ms": 20.0},
     "Project-Owned",
     "Layered project-owned studio swings: S_TwoHandInspect_Air_02 + S_Warhammer_NormalSwing."),

    # Shield Bash / Slam Hit (R5 V2 IronBossBash)
    ("S_Shield_BashHit_01",
     SHIELD_SRC / r"AudioR5_RefDev\Audition\04_ShieldBash\R5_04_ShieldBash_V2_IronBossBash.wav",
     {"highpass_hz": 30.0, "target_rms_dbfs": -11.5, "peak_ceiling_dbfs": -1.3, "trim_threshold_db": -48.0, "pre_pad_ms": 1.5, "post_pad_ms": 25.0},
     "Project-Owned / CC0-1.0",
     "100% original organic Foley resynthesis (Ref04 blueprint): gate_iron + oak_shield_hit_03 + E_HeavySnap + S_MeleeHit_Quick + S_DoorPushImpact + S_Warhammer_GroundImpact."),

    # Charge Launch (R3 V4 Heavy stomp + low air launch)
    ("S_Shield_ChargeLaunch_01",
     SHIELD_SRC / r"AudioR3\Audition\06_ChargeLaunch\R3_06_ChargeLaunch_V4.wav",
     {"highpass_hz": 32.0, "target_rms_dbfs": -13.5, "peak_ceiling_dbfs": -1.5, "trim_threshold_db": -46.0, "pre_pad_ms": 2.0, "post_pad_ms": 25.0},
     "Colab-MMAudio-MIT / Project-Owned",
     "Colab GPU MMAudio (MIT) heavy boot stomp & low rush air R3_06_ChargeLaunch_V4, approved by user."),

    # Charge Brake (2 user-approved R2 gravel skid brakes)
    ("S_Shield_ChargeBrake_01",
     SHIELD_SRC / r"AudioR2\Audition\07_ChargeBrake\07_ChargeBrake_V2.wav",
     {"highpass_hz": 40.0, "target_rms_dbfs": -14.5, "peak_ceiling_dbfs": -1.5, "trim_threshold_db": -46.0, "pre_pad_ms": 2.0, "post_pad_ms": 25.0},
     "Colab-MMAudio-MIT / Project-Owned",
     "Colab GPU MMAudio (MIT) gravel slide brake with stop 07_ChargeBrake_V2, approved by user."),
    ("S_Shield_ChargeBrake_02",
     SHIELD_SRC / r"AudioR2\Audition\07_ChargeBrake\07_ChargeBrake_V3.wav",
     {"highpass_hz": 40.0, "target_rms_dbfs": -14.5, "peak_ceiling_dbfs": -1.5, "trim_threshold_db": -46.0, "pre_pad_ms": 2.0, "post_pad_ms": 25.0},
     "Colab-MMAudio-MIT / Project-Owned",
     "Colab GPU MMAudio (MIT) crisp short gravel brake 07_ChargeBrake_V3, approved by user."),

    # Charge Body Impact (2 user-approved takes: R3 V4 + R5 V1 OakChestRam)
    ("S_Shield_ChargeImpact_01",
     SHIELD_SRC / r"AudioR3\Audition\08_ImpactBody\R3_08_ImpactBody_V4.wav",
     {"highpass_hz": 28.0, "target_rms_dbfs": -12.0, "peak_ceiling_dbfs": -1.3, "trim_threshold_db": -46.0, "pre_pad_ms": 1.5, "post_pad_ms": 25.0},
     "Colab-MMAudio-MIT / Project-Owned",
     "Colab GPU MMAudio (MIT) deep chest body impact R3_08_ImpactBody_V4, approved by user."),
    ("S_Shield_ChargeImpact_02",
     SHIELD_SRC / r"AudioR5_RefDev\Audition\01_ChargeImpact\R5_01_ChargeImpact_V1_OakChestRam.wav",
     {"highpass_hz": 28.0, "target_rms_dbfs": -11.8, "peak_ceiling_dbfs": -1.3, "trim_threshold_db": -48.0, "pre_pad_ms": 1.5, "post_pad_ms": 30.0},
     "Project-Owned",
     "100% original organic Foley resynthesis (Ref01 blueprint): S_DoorPushImpact + S_MeleeHit_Quick + E_HeavySnap + oak_shield_hit_03 + S_Warhammer_Uppercut + S_TwoHandInspect_Air_01."),

    # Wall / Boss Hard Arrest Stop (R6 V2 HeavyLordArrest)
    ("S_Shield_WallBossStop_01",
     SHIELD_SRC / r"AudioR6_FinalFill\Audition\04_WallBossStop\R6_04_WallBossStop_V2_HeavyLordArrest.wav",
     {"highpass_hz": 28.0, "target_rms_dbfs": -12.0, "peak_ceiling_dbfs": -1.3, "trim_threshold_db": -48.0, "pre_pad_ms": 1.5, "post_pad_ms": 30.0},
     "Project-Owned",
     "100% original organic Foley: S_DoorPushImpact + gate_iron + R3_03_GuardBreak_V2 + S_Warhammer_GroundImpact + gate."),

    # Spec Shockwave (R7 V2 HeavyGroundQuake — 0ms instant heavy seismic shockwave, user approved)
    ("S_Shield_Shockwave_01",
     SHIELD_SRC / r"AudioR7_ChargeShockwave\Audition\R7_ChargeShockwave_V2_HeavyGroundQuake.wav",
     {"highpass_hz": 28.0, "target_rms_dbfs": -12.0, "peak_ceiling_dbfs": -1.3, "trim_threshold_db": -48.0, "pre_pad_ms": 1.5, "post_pad_ms": 30.0},
     "Project-Owned",
     "100% original organic Foley seismic shockwave R7 V2 HeavyGroundQuake (0ms onset, 0.74s): S_M66_SlamImpact_V19 + S_HeQue_JumpImpactV02 + S_Warhammer_GroundImpact + S_DoorPushImpact + gate."),
]


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    MASTERS_DIR.mkdir(parents=True, exist_ok=True)

    master_items = []
    prov_entries = []
    import_sounds = []

    for asset_name, src_path, dsp, license_tag, note in APPROVED:
        raw_copy = RAW_DIR / f"{asset_name}_raw.wav"
        if src_path.exists():
            shutil.copy2(src_path, raw_copy)
        elif not raw_copy.exists():
            raise FileNotFoundError(f"Missing approved source and raw copy: {src_path}")
        master_rel = f"FinalMasters/{asset_name}.wav"
        raw_rel = f"SelectedRaw/{asset_name}_raw.wav"

        master_items.append({
            "name": asset_name,
            "preset": "sfx_spatial",
            "input": raw_rel,
            "output": master_rel,
            "dsp": dsp,
        })

        prov_entries.append({
            "asset_name": asset_name,
            "ue_package": f"{DEST_UE_PATH}/{asset_name}",
            "original_audition_path": str(src_path),
            "selected_raw_path": str(raw_copy),
            "selected_raw_sha256": sha256(raw_copy),
            "master_wav_path": str(MASTERS_DIR / f"{asset_name}.wav"),
            "license_status": license_tag,
            "notes": note,
        })

        import_sounds.append({
            "wav_path": f"SourceAssets/Weapons/Shields/WoodenBuckler/AudioV2_Final/{master_rel}",
            "destination_path": DEST_UE_PATH,
            "asset_name": asset_name,
            "looping": False,
            "volume": 1.0,
            "compression_quality": 90,
            "loading_behavior": "FORCE_INLINE",
            "attenuation": "shield_3d",
            "concurrency": "shield_con",
            "force_reimport": True,
            "source_provenance": "SourceAssets/Weapons/Shields/WoodenBuckler/AudioV2_Final/provenance.json",
        })

    master_spec = {
        "manifest_out": "master_manifest.json",
        "items": master_items,
    }
    master_spec_path = BATCH_DIR / "master_spec.json"
    master_spec_path.write_text(json.dumps(master_spec, indent=2, ensure_ascii=False), encoding="utf-8")

    # Run deterministic official pipeline master_audio.py
    cmd = [sys.executable, str(PROJECT_ROOT / "Tools/AudioPipeline/master_audio.py"), "--spec", str(master_spec_path)]
    subprocess.run(cmd, check=True)

    # Enrich provenance with final master SHA-256 + metrics
    manifest = json.loads((BATCH_DIR / "master_manifest.json").read_text(encoding="utf-8"))
    by_name = {it.get("name"): it for it in manifest.get("items", [])}
    for e in prov_entries:
        m_path = Path(e["master_wav_path"])
        e["master_sha256"] = sha256(m_path)
        e["master_metrics"] = by_name.get(e["asset_name"], {})

    provenance = {
        "feature": "WoodenBuckler Shield Combat Audio Overhaul V2",
        "batch": "WoodenBucklerAudioV2_20261201",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "ue_destination": DEST_UE_PATH,
        "format": "48 kHz / 24-bit PCM Mono (sfx_spatial)",
        "kept_existing_assets": [
            "/Game/Weapons/AzureRunesword20260913/S_RuneSword_Parry (Normal Shield Block, user confirmed keep)"
        ],
        "git_redistribution_note": "S_Shield_ParryTrigger_01..03 are local user-directed optimizations of Ref02_Vindictus_HeavyStanderStance_t42.wav; keep in local Content/ & F:/Y: backups only, do not push raw/derived audio binaries to public Git per WORKFLOW.md §5.",
        "entries": prov_entries,
    }
    (BATCH_DIR / "provenance.json").write_text(json.dumps(provenance, indent=2, ensure_ascii=False), encoding="utf-8")

    import_spec = {
        "attenuations": {
            "shield_3d": {
                "destination_path": DEST_UE_PATH,
                "name": "ATT_ShieldCombat_3D",
                "attenuate": True,
                "spatialize": True,
                "inner_radius": 320.0,
                "falloff_distance": 2600.0,
            }
        },
        "concurrencies": {
            "shield_con": {
                "destination_path": DEST_UE_PATH,
                "name": "CON_ShieldCombat",
                "max_count": 4,
                "limit_to_owner": False,
                "resolution_rule": "STOP_OLDEST",
            }
        },
        "sounds": import_sounds,
    }
    (BATCH_DIR / "import_spec.json").write_text(json.dumps(import_spec, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nMastered {len(APPROVED)} Shield Combat WAVs -> {MASTERS_DIR}")


if __name__ == "__main__":
    main()
