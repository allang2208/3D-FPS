"""Unified Isolated-Stage Patcher, 6-Outpost Rain-Occlusion Verifier, FishingCabin Town Lighting Upgrade,
D3D12 SM6 Day/Night Lighting QA & Multi-Branch Atomic Publisher (`FishingCabin-R70`).

Covers ALL pending R70 deliverables in ONE atomic release:
  1. Preserves already-verified R70 4K natural cloth bedding & hearth kilim rug assets in FishingCabin Stage.
  2. Patches exact watertight roof / gable / veranda / porch / canopy KBoxElem colliders + solid two-sided
     Distance Field settings across ALL 9 leaking outpost StaticMeshes (5 branches):
       - FishingCabin : SM_FC_FishingCabin, SM_FC_FishingCabin_Wild (Interior 0%->100%, Veranda 0%->100%)
       - WitchHut     : SM_WitchHut_Cottage_R5 (Front Porch 11%->100%)
       - HunterLodge  : SM_HL_LodgeCabin, SM_HL_LodgeCabin_Wild (South Porch 11%->100%),
                        SM_HL_SmokehouseShed, SM_HL_SmokehouseShed_Wild (0%->100%),
                        SM_HL_SupplyCanopy (0%->100%)
       - LumberMill   : SM_LM_Bunkhouse (Front Porch Awning 78%->100%)
       - Quarry/Mine  : SM_QRY_WorkerShelter (Front Porch Awning 78%->100%, shared with IronMine!)
  3. Upgrades L_ForestFishingCabin.umap to 100% 1:1 approved Town/Village lighting (`ue5-lighting-workflow`):
       - All 6 FC_Light_* configured with exact Town IES profiles (IES_PendantCone / IES_SconceWash /
         IES_LanternCage), k=6.5..8.0 natural steep falloff, 3100K/3250K/GlowTint, FishingCamp.Light.* tags
       - FC_VFX_HearthFire tagged VillageShop.HearthFire (indoor smoke suppression + 24.5m cull)
       - FC_VFX_ChimneySmoke tagged VillageShop.FlueSmoke (live wind/rain + 65m cull)
       - FC_InteriorDaylight (ABuildingDaylight) added matching approved Town interior exposure curve
  4. Runs 100% OBB vertical + 25-deg wind-slanted rain raycast & headroom verification on all 6 outposts,
     plus live World ECC_Visibility shelter traces inside FishingCabin!
  5. Captures 4-panel D3D12 SM6 Lighting QA sheet using ONLY real authored Town lights (0 fake fill lights!).
  6. Atomically publishes all 5 modified branches with full Before/ backup, published.json & rollback script.

Usage:
  1. python patch_outpost_roofs_and_fc_lighting_r70.py --prepare-branches
  2. UnrealEditor-Cmd.exe "<Stage>/FPSGAME.uproject" -RenderOffscreen -AllowCommandletRendering -d3d12 -sm6
       -nosound -unattended -nop4 -nosplash -run=pythonscript -script="<this_script>"
  3. python patch_outpost_roofs_and_fc_lighting_r70.py --stitch
  4. python patch_outpost_roofs_and_fc_lighting_r70.py --publish
"""
from __future__ import annotations

import datetime
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT = Path("D:/FPS3D/FPSGAME")
FORMAL_CONTENT = Path("F:/FPSGAMEData/Content")
BATCH = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/FishingCabin-R70")
STAGE = BATCH / "Stage"
BEFORE = BATCH / "Before"
REVIEWS_LIGHT = Path("F:/FPSGAMEData/ArtReviews/FishingCabin/R70_LightingAndRain_InGame")
ART_DIR = Path("C:/Users/allan/.gemini/antigravity/brain/28fe8c03-20eb-4f09-83fd-6d3856470114")
R63_SITE = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/FishingCabin-R63/fishing_cabin_site_r63.json")

VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
FC_ROOT = "/Game/ForestPathStudy/VillageRegion/FishingCabin"
FC_MAP = f"{FC_ROOT}/L_ForestFishingCabin"

ALL_WRITABLE_BRANCHES = [
    "ForestPathStudy/VillageRegion/FishingCabin",
    "ForestPathStudy/VillageRegion/HunterLodge/Arch",
    "ForestPathStudy/VillageRegion/LumberMill/Arch",
    "ForestPathStudy/VillageRegion/Quarry/Arch",
    "WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR5/Arch",
]

EXTRA_BRANCHES = ALL_WRITABLE_BRANCHES[1:]


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def is_reparse_point(p: Path) -> bool:
    return p.exists() and bool(os.lstat(p).st_file_attributes & 0x400)


def remove_junction_or_tree(p: Path):
    if not p.exists() and not p.is_symlink():
        return
    if is_reparse_point(p) or p.is_symlink():
        subprocess.run(["cmd", "/c", "rmdir", str(p)], check=True)
    elif p.is_dir():
        shutil.rmtree(p)
    else:
        p.unlink()


def make_junction(dst: Path, target: Path):
    if dst.exists() or dst.is_symlink():
        remove_junction_or_tree(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cmd", "/c", "mklink", "/J", str(dst), str(target)], check=True, stdout=subprocess.DEVNULL)


def check_no_editor():
    res = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         "Get-Process -Name UnrealEditor -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id"],
        capture_output=True, text=True, check=False,
    )
    if res.stdout.strip():
        raise RuntimeError(f"UnrealEditor.exe is running (PIDs: {res.stdout.strip()}); close it before publish!")


def _mirror_writable_branch_preserve(stage_content: Path, formal_content: Path, rel_branch: str):
    """Materialize rel_branch as real writable files while preserving ALL other real dirs & junctions!"""
    parts = Path(rel_branch).parts
    cur_s, cur_f = stage_content, formal_content
    for i, part in enumerate(parts):
        if is_reparse_point(cur_s):
            remove_junction_or_tree(cur_s)
        cur_s.mkdir(parents=True, exist_ok=True)
        if cur_f.is_dir():
            for entry in cur_f.iterdir():
                if entry.name == part:
                    continue
                dst = cur_s / entry.name
                if dst.exists() or dst.is_symlink():
                    continue
                if entry.is_dir():
                    make_junction(dst, entry)
                else:
                    shutil.copy2(entry, dst)
        nxt_s, nxt_f = cur_s / part, cur_f / part
        if i == len(parts) - 1:
            if nxt_s.exists() or nxt_s.is_symlink():
                if is_reparse_point(nxt_s):
                    remove_junction_or_tree(nxt_s)
                else:
                    # Already materialized real directory -> keep existing!
                    return
            if nxt_f.is_dir():
                shutil.copytree(nxt_f, nxt_s)
            else:
                nxt_s.mkdir(parents=True, exist_ok=True)
        else:
            cur_s, cur_f = nxt_s, nxt_f


