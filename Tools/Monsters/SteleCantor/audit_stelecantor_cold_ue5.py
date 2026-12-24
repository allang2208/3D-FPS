"""Headless -NullRHI Cold-Start Audit for 「千唇聆渊者 (ASteleCantorLord)」.
Verifies 100% of formal /Game/Monsters/SteleCantor/ assets, 3-LOD skeletal mesh, 18-body Powered Ragdoll V3
PhysicsAsset, 16 60fps animations, approved DNW2 DA_SC_AbyssFlow Slot 0 & Slot 1, M_SC_AbyssFluid, and CDO!"""
from __future__ import annotations

import json
import struct
from pathlib import Path
import unreal as u

ROOT = "/Game/Monsters/SteleCantor"
ERRORS = []


def check(cond: bool, msg: str):
    if not cond:
        ERRORS.append(msg)
        print(f"[AUDIT FAIL] {msg}", flush=True)
    else:
        print(f"[AUDIT OK]   {msg}", flush=True)


def main():
    sk = u.load_asset(f"{ROOT}/SK_SteleCantor")
    check(sk is not None, "SK_SteleCantor loads cleanly")
    if sk:
        sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
        lods = sk_sub.get_lod_count(sk)
        check(lods >= 3, f"SK_SteleCantor has {lods} Non-Nanite LODs (>= 3)")
        pa = sk.get_editor_property("physics_asset")
        check(pa is not None, "PA_SteleCantor attached to SK_SteleCantor")
        if pa:
            report = u.DNWaterSurface.nun_audit_lo_ds(sk)
            print(f"[AUDIT NUN_LOD_REPORT] {report}", flush=True)
            head = report.split("|")[0].split()
            bodies, joints = int(head[0]), int(head[1])
            check(bodies >= 18 and joints >= 18, f"Powered Ragdoll V3 PhysicsAsset has {bodies} bodies & {joints} constraints (>= 18)")

    for mat_name in ("M_SteleCantor", "M_SC_AbyssFluid"):
        m = u.load_asset(f"{ROOT}/Materials/{mat_name}")
        check(m is not None, f"Material {mat_name} loads cleanly")

    clips = [
        ("A_SC_Idle_Closed", 3.20),
        ("A_SC_Walk", 1.50),
        ("A_SC_Chase", 0.95),
        ("A_SC_HitReact", 0.65),
        ("A_SC_Stun_Loop", 2.40),
        ("A_SC_Knockdown", 1.35),
        ("A_SC_GetUp", 2.40),
        ("A_SC_Death", 2.40),
        ("A_SC_Attack_WideSweep_Combo", 2.50),
        ("A_SC_Attack_WideSweep", 1.55),
        ("A_SC_Attack_WideSweep_L", 1.55),
        ("A_SC_Attack_AbyssSpraySweep", 3.50),
        ("A_SC_Pounce_Windup", 0.90),
        ("A_SC_Pounce_Flight", 0.70),
        ("A_SC_Pounce_PinSpray", 3.60),
        ("A_SC_Pounce_Backstep", 1.20),
    ]
    for cname, exp_s in clips:
        a = u.load_asset(f"{ROOT}/Animations/{cname}")
        ok = a is not None and abs(float(a.get_play_length()) - exp_s) < 0.08
        check(ok, f"Anim {cname} loaded ({round(float(a.get_play_length()), 3) if a else -1}s vs {exp_s}s)")

    water = u.load_asset(f"{ROOT}/Water/DA_SC_AbyssFlow")
    check(water is not None and isinstance(water, u.DNWaterData), "DA_SC_AbyssFlow (UDNWaterData) loads cleanly")
    uasset_fp = Path(r"D:\FPS3D\FPSGAME\Content\Monsters\SteleCantor\Water\DA_SC_AbyssFlow.uasset")
    check(uasset_fp.exists() and uasset_fp.stat().st_size > 30_000_000, f"DA_SC_AbyssFlow.uasset size valid ({uasset_fp.stat().st_size // 1024 if uasset_fp.exists() else 0} KB)")
    raw = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SteleCantor\FluidVFX_V1\SC_AbyssFlow_DNW2.bin").read_bytes()
    counts = struct.unpack_from("<10I", raw, 4)
    check(raw[:4] == b"DNW2" and counts[0] == 217 and counts[1] == 211, f"SC_AbyssFlow_DNW2.bin 60Hz slots valid: Slot0(PinSpray)={counts[0]}f, Slot1(WideSpray)={counts[1]}f")
    idx_base = 0
    for s_idx in (0, 1):
        nf = counts[s_idx]
        offs = struct.unpack_from(f"<{nf}I", raw, 44 + idx_base * 4)
        idx_base += nf
        frozen = 0
        active = 0
        max_vel = 0
        for fi, off in enumerate(offs):
            nv, nq = struct.unpack_from("<II", raw, off)
            if nv > 0:
                active += 1
                pts = struct.unpack_from(f"<{nv * 10}h", raw, off + 8)
                same = sum(1 for j in range(nv) if pts[j * 10 : j * 10 + 3] == pts[j * 10 + 4 : j * 10 + 7])
                mv = max(pts[j * 10 + 9] for j in range(nv))
                max_vel = max(max_vel, mv)
                if fi + 1 < nf and same == nv:
                    frozen += 1
        check(active > 100 and frozen == 0 and max_vel >= 100, f"Slot {s_idx} 60Hz sub-frame interp: active={active}, frozen_A_eq_B={frozen}, max_vel_u8={max_vel}")

    cdo = u.get_default_object(u.SteleCantorLord)
    check(cdo is not None, "ASteleCantorLord CDO resolves cleanly")
    if cdo:
        check(abs(float(cdo.get_editor_property("pounce_cooldown_seconds")) - 20.0) < 0.01, "Pounce CD == 20.0s")
        check(abs(float(cdo.get_editor_property("wide_spray_cooldown_seconds")) - 8.0) < 0.01, "WideSpray CD == 8.0s")

    out = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SteleCantor\Rig_V1_20261223\Receipts\ue5_cold_audit.json")
    out.write_text(json.dumps({"errors": ERRORS, "error_count": len(ERRORS)}, indent=2), encoding="utf-8")
    print(f"STELECANTOR_COLD_AUDIT_DONE errors={len(ERRORS)}", flush=True)
    if ERRORS:
        raise RuntimeError(f"Cold audit failed with {len(ERRORS)} errors: {ERRORS}")


if __name__ == "__main__":
    main()
