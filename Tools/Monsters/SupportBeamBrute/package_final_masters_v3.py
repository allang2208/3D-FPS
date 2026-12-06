import hashlib
import json
import os
import shutil
from datetime import datetime
import numpy as np
import soundfile as sf

AUDITION_V3 = r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SupportBeamBrute\Audio\Audition_V3"
FINAL_DIR = r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SupportBeamBrute\Audio\FinalMasters_V3"
os.makedirs(FINAL_DIR, exist_ok=True)

SELECTED = [
    # (UE Asset Name, relative path under Audition_V3, selection note, source recipe)
    ("S_SupportBeam_GuardHit", r"01_guard_hit\01_guard_hit_A_RealV3.wav", "User selected V3 A (实心巨橡木硬顶)", "RealLib: ebs_tree_chop_1 + fgs_axe_chop_tree + ebs_building_destruct + buckler_oak_hit_raw + buckler_bash_hit"),
    ("S_SupportBeam_Break", r"02_beam_break\02_beam_break_A_RealV3.wav", "User selected V3 A (三段完整掰断, snap peak @ 0.365s)", "RealLib: siege_ballista_tension + fgs_bow_tension + fgs_bone_crack + ebs_building_destruct + ebs_tree_chop_1/3 + fgs_strip_bark + ff_wood01/03 + ff_gravel"),
    ("S_SupportBeam_Thrust", r"03_beam_thrust\03_beam_thrust_C_RealV3.wav", "User selected V3 C (攻城木桩惯性前顶)", "RealLib: siege_treb_release + wh_normal_swing + sword_attack + buckler_charge_launch"),
    ("S_SupportBeam_Sweep", r"04_beam_sweep\04_beam_sweep_B_RealV3.wav", "User selected V3 B (重压低沉大横扫)", "RealLib: siege_treb_release + fgs_sword_heavy + wh_normal_swing + fgs_wind_storm"),
    ("S_SupportBeam_FistSlam", r"05_fist_slam\05_fist_slam_A_RealV3.wav", "Default recommended V3 A (爆岩地震拳; B/C kept archived for quick swap)", "RealLib: fgs_pickaxe_hard_stone + ebs_pickaxe_1 + ebs_building_destruct + wh_ground_impact + m66_slam_impact + fgs_pickaxe_rock + th_thunder1"),
    ("S_SupportBeam_ChargeRoar", r"06_charge_roar\06_charge_roar_A_LOCKED_V2.wav", "User locked V2 A (Colab TangoFlux 粗哑巨汉怒吼)", "Colab TangoFlux 06_charge_roar_tf01_01_s961"),
    ("S_SupportBeam_ChargeImpact", r"07_charge_aoe_impact\07_charge_aoe_impact_C_RealV3.wav", "User selected V3 C (干脆巨木顶撞爆碎, 5m AOE 命中)", "RealLib: buckler_charge_imp1 + buckler_guard_break1 + ebs_tree_chop_4 + buckler_shockwave + ff_gravel"),
    ("S_SupportBeam_Step01", r"08_heavy_step\08_heavy_step_A_RealV3.wav", "User selected V3 4-step random pool #1 (重靴踏碎石)", "RealLib: sc_step_dirt1 + m66_foot_l + ff_gravel + arm_walk1"),
    ("S_SupportBeam_Step02", r"08_heavy_step\08_heavy_step_B_RealV3.wav", "User selected V3 4-step random pool #2 (重靴踏岩石)", "RealLib: sc_step_dirt2 + m66_foot_r + ff_stone01 + arm_walk2"),
    ("S_SupportBeam_Step03", r"08_heavy_step\08_heavy_step_C_RealV3.wav", "User selected V3 4-step random pool #3 (沉闷重踏)", "RealLib: sc_step_dirt3 + ff_wood01 + ff_gravel"),
    ("S_SupportBeam_Step04", r"08_heavy_step\08_heavy_step_D_RealV3.wav", "User selected V3 4-step random pool #4 (冲刺猛踏)", "RealLib: sc_step_dirt5 + m66_foot_l + ff_stone01 + arm_run1"),
    ("S_SupportBeam_Death", r"09_death\09_death_C_RealV3.wav", "User selected V3 C (深沉长吼衰竭倒塌)", "RealLib: m66_death + fgs_groan_low + fgs_death_rattle + sc_step_dirt1 + m66_land + ebs_door_close + ff_gravel + ff_wood03"),
]

provenance = {
    "asset_family": "SupportBeamBrute (矿井搬运工)",
    "version": "Audio_V3_RealLibLayered",
    "generated_at": datetime.now().isoformat(timespec="seconds"),
    "format_spec": "48000 Hz, 24-bit PCM Mono, Peak <= -1.5 dBFS",
    "ue_target_folder": "/Game/Monsters/SupportBeamBrute/Audio",
    "sound_cues": {
        "SC_SupportBeam_HeavyStep": [
            "S_SupportBeam_Step01",
            "S_SupportBeam_Step02",
            "S_SupportBeam_Step03",
            "S_SupportBeam_Step04",
        ]
    },
    "masters": [],
}

for asset_name, rel, note, recipe in SELECTED:
    src = os.path.join(AUDITION_V3, rel)
    dst = os.path.join(FINAL_DIR, f"{asset_name}.wav")
    if not os.path.isfile(src):
        raise FileNotFoundError(f"Missing selected WAV: {src}")
    x, sr = sf.read(src, dtype="float32")
    if x.ndim > 1:
        x = x.mean(axis=1)
    assert sr == 48000, f"Unexpected sr {sr} for {src}"
    assert np.isfinite(x).all(), f"NaN/Inf in {src}"
    pk = float(np.max(np.abs(x)) + 1e-12)
    pk_db = 20.0 * np.log10(pk)
    if pk_db > -1.45:
        x = x * (10.0 ** (-1.5 / 20.0) / pk)
        pk_db = -1.5
    sf.write(dst, x, 48000, subtype="PCM_24")
    md5 = hashlib.md5(open(dst, "rb").read()).hexdigest()[:12]
    dur = len(x) / 48000.0
    provenance["masters"].append({
        "ue_name": asset_name,
        "ue_path": f"/Game/Monsters/SupportBeamBrute/Audio/{asset_name}.{asset_name}",
        "wav_path": dst,
        "source_audition": src,
        "dur_s": round(dur, 2),
        "pk_db": round(pk_db, 2),
        "md5": md5,
        "selection_note": note,
        "recipe": recipe,
    })
    print(f"MASTER OK: {asset_name:28s} dur={dur:4.2f}s pk={pk_db:5.2f}dB md5={md5}")

prov_path = os.path.join(FINAL_DIR, "provenance_v3.json")
with open(prov_path, "w", encoding="utf-8") as f:
    json.dump(provenance, f, indent=2, ensure_ascii=False)
print(f"ALL {len(SELECTED)} MASTERS READY -> {prov_path}")