def prepare_branches():
    sc, pc = STAGE / "Content", FORMAL_CONTENT
    if not (sc / "ForestPathStudy/VillageRegion/FishingCabin").is_dir() or is_reparse_point(sc / "ForestPathStudy/VillageRegion/FishingCabin"):
        raise RuntimeError("Existing FishingCabin R70 Stage branch is missing or invalid!")
    for br in EXTRA_BRANCHES:
        _mirror_writable_branch_preserve(sc, pc, br)
        chk = sc / br
        if is_reparse_point(chk) or not chk.is_dir():
            raise RuntimeError(f"SAFETY ABORT: Stage writable branch invalid: {chk}")
        print(f"[STAGE-BRANCH-READY] {br} ({len(list(chk.glob('*.uasset')))} uassets)", flush=True)
    # Sanity-check our verified R70 cloth uassets are still present in FishingCabin!
    r70_chk = sc / "ForestPathStudy/VillageRegion/FishingCabin/Materials/MI_FC_IntSet06_BunkBedding_4K.uasset"
    if not r70_chk.is_file():
        raise RuntimeError(f"R70 cloth asset missing in Stage: {r70_chk}")
    print("R70_EXTRA_BRANCHES_READY", flush=True)


def run_ue_patch_and_qa():
    import unreal as u

    lib = u.EditorAssetLibrary
    save_utils = u.EditorLoadingAndSavingUtils
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    BOX_SHAPE = getattr(u, "ScriptCollisionShapeType", u.ScriptingCollisionShapeType).BOX

    def require(addr: str):
        obj = u.load_asset(addr)
        if not obj:
            raise RuntimeError(f"Missing required asset: {addr}")
        return obj

    def save_asset(asset):
        if not lib.save_loaded_asset(asset, False):
            raise RuntimeError(f"Save failed: {asset.get_path_name()}")
        return asset

    # -------------------------------------------------------------------------
    # HELPER: Exact OBB raycast & sloped box builder (verifies rotation sign mathematically!)
    # -------------------------------------------------------------------------
    def make_sloped_box_x(x_a: float, z_a: float, x_b: float, z_b: float, y_center: float, y_len: float, thick: float):
        """Build a KBoxElem spec sloping linearly from (x_a, z_a) to (x_b, z_b) along X, spanning Y."""
        cx = 0.5 * (x_a + x_b)
        cz = 0.5 * (z_a + z_b)
        dx = x_b - x_a
        dz = z_b - z_a
        span_len = math.hypot(dx, dz) + 14.0  # +7 cm overlap at both ends -> zero seam gap!
        # In UE left-handed coords, Rotator(roll=0, pitch=P, yaw=0) maps local +X -> (cos P, 0, sin P)!
        # So pitch = +atan2(dz, dx) aligns local +X from (x_a, z_a) to (x_b, z_b)!
        pitch_deg = math.degrees(math.atan2(dz, dx))
        # Verify direction with actual unreal.Transform so sign can NEVER be wrong!
        t = u.Transform(u.Vector(cx, y_center, cz), u.Rotator(roll=0.0, pitch=pitch_deg, yaw=0.0), u.Vector(1, 1, 1))
        pt_b = t.transform_location(u.Vector(0.5 * math.hypot(dx, dz), 0.0, 0.0))
        if abs(pt_b.z - z_b) > 2.0:
            pitch_deg = -pitch_deg
            t2 = u.Transform(u.Vector(cx, y_center, cz), u.Rotator(roll=0.0, pitch=pitch_deg, yaw=0.0), u.Vector(1, 1, 1))
            pt_b2 = t2.transform_location(u.Vector(0.5 * math.hypot(dx, dz), 0.0, 0.0))
            if abs(pt_b2.z - z_b) > 2.0:
                raise RuntimeError(f"Sloped X box math mismatch: target z_b={z_b}, got {pt_b.z} / {pt_b2.z}")
        return {"c": [cx, y_center, cz], "s": [span_len, y_len, thick], "r": [pitch_deg, 0.0, 0.0]}

    def make_sloped_box_y(y_a: float, z_a: float, y_b: float, z_b: float, x_center: float, x_len: float, thick: float):
        """Build a KBoxElem spec sloping linearly from (y_a, z_a) to (y_b, z_b) along Y, spanning X."""
        cy = 0.5 * (y_a + y_b)
        cz = 0.5 * (z_a + z_b)
        dy = y_b - y_a
        dz = z_b - z_a
        span_len = math.hypot(dy, dz) + 14.0
        roll_deg = math.degrees(math.atan2(dz, dy))
        t = u.Transform(u.Vector(x_center, cy, cz), u.Rotator(roll=roll_deg, pitch=0.0, yaw=0.0), u.Vector(1, 1, 1))
        pt_b = t.transform_location(u.Vector(0.0, 0.5 * math.hypot(dy, dz), 0.0))
        if abs(pt_b.z - z_b) > 2.0:
            roll_deg = -roll_deg
            t2 = u.Transform(u.Vector(x_center, cy, cz), u.Rotator(roll=roll_deg, pitch=0.0, yaw=0.0), u.Vector(1, 1, 1))
            pt_b2 = t2.transform_location(u.Vector(0.0, 0.5 * math.hypot(dy, dz), 0.0))
            if abs(pt_b2.z - z_b) > 2.0:
                raise RuntimeError(f"Sloped Y box math mismatch: target z_b={z_b}, got {pt_b.z} / {pt_b2.z}")
        return {"c": [x_center, cy, cz], "s": [x_len, span_len, thick], "r": [0.0, 0.0, roll_deg]}

    def ray_hits_obb(ray_origin, ray_dir, box_c, box_s, box_r_pyr):
        r = u.Rotator(roll=float(box_r_pyr[2]), pitch=float(box_r_pyr[0]), yaw=float(box_r_pyr[1]))
        t = u.Transform(u.Vector(*box_c), r, u.Vector(1, 1, 1))
        o_l = t.inverse_transform_location(u.Vector(*ray_origin))
        d_l = t.inverse_transform_direction(u.Vector(*ray_dir))
        hx, hy, hz = box_s[0] * 0.5, box_s[1] * 0.5, box_s[2] * 0.5
        tmin, tmax = 0.0, 1e9
        for o, d, h in ((o_l.x, d_l.x, hx), (o_l.y, d_l.y, hy), (o_l.z, d_l.z, hz)):
            if abs(d) < 1e-8:
                if o < -h or o > h:
                    return None
            else:
                t1 = (-h - o) / d
                t2 = (h - o) / d
                if t1 > t2:
                    t1, t2 = t2, t1
                tmin = max(tmin, t1)
                tmax = min(tmax, t2)
                if tmin > tmax:
                    return None
        return tmin if tmin >= 0.0 else None

    def patch_mesh_roof_and_df(asset_path: str, extra_boxes: list[dict], df_two_sided: bool = False, df_scale: float | None = None):
        """Append roof/porch/canopy KBoxElems cleanly (idempotent by near-center dedup!), bake via GeometryScript, and upgrade DF."""
        sm = require(asset_path)
        sm.modify()
        bs = sm.get_editor_property("body_setup")
        agg = bs.get_editor_property("agg_geom")
        existing = []
        for b in agg.get_editor_property("box_elems"):
            c = b.get_editor_property("center")
            r = b.get_editor_property("rotation")
            existing.append({
                "c": [float(c.x), float(c.y), float(c.z)],
                "s": [float(b.get_editor_property("x")), float(b.get_editor_property("y")), float(b.get_editor_property("z"))],
                "r": [float(r.pitch), float(r.yaw), float(r.roll)],
            })
        before_cnt = len(existing)
        added = 0
        for nb in extra_boxes:
            dup = False
            for eb in existing:
                if (
                    abs(eb["c"][0] - nb["c"][0]) < 8.0
                    and abs(eb["c"][1] - nb["c"][1]) < 8.0
                    and abs(eb["c"][2] - nb["c"][2]) < 8.0
                    and abs(eb["s"][0] - nb["s"][0]) < 20.0
                    and abs(eb["s"][1] - nb["s"][1]) < 20.0
                ):
                    dup = True
                    break
            if not dup:
                existing.append(nb)
                added += 1

        # Bake via GeometryScript_Collision (proven UE 5.8 persistence!)
        mesh_sub.remove_collisions(sm)
        mesh_sub.add_simple_collisions(sm, BOX_SHAPE)
        bs = sm.get_editor_property("body_setup")
        agg = bs.get_editor_property("agg_geom")
        new_elems = []
        for bx in existing:
            el = u.KBoxElem()
            el.set_editor_property("center", u.Vector(float(bx["c"][0]), float(bx["c"][1]), float(bx["c"][2])))
            el.set_editor_property("rotation", u.Rotator(roll=float(bx["r"][2]), pitch=float(bx["r"][0]), yaw=float(bx["r"][1])))
            el.set_editor_property("x", float(bx["s"][0]))
            el.set_editor_property("y", float(bx["s"][1]))
            el.set_editor_property("z", float(bx["s"][2]))
            new_elems.append(el)
        agg.set_editor_property("box_elems", new_elems)
        bs.set_editor_property("agg_geom", agg)
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        sm.set_editor_property("body_setup", bs)
        cooked = u.GeometryScript_Collision.get_simple_collision_from_static_mesh(sm)
        u.GeometryScript_Collision.set_simple_collision_of_static_mesh(
            cooked, sm, u.GeometryScriptSetSimpleCollisionOptions()
        )
        bs = sm.get_editor_property("body_setup")
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        sm.set_editor_property("body_setup", bs)

        # Upgrade Mesh Distance Field for thin slate roofs so UDW GPU Distance Field rain collision is 100% solid!
        df_updated = False
        if df_two_sided or df_scale is not None:
            try:
                lod0 = mesh_sub.get_lod_build_settings(sm, 0)
                if df_two_sided:
                    lod0.set_editor_property("generate_distance_field_as_if_two_sided", True)
                if df_scale is not None:
                    cur_s = float(lod0.get_editor_property("distance_field_resolution_scale"))
                    if cur_s < df_scale:
                        lod0.set_editor_property("distance_field_resolution_scale", float(df_scale))
                mesh_sub.set_lod_build_settings(sm, 0, lod0)
                df_updated = True
            except Exception as e:
                u.log_warning(f"[DF-WARN] {asset_path}: {e}")

        save_asset(sm)

        # Reload readback of final KBoxElems
        final_boxes = []
        for b in sm.get_editor_property("body_setup").get_editor_property("agg_geom").get_editor_property("box_elems"):
            c = b.get_editor_property("center")
            r = b.get_editor_property("rotation")
            final_boxes.append({
                "c": [round(float(c.x), 2), round(float(c.y), 2), round(float(c.z), 2)],
                "s": [round(float(b.get_editor_property("x")), 2), round(float(b.get_editor_property("y")), 2), round(float(b.get_editor_property("z")), 2)],
                "r": [round(float(r.pitch), 2), round(float(r.yaw), 2), round(float(r.roll), 2)],
            })
        u.log(f"[ROOF-PATCH] {sm.get_name():30s} | boxes {before_cnt} -> {len(final_boxes)} (+{added}) | df_updated={df_updated}")
        return final_boxes

    # -------------------------------------------------------------------------
    # 1. PATCH ALL 9 LEAKING OUTPOST STATIC MESHES (EXACT SLOPED KBoxElems + DF!)
    # -------------------------------------------------------------------------
    fc_extra = [
        # Main cabin West & East pitched slate roof slopes (ridge X=0,Z=554 -> eaves X=±336,Z=269, thick 26cm, Y in [-422..+422])
        make_sloped_box_x(-336.0, 272.0, 4.0, 558.0, 0.0, 844.0, 26.0),
        make_sloped_box_x(-4.0, 558.0, 336.0, 272.0, 0.0, 844.0, 26.0),
        # North & South triangular gable upper wind-rain seals (Y = ±360, Z = 308..532)
        {"c": [0.0, -360.0, 368.0], "s": [410.0, 28.0, 120.0], "r": [0.0, 0.0, 0.0]},
        {"c": [0.0,  360.0, 368.0], "s": [410.0, 28.0, 120.0], "r": [0.0, 0.0, 0.0]},
        {"c": [0.0, -360.0, 476.0], "s": [210.0, 28.0, 110.0], "r": [0.0, 0.0, 0.0]},
        {"c": [0.0,  360.0, 476.0], "s": [210.0, 28.0, 110.0], "r": [0.0, 0.0, 0.0]},
        # Lakeside veranda sloped roof (X=266,Z=340 -> X=534,Z=254, thick 24cm, clear above Z=254 header!)
        make_sloped_box_x(266.0, 342.0, 534.0, 256.0, 0.0, 824.0, 24.0),
    ]
    wh_extra = [
        # Front porch sloped roof (Y=326,Z=362 -> Y=556,Z=278, X in [-346..+346], clear above Porch_Beam Z=274!)
        make_sloped_box_y(324.0, 366.0, 558.0, 280.0, 0.0, 692.0, 26.0),
    ]
    hl_cabin_extra = [
        # South porch sloped roof (X=-560,Z=248 -> X=-302,Z=330, Y in [-369..+369], clear above Z=242 eave!)
        make_sloped_box_x(-560.0, 252.0, -300.0, 334.0, 0.0, 738.0, 24.0),
    ]
    hl_smoke_extra = [
        # Lean-to butcher/smokehouse sloped roof (X=-178,Z=290 -> X=+168,Z=234, Y in [-230..+232], clear above Z=232 front beam!)
        make_sloped_box_x(-178.0, 294.0, 168.0, 238.0, 1.0, 462.0, 22.0),
    ]
    hl_canopy_extra = [
        # Supply dispatch canopy sloped roof (X=-126,Z=260 -> X=+130,Z=218, Y in [-166..+166], clear above Z=215 front beam!)
        make_sloped_box_x(-126.0, 264.0, 130.0, 220.0, 0.0, 332.0, 20.0),
    ]
    lm_bunk_extra = [
        # Front entry porch awning BH_PRoof (hy=420, Y in [414..562], Z: 284->258, clear above Z=248 header!)
        make_sloped_box_y(414.0, 284.0, 562.0, 258.0, 0.0, 304.0, 18.0),
    ]
    qry_shelter_extra = [
        # Front entry porch awning WS_PRoof (hy=390, Y in [388..536], Z: 284->258, clear above Z=248 header! Fixes BOTH Quarry & IronMine!)
        make_sloped_box_y(388.0, 284.0, 536.0, 258.0, 0.0, 306.0, 20.0),
    ]

    PATCH_SPECS = [
        ("FC_Cabin",           f"{FC_ROOT}/Meshes/SM_FC_FishingCabin",                                                fc_extra,         True,  2.0, [
            ("Interior", (-240, 240), (-330, 330), 120.0, 240.0),
            ("Veranda",  (295, 465),  (-330, 330), 120.0, 240.0),
        ]),
        ("FC_Cabin_Wild",      f"{FC_ROOT}/Meshes/SM_FC_FishingCabin_Wild",                                           fc_extra,         True,  2.0, [
            ("Interior", (-240, 240), (-330, 330), 120.0, 240.0),
            ("Veranda",  (295, 465),  (-330, 330), 120.0, 240.0),
        ]),
        ("WH_Cottage",         "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR5/Arch/SM_WitchHut_Cottage_R5", wh_extra, False, None, [
            ("Interior",   (-360, 360), (-290, 290), 120.0, 240.0),
            ("FrontPorch", (-280, 280), (355, 505),  120.0, 240.0),
        ]),
        ("HL_LodgeCabin",      "/Game/ForestPathStudy/VillageRegion/HunterLodge/Arch/SM_HL_LodgeCabin",               hl_cabin_extra,   False, None, [
            ("Interior",   (-280, 280), (-410, 410), 120.0, 240.0),
            ("SouthPorch", (-495, -330), (-300, 300), 120.0, 235.0),
        ]),
        ("HL_LodgeCabin_Wild", "/Game/ForestPathStudy/VillageRegion/HunterLodge/Arch/SM_HL_LodgeCabin_Wild",          hl_cabin_extra,   False, None, [
            ("Interior",   (-280, 280), (-410, 410), 120.0, 240.0),
            ("SouthPorch", (-495, -330), (-300, 300), 120.0, 235.0),
        ]),
        ("HL_Smokehouse",      "/Game/ForestPathStudy/VillageRegion/HunterLodge/Arch/SM_HL_SmokehouseShed",           hl_smoke_extra,   True,  1.5, [
            ("UnderRoof",  (-120, 115), (-185, 185), 100.0, 210.0),
        ]),
        ("HL_Smokehouse_Wild", "/Game/ForestPathStudy/VillageRegion/HunterLodge/Arch/SM_HL_SmokehouseShed_Wild",      hl_smoke_extra,   True,  1.5, [
            ("UnderRoof",  (-120, 115), (-185, 185), 100.0, 210.0),
        ]),
        ("HL_SupplyCanopy",    "/Game/ForestPathStudy/VillageRegion/HunterLodge/Arch/SM_HL_SupplyCanopy",             hl_canopy_extra,  True,  1.5, [
            ("UnderCanopy", (-85, 85),  (-125, 125), 100.0, 200.0),
        ]),
        ("LM_Bunkhouse",       "/Game/ForestPathStudy/VillageRegion/LumberMill/Arch/SM_LM_Bunkhouse",                 lm_bunk_extra,    False, None, [
            ("Interior_2F", (-310, 310), (-370, 370), 380.0, 500.0),
            ("FrontPorch",  (-110, 110), (430, 515),  120.0, 240.0),
        ]),
        ("QRY_WorkerShelter",  "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_WorkerShelter",                qry_shelter_extra, False, None, [
            ("Interior_2F", (-300, 300), (-340, 340), 380.0, 500.0),
            ("FrontPorch",  (-110, 110), (400, 485),  120.0, 240.0),
        ]),
    ]

    roof_audit = {}
    all_roofs_100 = True
    for label, asset_path, extra_b, df_ts, df_sc, regions in PATCH_SPECS:
        final_boxes = patch_mesh_roof_and_df(asset_path, extra_b, df_two_sided=df_ts, df_scale=df_sc)
        reg_res = {}
        for rname, (x0, x1), (y0, y1), z0, min_headroom_z in regions:
            total, hits, slanted_total, slanted_hits = 0, 0, 0, 0
            min_hit_z = 9999.0
            for ix in range(9):
                x = x0 + (x1 - x0) * (ix / 8.0)
                for iy in range(9):
                    y = y0 + (y1 - y0) * (iy / 8.0)
                    total += 1
                    best_t = None
                    for bx in final_boxes:
                        th = ray_hits_obb((x, y, z0), (0.0, 0.0, 1.0), bx["c"], bx["s"], bx["r"])
                        if th is not None and th > 5.0:
                            if best_t is None or th < best_t:
                                best_t = th
                    if best_t is not None:
                        hits += 1
                        min_hit_z = min(min_hit_z, z0 + best_t)
                    # For enclosed Cabin Interior, also verify 25-deg wind-slanted rain from all 4 cardinal directions!
                    if label.startswith("FC_Cabin") and rname == "Interior" and ix in (1, 4, 7) and iy in (1, 4, 7):
                        for d_vec in ((0.4226, 0.0, 0.9063), (-0.4226, 0.0, 0.9063), (0.0, 0.4226, 0.9063), (0.0, -0.4226, 0.9063)):
                            slanted_total += 1
                            if any(
                                (ray_hits_obb((x, y, 160.0), d_vec, bx["c"], bx["s"], bx["r"]) or -1.0) > 5.0
                                for bx in final_boxes
                            ):
                                slanted_hits += 1
            pct = round(100.0 * hits / max(1, total), 1)
            headroom_ok = (min_hit_z >= min_headroom_z)
            if pct < 100.0 or not headroom_ok or (slanted_total > 0 and slanted_hits < slanted_total):
                all_roofs_100 = False
            reg_res[rname] = {
                "vertical_pct": pct,
                "vertical_hits": f"{hits}/{total}",
                "min_roof_hit_z_cm": round(min_hit_z, 1),
                "headroom_ok": headroom_ok,
                "slanted_25deg_hits": f"{slanted_hits}/{slanted_total}" if slanted_total > 0 else "n/a",
            }
        roof_audit[label] = {"boxes": len(final_boxes), "df_two_sided": df_ts, "df_scale": df_sc, "regions": reg_res}
        u.log(f"[ROOF-VERIFY] {label:20s} -> {reg_res}")

    if not all_roofs_100:
        raise RuntimeError(f"ROOF RAIN-OCCLUSION GATE FAILED! audit={json.dumps(roof_audit, indent=2)}")

    # -------------------------------------------------------------------------
    # 1B. AUDIT & REPAIR MATERIAL SLOT BINDINGS ON SM_FC_FishingCabin & _Wild BY EXACT SLOT NAME!
    #     Fixes pre-existing slot mismatch where Slot1 (InteriorOak) was ChimneyStone & Slot9 (VerandaWood) was Emissive LampWick!
    # -------------------------------------------------------------------------
    mat_slot_fixes = {}
    for mpath in (f"{FC_ROOT}/Meshes/SM_FC_FishingCabin", f"{FC_ROOT}/Meshes/SM_FC_FishingCabin_Wild"):
        sm = require(mpath)
        sm.modify()
        repaired = []
        static_mats = sm.get_editor_property("static_materials")
        for idx in range(len(static_mats)):
            slot_nm = str(static_mats[idx].get_editor_property("material_slot_name"))
            if slot_nm == "Mat_FC_LanternGlow":
                target = require("/Game/WorldGeneration/TemperateHills/ShopLighting/MI_StaffLampWick")
            else:
                target = require(f"{FC_ROOT}/Materials/{slot_nm}")
            cur_mi = static_mats[idx].get_editor_property("material_interface")
            if cur_mi != target:
                sm.set_material(idx, target)
                repaired.append(f"slot[{idx}] {slot_nm}: {(cur_mi.get_name() if cur_mi else 'None')} -> {target.get_name()}")
        if repaired:
            save_asset(sm)
            u.log(f"[FC-MAT-FIX] {sm.get_name()} repaired {len(repaired)} slots: {repaired}")
        mat_slot_fixes[sm.get_name()] = repaired

    # -------------------------------------------------------------------------
    # 2. UPGRADE L_ForestFishingCabin.umap TO 100% APPROVED TOWN/VILLAGE LIGHTING!
    # -------------------------------------------------------------------------
    fc_world = save_utils.load_map(FC_MAP)
    if not fc_world:
        raise RuntimeError(f"Failed loading {FC_MAP}")

    ies_pendant = require("/Game/WorldGeneration/TemperateHills/ShopLighting/IES/IES_PendantCone")
    ies_sconce = require("/Game/WorldGeneration/TemperateHills/ShopLighting/IES/IES_SconceWash")
    ies_lantern = require("/Game/WorldGeneration/TemperateHills/ShopLighting/IES/IES_LanternCage")

    compound = next((a for a in actors_sub.get_all_level_actors() if a.get_actor_label() == "FishingCabin_Compound"), None)
    if not compound:
        raise RuntimeError("Missing FishingCabin_Compound in L_ForestFishingCabin!")

    def _set_tags(comp, want_tags: list[str]):
        cur = [str(t) for t in comp.component_tags]
        # Remove obsolete calibration tags if any, keep FishingCamp.Restored/Wild etc.
        for t in want_tags:
            if t not in cur:
                cur.append(t)
        comp.set_editor_property("component_tags", [u.Name(t) for t in cur])

    def _cfg_common(lc, intensity: float, radius: float, falloff: float, inv_exp: float,
                    src_r: float, soft_src_r: float, spec: float, max_draw: float, fade: float):
        lc.modify()
        lc.set_editor_property("use_inverse_squared_falloff", False)
        lc.set_editor_property("intensity_units", u.LightUnits.UNITLESS)
        lc.set_editor_property("light_falloff_exponent", float(falloff))
        lc.set_editor_property("inverse_exposure_blend", float(inv_exp))
        lc.set_editor_property("attenuation_radius", float(radius))
        lc.set_editor_property("source_radius", float(src_r))
        lc.set_editor_property("soft_source_radius", float(soft_src_r))
        lc.set_editor_property("source_length", 0.0)
        lc.set_editor_property("specular_scale", float(spec))
        lc.set_editor_property("intensity", float(intensity))
        lc.set_editor_property("cast_shadows", False)
        lc.set_editor_property("cast_volumetric_shadow", False)
        lc.set_editor_property("volumetric_scattering_intensity", 0.0)
        lc.set_editor_property("max_draw_distance", float(max_draw))
        lc.set_editor_property("max_distance_fade_range", float(fade))

    GLOW_TINT = u.Color(r=255, g=214, b=158, a=255)   # exact UVillageInteriorLighting::GlowTint() (1.0, 0.84, 0.62)
    HEARTH_COL = u.Color(r=255, g=143, b=61, a=255)   # exact warm firebox ember (1.0, 0.56, 0.24)
    WHITE_COL = u.Color(r=255, g=255, b=255, a=255)

    lights_updated = {}
    for lc in compound.get_components_by_class(u.PointLightComponent):
        nm = lc.get_name()
        if "Hearth" in nm:
            _cfg_common(lc, 3.55, 760.0, 8.0, 0.76, 20.0, 36.0, 0.22, 2500.0, 500.0)
            lc.set_editor_property("use_temperature", False)
            lc.set_editor_property("light_color", HEARTH_COL)
            lc.set_editor_property("ies_texture", None)
            _set_tags(lc, ["FishingCamp.Restored", "FishingCamp.Light.Hearth", "VillageInterior.AuthoredSoft", "VillageInterior.NoIES"])
            role = "Firebox (Town Hearth)"
        elif "Interior" in nm:
            _cfg_common(lc, 4.15, 1020.0, 6.5, 0.78, 22.0, 40.0, 0.20, 2600.0, 550.0)
            lc.set_editor_property("use_temperature", False)
            lc.set_editor_property("light_color", GLOW_TINT)
            lc.set_editor_property("ies_texture", ies_pendant)
            lc.set_editor_property("use_ies_brightness", False)
            lc.set_relative_rotation(u.Rotator(roll=0.0, pitch=-90.0, yaw=0.0), False, False)
            _set_tags(lc, ["FishingCamp.Restored", "FishingCamp.Light.Chandelier", "VillageInterior.AuthoredSoft"])
            role = "Interior Pendant (Town Shop + IES_PendantCone)"
        elif "Workbench" in nm:
            _cfg_common(lc, 2.95, 700.0, 7.0, 0.78, 22.0, 40.0, 0.20, 2600.0, 550.0)
            lc.set_editor_property("use_temperature", False)
            lc.set_editor_property("light_color", GLOW_TINT)
            lc.set_editor_property("ies_texture", None)
            _set_tags(lc, ["FishingCamp.Restored", "FishingCamp.Light.DeskLamp", "VillageInterior.AuthoredSoft", "VillageInterior.NoIES"])
            role = "Seated Desk Lamp (Town Fill)"
        elif "Landward" in nm or "Veranda" in nm:
            _cfg_common(lc, 2.65, 1050.0, 7.5, 0.76, 22.0, 40.0, 0.20, 4000.0, 800.0)
            lc.set_editor_property("light_color", WHITE_COL)
            lc.set_editor_property("use_temperature", True)
            lc.set_editor_property("temperature", 3250.0)
            lc.set_editor_property("ies_texture", ies_sconce)
            lc.set_editor_property("use_ies_brightness", False)
            lc.set_relative_rotation(u.Rotator(roll=0.0, pitch=-90.0, yaw=0.0), False, False)
            _set_tags(lc, ["FishingCamp.Restored", "FishingCamp.Light.Porch", "VillageInterior.AuthoredSoft"])
            role = "Exterior Sconce (Town 3250K + IES_SconceWash)"
        else:
            _cfg_common(lc, 2.50, 1680.0, 8.0, 0.76, 28.0, 50.0, 0.12, 6800.0, 1500.0)
            lc.set_editor_property("light_color", WHITE_COL)
            lc.set_editor_property("use_temperature", True)
            lc.set_editor_property("temperature", 3100.0)
            lc.set_editor_property("ies_texture", ies_lantern)
            lc.set_editor_property("use_ies_brightness", False)
            lc.set_relative_rotation(u.Rotator(roll=0.0, pitch=-90.0, yaw=0.0), False, False)
            _set_tags(lc, ["FishingCamp.Restored", "FishingCamp.Light.PierBeacon", "VillageInterior.AuthoredSoft"])
            role = "Exterior Post Beacon (Town 3100K + IES_LanternCage)"
        lights_updated[nm] = {
            "role": role,
            "I": round(float(lc.get_editor_property("intensity")), 2),
            "R": round(float(lc.get_editor_property("attenuation_radius")), 1),
            "k": round(float(lc.get_editor_property("light_falloff_exponent")), 2),
            "ies": lc.get_editor_property("ies_texture").get_name() if lc.get_editor_property("ies_texture") else None,
            "tags": [str(t) for t in lc.component_tags],
        }

    # Ensure both FC_Cabin_Restored & FC_Cabin_Wild have affect_distance_field_lighting = True & clean empty material overrides
    for smc in compound.get_components_by_class(u.StaticMeshComponent):
        if smc.get_name() in ("FC_Cabin_Restored", "FC_Cabin_Wild"):
            smc.modify()
            smc.set_editor_property("affect_distance_field_lighting", True)
            smc.set_editor_property("override_materials", [])

    # Tag Hearth Fire & Chimney Smoke VFX for VillageChimneySmoke (indoor smoke suppression + live wind/rain + cull!)
    vfx_updated = {}
    for nc in compound.get_components_by_class(u.NiagaraComponent):
        nm = nc.get_name()
        nc.modify()
        if "HearthFire" in nm:
            _set_tags(nc, ["FishingCamp.Restored", "VillageShop.HearthFire"])
        elif "ChimneySmoke" in nm:
            _set_tags(nc, ["FishingCamp.Restored", "VillageShop.FlueSmoke"])
        vfx_updated[nm] = [str(t) for t in nc.component_tags]

    # Add / update ABuildingDaylight matching approved Town interior exposure curve (0 cost on dedicated server!)
    daylight_cls = u.load_class(None, "/Script/FPSGAME.BuildingDaylight")
    daylight_act = next((a for a in actors_sub.get_all_level_actors() if a.get_actor_label() == "FC_InteriorDaylight"), None)
    if daylight_act is None:
        daylight_act = actors_sub.spawn_actor_from_class(
            daylight_cls, compound.get_actor_location(), compound.get_actor_rotation()
        )
        daylight_act.set_actor_label("FC_InteriorDaylight")
    else:
        daylight_act.set_actor_location_and_rotation(compound.get_actor_location(), compound.get_actor_rotation(), False, True)
    daylight_act.modify()
    daylight_act.set_editor_property("room_minimum", u.Vector(-262.0, -352.0, 42.0))
    daylight_act.set_editor_property("room_maximum", u.Vector(262.0, 352.0, 330.0))
    daylight_act.set_editor_property("exposure_compensation", 0.55)
    daylight_act.set_editor_property("entrance_transition_cm", 125.0)
    daylight_act.set_editor_property("shadow_contrast", 0.72)
    daylight_act.set_editor_property("highlight_contrast", 0.65)
    daylight_act.set_editor_property("follow_daylight", True)
    daylight_act.set_editor_property("tags", [u.Name("FishingCabin.R1"), u.Name("FishingCamp.Restored")])

    if not save_utils.save_current_level():
        raise RuntimeError(f"Failed saving {FC_MAP}!")
    u.log(f"[FC-LIGHTING-SAVED] {FC_MAP} | lights={len(lights_updated)} | vfx={len(vfx_updated)} | FC_InteriorDaylight=OK")

    # -------------------------------------------------------------------------
    # 3. LIVE WORLD ECC_VISIBILITY SHELTER TRACE + 4-PANEL D3D12 SM6 LIGHTING QA!
    # -------------------------------------------------------------------------
    vw = save_utils.load_map(VILLAGE_MAP)
    if not vw:
        raise RuntimeError(f"Failed loading {VILLAGE_MAP}")
    if not u.EditorLevelUtils.add_level_to_world_with_transform(vw, FC_MAP, u.LevelStreamingAlwaysLoaded, u.Transform()):
        raise RuntimeError("Failed mounting Stage L_ForestFishingCabin!")

    site = json.loads(R63_SITE.read_text(encoding="utf-8"))
    cab_x, cab_y, cab_z = [float(v) for v in site["cabin_origin_cm"]]
    cab_yaw = float(site["cabin_yaw_deg"])

    def cab_world(lx_cm: float, ly_cm: float, lz_cm: float) -> u.Vector:
        r = math.radians(cab_yaw)
        c, s = math.cos(r), math.sin(r)
        return u.Vector(cab_x + lx_cm * c - ly_cm * s, cab_y + lx_cm * s + ly_cm * c, cab_z + lz_cm)

    # Live Engine LineTraceSingle (ECC_Visibility, bTraceComplex=False — EXACT AFPSWeatherManager::UpdateShelter path!)
    live_trace_pts = [
        ("Interior_Center",   (0.0, 0.0, 140.0)),
        ("Interior_Bed",      (-180.0, -230.0, 140.0)),
        ("Interior_Hearth",   (0.0, 220.0, 140.0)),
        ("Interior_Bench",    (190.0, -180.0, 140.0)),
        ("Interior_SW",       (-210.0, 290.0, 140.0)),
        ("Interior_NE",       (210.0, -290.0, 140.0)),
        ("Veranda_Center",    (380.0, 0.0, 140.0)),
        ("Veranda_North",     (380.0, -280.0, 140.0)),
        ("Veranda_South",     (380.0, 280.0, 140.0)),
    ]
    live_shelter = {}
    for pname, (lx, ly, lz) in live_trace_pts:
        p0 = cab_world(lx, ly, lz)
        p1 = u.Vector(p0.x, p0.y, p0.z + 3000.0)
        hit = u.SystemLibrary.line_trace_single(
            vw, p0, p1, u.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], u.DrawDebugTrace.NONE, True
        )
        hit_ok = bool(hit is not None)
        comp_nm = None
        hit_z = None
        if hit_ok:
            res = hit.to_tuple()
            # blocking_hit is index 0, location is index 4, component is index 9
            hit_ok = bool(res[0])
            if hit_ok:
                hit_z = round(float(res[4].z) - cab_z, 1)
                comp_nm = res[9].get_name() if res[9] else None
        live_shelter[pname] = {"blocked": hit_ok, "hit_local_z_cm": hit_z, "hit_comp": comp_nm}
    u.log(f"[LIVE-SHELTER] {live_shelter}")
    if not all(v["blocked"] for v in live_shelter.values()):
        raise RuntimeError(f"LIVE ENGINE ECC_VISIBILITY SHELTER TRACE FAILED: {live_shelter}")

    # 4-Panel D3D12 SM6 QA using ONLY REAL AUTHORED TOWN LIGHTS (ZERO fake qa_fill!)
    u.SystemLibrary.execute_console_command(vw, "r.Nanite 0")
    u.SystemLibrary.execute_console_command(vw, "r.TextureStreaming 0")
    u.SystemLibrary.execute_console_command(vw, "r.Streaming.FullyLoadUsedTextures 1")
    u.SystemLibrary.execute_console_command(vw, "r.ForceLOD 0")
    u.ForestVillageRegion.flush_all_shader_compilation()

    dir_lights = [a for a in actors_sub.get_all_level_actors() if isinstance(a, u.DirectionalLight)]
    sky_lights = [a for a in actors_sub.get_all_level_actors() if isinstance(a, u.SkyLight)]
    fc_comp_vw = next((a for a in actors_sub.get_all_level_actors() if a.get_actor_label() == "FishingCabin_Compound"), None)
    fc_lights_vw = {c.get_name(): c for c in fc_comp_vw.get_components_by_class(u.PointLightComponent)} if fc_comp_vw else {}

    def set_time_env(mode: str):
        if mode == "night":
            for i, dl in enumerate(dir_lights):
                dl.set_actor_rotation(u.Rotator(roll=0.0, pitch=-28.0, yaw=145.0), False)
                dlc = dl.get_component_by_class(u.DirectionalLightComponent)
                if dlc:
                    dlc.set_intensity(0.06 if i == 0 else 0.0)
                    dlc.set_light_color(u.LinearColor(0.55, 0.70, 1.0, 1.0))
            for i, sl in enumerate(sky_lights):
                slc = sl.get_component_by_class(u.SkyLightComponent)
                if slc:
                    slc.set_editor_property("real_time_capture", False)
                    slc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
                    slc.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
                    slc.set_intensity(0.14 if i == 0 else 0.0)
                    slc.set_light_color(u.LinearColor(0.42, 0.56, 0.85, 1.0))
                    slc.recapture_sky()
            # Night full approved Town intensities (all exterior sconces & pier beacon ON!)
            for nm, lc in fc_lights_vw.items():
                lc.set_visibility(True, False)
                if "Hearth" in nm: lc.set_intensity(3.55)
                elif "Interior" in nm: lc.set_intensity(4.15)
                elif "Workbench" in nm: lc.set_intensity(2.95)
                elif "Landward" in nm or "Veranda" in nm: lc.set_intensity(2.65)
                else: lc.set_intensity(2.50)
        else:
            # Overcast rainy daylight (exact Town daytime interior 0.72x dim & exterior lamps asleep!)
            for i, dl in enumerate(dir_lights):
                dl.set_actor_rotation(u.Rotator(roll=0.0, pitch=-42.0, yaw=128.0), False)
                dlc = dl.get_component_by_class(u.DirectionalLightComponent)
                if dlc:
                    dlc.set_intensity(2.6 if i == 0 else 0.0)
                    dlc.set_light_color(u.LinearColor(0.84, 0.90, 0.98, 1.0))
            for i, sl in enumerate(sky_lights):
                slc = sl.get_component_by_class(u.SkyLightComponent)
                if slc:
                    slc.set_editor_property("real_time_capture", False)
                    slc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
                    slc.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
                    slc.set_intensity(1.85 if i == 0 else 0.0)
                    slc.set_light_color(u.LinearColor(0.82, 0.88, 0.96, 1.0))
                    slc.recapture_sky()
            for nm, lc in fc_lights_vw.items():
                if "Landward" in nm or "Veranda" in nm or "Pier" in nm:
                    lc.set_visibility(False, False)
                else:
                    lc.set_visibility(True, False)
                    if "Hearth" in nm: lc.set_intensity(3.55)
                    elif "Interior" in nm: lc.set_intensity(4.15 * 0.72)
                    elif "Workbench" in nm: lc.set_intensity(2.95 * 0.72)

    REVIEWS_LIGHT.mkdir(parents=True, exist_ok=True)
    cap_actor = actors_sub.spawn_actor_from_class(u.SceneCapture2D, cab_world(0, 0, 180), u.Rotator())
    cap_actor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cap = cap_actor.capture_component2d
    cap.capture_every_frame = False; cap.capture_on_movement = False
    cap.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    cap.set_editor_property("always_persist_rendering_state", True)
    rt = u.RenderingLibrary.create_render_target2d(vw, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap.texture_target = rt
    pp = cap.get_editor_property("post_process_settings")
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    pp.set_editor_property("override_auto_exposure_bias", True)
    pp.set_editor_property("auto_exposure_bias", 1.15)
    cap.set_editor_property("post_process_settings", pp)

    def _snap(fname: str, eye: u.Vector, tgt: u.Vector, fov: float, exp: float):
        p_s = cap.get_editor_property("post_process_settings")
        p_s.set_editor_property("auto_exposure_bias", exp)
        cap.set_editor_property("post_process_settings", p_s)
        cap_actor.set_actor_location(eye, False, True)
        cap_actor.set_actor_rotation(u.MathLibrary.find_look_at_rotation(eye, tgt), False)
        cap.fov_angle = fov
        cap.capture_scene()
        u.ForestVillageRegion.flush_all_shader_compilation()
        for _ in range(6):
            cap.capture_scene()
        u.RenderingLibrary.export_render_target(vw, rt, str(REVIEWS_LIGHT), f"{fname}.png")
        u.log(f"[FC-LIGHT-QA] Captured {fname}.png")

    try:
        # Shot 1: Night Interior (real Town IES_PendantCone + Hearth Firebox + Workbench Lamp, ZERO fake fill!)
        set_time_env("night")
        _snap("01_Night_Interior_TownLighting", cab_world(168, 22, 178), cab_world(-175, -18, 96), 84.0, 1.45)
        # Shot 2: Night Landward Facade (real Town 3250K IES_SconceWash wall lantern + warm interior window spill!)
        _snap("02_Night_Landward_SconceWash", cab_world(-860, -280, 215), cab_world(-240, 20, 175), 62.0, 1.35)
        # Shot 3: Night Lakeside Veranda & Full Pier Beacon (real Town 3250K Sconce + 3100K IES_LanternCage R=1680cm!)
        _snap("03_Night_VerandaAndPier_LanternCage", cab_world(2120, -680, 265), cab_world(1060, 30, 85), 68.0, 1.45)
        # Shot 4: Overcast Rainy Daytime Interior (Town daytime 0.72x interior dim + exterior lamps asleep!)
        set_time_env("day_overcast")
        _snap("04_OvercastDay_Interior_Rebalance", cab_world(168, 22, 178), cab_world(-175, -18, 96), 84.0, 1.25)
    finally:
        actors_sub.destroy_actor(cap_actor)

    # Merge into unified R70 audit JSON (preserving verified R70 cloth section!)
    audit_fp = BATCH / "fishing-cabin-r70-audit.json"
    audit = json.loads(audit_fp.read_text(encoding="utf-8")) if audit_fp.is_file() else {}
    audit["roof_rain_occlusion"] = roof_audit
    audit["live_world_shelter_traces"] = live_shelter
    audit["fc_cabin_material_slot_fixes"] = mat_slot_fixes
    audit["fc_town_lighting"] = {
        "lights": lights_updated,
        "vfx": vfx_updated,
        "interior_daylight": "FC_InteriorDaylight (ABuildingDaylight: Exp=0.55, Trans=125cm, Shadow=0.72, Highlight=0.65)",
    }
    audit["all_roofs_100_pct_sealed"] = all_roofs_100
    audit["all_live_shelter_blocked"] = all(v["blocked"] for v in live_shelter.values())
    audit["all_gates_clear"] = bool(
        audit.get("all_gates_clear", True)
        and all_roofs_100
        and audit["all_live_shelter_blocked"]
        and len(lights_updated) == 6
    )
    audit["updated_at"] = datetime.datetime.now().isoformat()
    audit_fp.write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"FISHING_CABIN_R70_ROOF_LIGHTING_OK all_gates_clear={audit['all_gates_clear']}", flush=True)


def stitch_qa_sheet():
    from PIL import Image, ImageDraw, ImageFont
    import numpy as np

    tiles = [
        ("1. 夜间室内实拍 (城镇标准 IES_PendantCone + 壁炉火光 + 工作台暖灯 | 零补光)", REVIEWS_LIGHT / "01_Night_Interior_TownLighting.png"),
        ("2. 夜间正门立面 (城镇标准 3250K IES_SconceWash 壁灯柔光洗墙 + 室内透窗)",    REVIEWS_LIGHT / "02_Night_Landward_SconceWash.png"),
        ("3. 夜间临湖宽廊与栈桥 (3250K 廊灯 + 3100K IES_LanternCage 栈桥航标灯池)",     REVIEWS_LIGHT / "03_Night_VerandaAndPier_LanternCage.png"),
        ("4. 阴雨白昼室内 (城镇日间 0.72x 自动降光 + 室外灯休眠 + 零窗面过曝)",         REVIEWS_LIGHT / "04_OvercastDay_Interior_Rebalance.png"),
    ]
    tw, th = 1280, 720
    pad, hdr = 16, 62
    sheet = Image.new("RGB", (tw * 2 + pad * 3, th * 2 + pad * 3 + hdr), (15, 19, 24))
    draw = ImageDraw.Draw(sheet)
    try:
        font_h = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 25)
        font_t = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 19)
    except Exception:
        font_h = font_t = ImageFont.load_default()
    draw.text(
        (pad, 15),
        "FishingCabin-R70 · 城镇同款灯光规范接入 + 全营地屋顶避雨碰撞体修复 · UE 5.8 D3D12 SM6 实景验收",
        fill=(240, 243, 248),
        font=font_h,
    )

    stats = {}
    for idx, (label, fp) in enumerate(tiles):
        im = Image.open(fp).convert("RGB")
        arr = np.asarray(im, dtype=np.uint8)
        luma = 0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]
        pct250 = float((luma > 250.0).mean() * 100.0)
        pct240 = float((luma > 240.0).mean() * 100.0)
        stats[fp.stem] = {"luma_gt240_pct": round(pct240, 3), "luma_gt250_pct": round(pct250, 3)}
        im_r = im.resize((tw, th), Image.Resampling.LANCZOS)
        rr, cc = divmod(idx, 2)
        x = pad + cc * (tw + pad)
        y = hdr + pad + rr * (th + pad)
        sheet.paste(im_r, (x, y))
        draw.rectangle([x, y, x + tw, y + 36], fill=(10, 14, 18))
        draw.text(
            (x + 12, y + 7),
            f"{label}  [L>240={pct240:.2f}% | L>250={pct250:.2f}%]",
            fill=(244, 224, 174),
            font=font_t,
        )

    out_sheet = REVIEWS_LIGHT / "FishingCabin_R70_Lighting_D3D12_QA_Sheet.png"
    sheet.save(out_sheet, optimize=True)
    sheet.save(ART_DIR / "FishingCabin_R70_Lighting_D3D12_QA_Sheet.png", optimize=True)
    print(f"FISHING_CABIN_R70_LIGHT_STITCH_OK -> {out_sheet} | stats={stats}", flush=True)


def publish_all_branches():
    check_no_editor()
    audit = json.loads((BATCH / "fishing-cabin-r70-audit.json").read_text(encoding="utf-8"))
    if not audit.get("all_gates_clear"):
        raise RuntimeError(f"Refusing publish: all_gates_clear is False! audit={audit}")

    BEFORE.mkdir(parents=True, exist_ok=True)
    published, added = [], []
    for br in ALL_WRITABLE_BRANCHES:
        stage_br = STAGE / "Content" / br
        if not stage_br.is_dir() or is_reparse_point(stage_br):
            raise RuntimeError(f"Refusing publish: Stage branch invalid or junction: {stage_br}")
        for src in sorted(stage_br.rglob("*")):
            if not src.is_file() or src.suffix.lower() not in (".uasset", ".umap"):
                continue
            rel = Path(br) / src.relative_to(stage_br)
            rel_str = str(rel).replace("\\", "/")
            dst = FORMAL_CONTENT / rel
            src_sha = sha256(src)
            dst_sha = sha256(dst) if dst.is_file() else None
            if src_sha == dst_sha:
                continue
            if dst.is_file():
                bk = BEFORE / rel
                if not bk.is_file():  # Preserve earliest pre-batch backup!
                    bk.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(dst, bk)
            else:
                added.append(rel_str)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            published.append({
                "rel": rel_str,
                "size_bytes": dst.stat().st_size,
                "sha256_before": dst_sha,
                "sha256_after": src_sha,
            })

    rb_lines = [
        "$ErrorActionPreference = 'Stop'",
        f"$formal = '{FORMAL_CONTENT}'",
        f"$before = '{BEFORE}'",
        "if (Get-Process -Name UnrealEditor -ErrorAction SilentlyContinue) { throw 'Close UnrealEditor before rollback!' }",
    ]
    for a_rel in added:
        rb_lines.append(f"Remove-Item -Force -ErrorAction SilentlyContinue (Join-Path $formal '{a_rel}')")
    for p_rec in published:
        if p_rec["sha256_before"]:
            rb_lines.append(f"Copy-Item -Force (Join-Path $before '{p_rec['rel']}') (Join-Path $formal '{p_rec['rel']}')")
    rb_lines.append("Write-Host 'FISHING_CABIN_R70_ROLLBACK_OK'")
    rb_path = BATCH / "rollback_fishing_cabin_r70.ps1"
    rb_path.write_text("\n".join(rb_lines) + "\n", encoding="utf-8")

    receipt = {
        "batch": "FishingCabin-R70-ClothAndOutpostRainLighting",
        "published_at": datetime.datetime.now().isoformat(),
        "branches": ALL_WRITABLE_BRANCHES,
        "changed_count": len(published),
        "added_count": len(added),
        "rollback_script": str(rb_path),
        "files": published,
    }
    (BATCH / "published.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"FISHING_CABIN_R70_ALL_PUBLISH_OK changed={len(published)} added={len(added)} rollback={rb_path}", flush=True)


if __name__ == "__main__":
    if "--prepare-branches" in sys.argv:
        prepare_branches()
    elif "--stitch" in sys.argv:
        stitch_qa_sheet()
    elif "--publish" in sys.argv:
        publish_all_branches()
    else:
        run_ue_patch_and_qa()
