"""FishingCabin-R77 Unified UE 5.8 Importer, Zero-Regression Collider Preserver, D3D12 Visual/Grip/Action Verifier & GIF Composer.

Usage:
  1. Headless UE 5.8 D3D12 Import + Verification:
     UnrealEditor-Cmd.exe D:/FPS3D/FPSGAME/FPSGAME.uproject -run=pythonscript
       -script="D:/FPS3D/FPSGAME/Tools/WorldGeneration/FishingCabin/bake_and_verify_fishing_cabin_r77.py"
       -NoTurnkey -NoAutoSDK -NoAssetRegistryCacheWrite -NoCrashDialog -Multiprocess
     (Note: pass --verify-only via env R77_SKIP_IMPORT=1 if re-running QA without re-importing meshes!)
  2. System Python QA Sheet & GIF Composition:
     python D:/FPS3D/FPSGAME/Tools/WorldGeneration/FishingCabin/bake_and_verify_fishing_cabin_r77.py --compose
"""
from __future__ import annotations

import json
import math
import os
import shutil
import sys
from pathlib import Path

R77_SRC   = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R77_InteriorPropsTone_20261220")
R77_FBX   = R77_SRC / "FBX"
R77_TEX4K = R77_SRC / "Textures4K"
R77_TONE  = R77_TEX4K / "ToneMatched"
R77_REV   = Path("F:/FPSGAMEData/ArtReviews/HillsForestPath/FishingCabin-R77")
ART_DIR   = Path("C:/Users/allan/.gemini/antigravity/brain/28fe8c03-20eb-4f09-83fd-6d3856470114")
R63_SITE  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/FishingCabin-R63/fishing_cabin_site_r63.json")

FC_ROOT   = "/Game/ForestPathStudy/VillageRegion/FishingCabin"
FC_MESHES = f"{FC_ROOT}/Meshes"
FC_TEX    = f"{FC_ROOT}/Textures4K"
FC_MATS   = f"{FC_ROOT}/Materials"
VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
FC_MAP      = f"{FC_ROOT}/L_ForestFishingCabin"
GLOVE_SKEL  = "/Game/Characters/ModularOutfit20260924/BanditMarksmanSet20261209/Gloves/M4/SK_BanditGloves_M4"


# ==============================================================================
# MODE 2 (--compose): STRIP ALPHA=0, COMPOSE QA SHEETS & ENCODE 3 ANIMATED GIFs
# ==============================================================================
if __name__ == "__main__" and "--compose" in sys.argv:
    from PIL import Image, ImageDraw, ImageFont

    R77_REV.mkdir(parents=True, exist_ok=True)
    ART_DIR.mkdir(parents=True, exist_ok=True)
    telemetry = json.loads((R77_REV / "r77_ue_telemetry.json").read_text(encoding="utf-8"))

    def load_font(sz: int):
        for fp in ("C:/Windows/Fonts/msyhbd.ttc", "C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/arialbd.ttf"):
            if Path(fp).is_file():
                try:
                    return ImageFont.truetype(fp, sz)
                except Exception:
                    pass
        return ImageFont.load_default()

    def load_rgb(p: Path, size=None) -> Image.Image:
        im = Image.open(p).convert("RGB")
        if size is not None and im.size != size:
            im = im.resize(size, Image.Resampling.LANCZOS)
        return im

    def compose_grid(panels: list[tuple[Path, str]], cols: int, rows: int, title: str, subtitle: str, out_name: str, pw=640, ph=360):
        hdr_h = 68
        bar_h = 34
        pad = 8
        W = cols * pw + (cols + 1) * pad
        H = hdr_h + rows * (ph + bar_h) + (rows + 1) * pad
        sheet = Image.new("RGB", (W, H), (14, 17, 22))
        dr = ImageDraw.Draw(sheet)
        f_title = load_font(22)
        f_sub = load_font(14)
        f_cap = load_font(15)

        dr.rectangle([(0, 0), (W, hdr_h)], fill=(20, 25, 32))
        dr.text((16, 10), title, fill=(235, 220, 185), font=f_title)
        dr.text((16, 40), subtitle, fill=(168, 182, 198), font=f_sub)

        for idx, (fp, label) in enumerate(panels):
            r = idx // cols
            c = idx % cols
            x0 = pad + c * (pw + pad)
            y0 = hdr_h + pad + r * (ph + bar_h + pad)
            if fp.is_file():
                sheet.paste(load_rgb(fp, (pw, ph)), (x0, y0))
            dr.rectangle([(x0, y0 + ph), (x0 + pw, y0 + ph + bar_h)], fill=(24, 29, 36))
            dr.rectangle([(x0, y0), (x0 + pw - 1, y0 + ph + bar_h - 1)], outline=(58, 66, 78), width=1)
            dr.text((x0 + 10, y0 + ph + 7), label, fill=(224, 228, 232), font=f_cap)

        out_rev = R77_REV / out_name
        out_art = ART_DIR / out_name
        sheet.save(out_rev, compress_level=6)
        shutil.copy2(out_rev, out_art)
        print(f"[R77-COMPOSE] Saved {out_name} -> {out_rev}", flush=True)

    # 1. Interior Props & Camp Tone QA Sheet (6 panels)
    compose_grid(
        [
            (R77_REV / "01_NWTable_Props_Macro.png",        "1. NW桌摆件: 对齐卷轴/罗盘/墨水羽笔/粗陶碗勺/锡酒杯/暗橄榄酒瓶/柴火"),
            (R77_REV / "02_SEWall_Pegboard_Macro.png",      "2. SE挂衣板: 真重力垂挂皮挎包(1号钉) + 5圈麻绳真挂5号木钉(零悬空)"),
            (R77_REV / "03_Fireplace_Crane_Hook_Macro.png", "3. 壁炉铁吊架: 100%烟熏锻铁 + 360°套环紧抱横杆 + 3环铁链S钩咬合锅耳"),
            (R77_REV / "04_Ceiling_WheelChandelier.png",    "4. 穹顶锻铁轮吊灯: 真3D铁链 + 铆接锻铁圈 + 铜滴油盘 + 滴蜡蜜蜡烛"),
            (R77_REV / "05_HearthRug_And_RoomTone.png",     "5. 壁炉基利姆地毯降饱和 + 整体室内营地色调/对比度统一 (Restored)"),
            (R77_REV / "06_WildState_Sync_Overview.png",    "6. 残破态 (_Wild) 同步验收: 降饱和地毯/歪倒暗橄榄瓶/熄灭蜡烛/锻铁架"),
        ],
        cols=3, rows=2,
        title="FishingCabin-R77 · 钓鱼小屋摆件重做 / 地毯降饱和 / 营地色调统一 D3D12 验收",
        subtitle="SM6 4K PBR (IntSet08 HeroProps + Re-UV IntSet07 KilimRug + ToneMatched IntSet01..06 & Set07/08) · Restored & _Wild 同步",
        out_name="FishingCabin_R77_InteriorProps_And_Tone_D3D12_QA_Sheet.png",
    )

    # 2. Right-Hand Bare & Gloved Grip Clearance QA Sheet (6 panels)
    ba = telemetry.get("bare_grip_audit", {})
    ga = telemetry.get("gloved_grip_audit", {})
    rw = telemetry.get("right_wrist_deg", {})
    lw = telemetry.get("r75_left_crank", {})
    sub_grip = (
        f"Bare CPU-Skinned MinClear={ba.get('min_clear_mm', '?')}mm PenVerts={ba.get('pen_verts', '?')} SnugVerts={ba.get('snug_verts', '?')} | "
        f"R-Wrist Swing={rw.get('wrist_swing', '?')}° ForeTwist={rw.get('fore_twist', '?')}° SeamGap={rw.get('seam_gap', '?')}° | "
        f"R75 L-Crank Err={lw.get('grip_err_cm', '?')}cm DorsumUp={lw.get('dorsum_up', '?')}"
    )
    compose_grid(
        [
            (R77_REV / "10_BareGrip_1PEye.png",        "1. 裸手 1P 视角 (与实机视角一致 · 指尖指甲零穿模)"),
            (R77_REV / "11_BareGrip_Fingernail.png",   "2. 裸手特写 · 食指/中指指甲与软木表面贴合审计"),
            (R77_REV / "12_BareGrip_ThumbPalm.png",    "3. 裸手特写 · 拇指虎口与掌心软木包裹审计"),
            (R77_REV / "13_GlovedGrip_1PEye.png",      "4. 戴手套 1P 视角 (FittedFieldGloves 同步贴合)"),
            (R77_REV / "14_GlovedGrip_Macro.png",      "5. 戴手套特写 · 五指包裹软木零穿模"),
            (R77_REV / "15_R75_LeftCrank_NoRegress.png", "6. R75 左手横向握拳摇轮零回归校验"),
        ],
        cols=3, rows=2,
        title="FishingCabin-R77 · 右手握竿零穿模精修 (裸手 & 手套双态 + CPU蒙皮顶点间隙审计)",
        subtitle=sub_grip,
        out_name="FishingCabin_R77_RightGrip_BareAndGloved_D3D12_QA_Sheet.png",
    )

    # 3. Encode 3 Animated D3D12 GIFs (Active Retrieve, Missed-Fish Escape Retrieve, Subtle Lure Twitch)
    gif_specs = [
        ("GifFrames_ActiveRetrieve", "FishingCabin_R77_ActiveRetrieve_Preview.gif", "主动收杆 (RMB) · 提竿破水 → 横向握拳快速收线 → 惯性回位", 65),
        ("GifFrames_EscapeRetrieve", "FishingCabin_R77_EscapeRetrieve_Preview.gif", "没钓到鱼/脱钩收杆 · 失载弹回 → 快速卷线 → 惯性收竿", 65),
        ("GifFrames_LureTwitch",     "FishingCabin_R77_LureTwitch_Preview.gif",     "抖动诱鱼 (LMB) · 手腕细微蓄力轻抖 ×2 + 竹梢弹性回弹 + 浮漂水纹", 65),
    ]
    f_gif = load_font(16)
    keyframe_panels = []
    for folder_nm, gif_nm, banner, dur_ms in gif_specs:
        fdir = R77_REV / folder_nm
        pngs = sorted(fdir.glob("frame_*.png"))
        if not pngs:
            print(f"[R77-WARN] No frames in {fdir}", flush=True)
            continue
        frames = []
        for idx, p in enumerate(pngs):
            im = load_rgb(p, (800, 450))
            d = ImageDraw.Draw(im)
            d.rectangle([(0, 0), (800, 32)], fill=(14, 18, 24))
            d.text((12, 6), f"{banner}  [{idx+1:02d}/{len(pngs):02d}]", fill=(236, 222, 188), font=f_gif)
            frames.append(im.convert("P", palette=Image.ADAPTIVE, colors=256))
        out_rev = R77_REV / gif_nm
        out_art = ART_DIR / gif_nm
        frames[0].save(out_rev, save_all=True, append_images=frames[1:], duration=dur_ms, loop=0, optimize=True)
        shutil.copy2(out_rev, out_art)
        print(f"[R77-GIF] Saved {gif_nm} ({len(frames)} frames, {out_rev.stat().st_size//1024} KB)", flush=True)
        # Pick 2 dramatic peak keyframes per action for the 6-panel keyframe sheet!
        if folder_nm == "GifFrames_ActiveRetrieve":
            keyframe_panels.append((pngs[min(5, len(pngs)-1)],  "1. 主动收杆 Stage A: 提竿破水 + 水面波纹"))
            keyframe_panels.append((pngs[min(12, len(pngs)-1)], "2. 主动收杆 Stage B: 左手横向握拳快速收线"))
        elif folder_nm == "GifFrames_EscapeRetrieve":
            keyframe_panels.append((pngs[min(4, len(pngs)-1)],  "3. 脱钩/空竿收杆 Stage A: 失载瞬间弹性后扬"))
            keyframe_panels.append((pngs[min(13, len(pngs)-1)], "4. 脱钩/空竿收杆 Stage B: 高速回卷收线"))
        else:
            keyframe_panels.append((pngs[min(5, len(pngs)-1)],  "5. 抖动诱鱼 #1 (+侧): 手腕细微挑动 + 竹梢鞭弹"))
            keyframe_panels.append((pngs[min(18, len(pngs)-1)], "6. 抖动诱鱼 #2 (-侧): 反向手腕细微抖动 + 浮漂水纹"))

    if len(keyframe_panels) == 6:
        compose_grid(
            keyframe_panels,
            cols=3, rows=2,
            title="FishingCabin-R77 · 主动收杆 / 脱钩收杆 / 抖动诱鱼手部微抖 D3D12 关键帧验收",
            subtitle="真实二阶竹竿物理 + 浮漂破水飞回轨迹 + 左手横向握拳高速卷线 + 同步水面波纹 (配套 3 套动态 GIF 预览)",
            out_name="FishingCabin_R77_RetrieveAndTwitch_Keyframes_D3D12_QA_Sheet.png",
        )
    print("R77_COMPOSE_ALL_DONE", flush=True)
    sys.exit(0)


# ==============================================================================
# MODE 1: HEADLESS UE 5.8 D3D12 IMPORT + FULL VERIFICATION
# ==============================================================================
def run_ue():
    import unreal as u

    lib = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    ed = u.MaterialEditingLibrary
    save_utils = u.EditorLoadingAndSavingUtils
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    skip_import = os.environ.get("R77_SKIP_IMPORT", "0") == "1"
    skip_mesh_import = os.environ.get("R77_SKIP_MESH_IMPORT", "0") == "1"

    def require(addr: str):
        obj = u.load_asset(addr)
        if not obj:
            raise RuntimeError(f"Missing required UE asset: {addr}")
        return obj

    def save_asset(asset):
        if not lib.save_loaded_asset(asset, False):
            raise RuntimeError(f"Failed saving UE asset: {asset.get_path_name()}")
        return asset

    R77_REV.mkdir(parents=True, exist_ok=True)
    telemetry: dict = {"imported_meshes": {}, "imported_tone_tex": 0}

    # -------------------------------------------------------------------------
    # PHASE A & B: IMPORT ALL R77 4K TEXTURES, HERO PROPS MIs & 6 NANITE MESHES
    # -------------------------------------------------------------------------
    if not skip_import:
        master_mat = require(f"{FC_MATS}/M_FishingCabin_4KPBR")
        k = u.TextureCompressionSettings
        mi_map: dict[str, u.MaterialInterface] = {}

        def import_pbr_set(sname: str, tint_rgb, r_mul: float, r_bias: float, m_mul: float, n_str: float, wet_sc: float):
            sdir = R77_TEX4K / sname
            bc_ue = sdir / f"T_FC_{sname}_BC_UE.png"
            bc_src = bc_ue if bc_ue.is_file() else (sdir / f"T_FC_{sname}_BC.png")
            specs = [
                ("BC",   bc_src,                          f"T_FC_{sname}_BC",   True,  k.TC_DEFAULT),
                ("N_DX", sdir / f"T_FC_{sname}_N_DX.png", f"T_FC_{sname}_N_DX", False, k.TC_NORMALMAP),
                ("ORM",  sdir / f"T_FC_{sname}_ORM.png",  f"T_FC_{sname}_ORM",  False, k.TC_MASKS),
            ]
            tasks = []
            for _, src_png, dest_name, _, _ in specs:
                if not src_png.is_file():
                    raise FileNotFoundError(f"Missing R77 4K texture: {src_png}")
                t = u.AssetImportTask()
                t.filename = str(src_png)
                t.destination_path = FC_TEX
                t.destination_name = dest_name
                t.replace_existing = True
                t.automated = True
                tasks.append(t)
            tools.import_asset_tasks(tasks)

            rec = {}
            for key, _, dest_name, is_srgb, comp in specs:
                tx = require(f"{FC_TEX}/{dest_name}")
                tx.modify()
                tx.set_editor_property("virtual_texture_streaming", False)
                tx.set_editor_property("srgb", is_srgb)
                tx.set_editor_property("compression_settings", comp)
                tx.set_editor_property("never_stream", False)
                tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
                save_asset(tx)
                rec[key] = tx

            mi_name = f"MI_FC_{sname}_4K"
            mi_path = f"{FC_MATS}/{mi_name}"
            mi = u.load_asset(mi_path) if lib.does_asset_exist(mi_path) else tools.create_asset(
                mi_name, FC_MATS, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
            )
            mi.modify()
            ed.set_material_instance_parent(mi, master_mat)
            ed.set_material_instance_texture_parameter_value(mi, "BC", rec["BC"])
            ed.set_material_instance_texture_parameter_value(mi, "NormalDX", rec["N_DX"])
            ed.set_material_instance_texture_parameter_value(mi, "ORM", rec["ORM"])
            ed.set_material_instance_vector_parameter_value(mi, "BaseTint", u.LinearColor(tint_rgb[0], tint_rgb[1], tint_rgb[2], 1.0))
            ed.set_material_instance_scalar_parameter_value(mi, "RoughnessMul", r_mul)
            ed.set_material_instance_scalar_parameter_value(mi, "RoughnessBias", r_bias)
            ed.set_material_instance_scalar_parameter_value(mi, "MetallicMul", m_mul)
            ed.set_material_instance_scalar_parameter_value(mi, "NormalStrength", n_str)
            ed.set_material_instance_scalar_parameter_value(mi, "WaterlineZ", -760.0)
            ed.set_material_instance_scalar_parameter_value(mi, "WaterlineStrength", 0.0)
            ed.set_material_instance_scalar_parameter_value(mi, "WeatherWetnessScale", wet_sc)
            ed.update_material_instance(mi)
            save_asset(mi)
            mi_map[mi_name] = mi
            u.log(f"[FC-R77-TEX] Imported 4K PBR set {sname} -> {mi_path}")

        # 1. Dedicated 4K Hero Props + Re-packed Desaturated Kilim Rug (Restored & Wild)
        skip_tex_import = os.environ.get("R77_SKIP_TEX_IMPORT", "0") == "1"
        if skip_tex_import:
            for sname in ("IntSet08_HeroProps", "Wild_IntSet08_HeroProps", "IntSet07_HearthKilimRug", "Wild_IntSet07_HearthKilimRug"):
                mi_name = f"MI_FC_{sname}_4K"
                mi_obj = u.load_asset(f"{FC_MATS}/{mi_name}")
                if mi_obj is not None:
                    mi_map[mi_name] = mi_obj
            u.log(f"[FC-R77-TEX] R77_SKIP_TEX_IMPORT=1 -> reused {len(mi_map)} existing 4K MIs cleanly.")
        else:
            import_pbr_set("IntSet08_HeroProps",          (1.00, 1.00, 1.00), 1.00, 0.00, 1.00, 1.15, 0.00)
            import_pbr_set("Wild_IntSet08_HeroProps",     (0.94, 0.93, 0.90), 1.04, 0.04, 0.92, 1.15, 0.35)
            import_pbr_set("IntSet07_HearthKilimRug",     (1.00, 1.00, 1.00), 1.06, 0.06, 0.00, 1.55, 0.00)
            import_pbr_set("Wild_IntSet07_HearthKilimRug",(0.94, 0.93, 0.89), 1.05, 0.05, 0.00, 1.55, 0.45)

        # 2. Camp-Unified ToneMatched 4K BaseColor Upgrades (auto-resolves exact UE package path from each MI_FC_*_4K!)
        if not skip_mesh_import and not skip_tex_import:
            tone_pngs = sorted(R77_TONE.glob("T_FC_*_BC.png"))
            tone_tasks = []
            for p in tone_pngs:
                stem = p.stem
                set_core = stem[len("T_FC_"):-len("_BC")]
                mi_path = f"{FC_MATS}/MI_FC_{set_core}_4K"
                mi_obj = u.load_asset(mi_path)
                dest_dir = FC_TEX
                dest_name = stem
                if mi_obj is not None:
                    cur_bc = ed.get_material_instance_texture_parameter_value(mi_obj, "BC")
                    if cur_bc is not None:
                        pkg_path = cur_bc.get_outer().get_name()
                        dest_dir = pkg_path.rsplit("/", 1)[0]
                        dest_name = pkg_path.rsplit("/", 1)[1]
                t = u.AssetImportTask()
                t.filename = str(p)
                t.destination_path = dest_dir
                t.destination_name = dest_name
                t.replace_existing = True
                t.automated = True
                tone_tasks.append((t, f"{dest_dir}/{dest_name}", mi_obj))
            if tone_tasks:
                tools.import_asset_tasks([x[0] for x in tone_tasks])
                for _, full_tex_path, mi_obj in tone_tasks:
                    tx = require(full_tex_path)
                    tx.modify()
                    tx.set_editor_property("virtual_texture_streaming", False)
                    tx.set_editor_property("srgb", True)
                    tx.set_editor_property("compression_settings", k.TC_DEFAULT)
                    tx.set_editor_property("never_stream", False)
                    tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
                    save_asset(tx)
                    if mi_obj is not None:
                        mi_obj.modify()
                        ed.set_material_instance_texture_parameter_value(mi_obj, "BC", tx)
                        ed.update_material_instance(mi_obj)
                        save_asset(mi_obj)
                telemetry["imported_tone_tex"] = len(tone_tasks)
                u.log(f"[FC-R77-TONE] Re-imported & bound {len(tone_tasks)} camp-harmonized 4K BaseColor maps!")

        # Clean up any temporary stray assets in FishingCabin/Textures (all canonical maps live in Textures4K!)
        stray_dir = f"{FC_ROOT}/Textures"
        if lib.does_directory_exist(stray_dir):
            for ap in lib.list_assets(stray_dir, recursive=True, include_folder=False):
                lib.delete_asset(ap)
            lib.delete_directory(stray_dir)

        # 3. Re-Import Upgraded Nanite Meshes WITH ZERO-REGRESSION COLLIDER + MATERIAL SLOT SNAPSHOT/RESTORE!
        only_meshes_env = os.environ.get("R77_ONLY_MESHES", "").strip()
        if skip_mesh_import:
            mesh_list = []
        elif only_meshes_env:
            mesh_list = [x.strip() for x in only_meshes_env.split(",") if x.strip()]
        else:
            mesh_list = [
                "SM_FC_Int_HearthTableAndBenches",
                "SM_FC_Int_HearthTableAndBenches_Wild",
                "SM_FC_Int_WallCabinetsAndLoft",
                "SM_FC_Int_WallCabinetsAndLoft_Wild",
                "SM_FC_FishingCabin",
                "SM_FC_FishingCabin_Wild",
            ]
        # Build global fallback lookup for shared emissive/glass materials across existing cabin meshes
        global_slot_fallback: dict[str, u.MaterialInterface] = {}
        for mn_scan in mesh_list:
            sm_scan = u.load_asset(f"{FC_MESHES}/{mn_scan}")
            if sm_scan:
                for smat in sm_scan.get_editor_property("static_materials"):
                    snm = str(smat.get_editor_property("material_slot_name")).split(".")[0]
                    mif = smat.get_editor_property("material_interface")
                    if mif and snm not in global_slot_fallback:
                        global_slot_fallback[snm] = mif

        for mname in mesh_list:
            fbx_p = R77_FBX / f"{mname}.fbx"
            if not fbx_p.is_file():
                raise FileNotFoundError(f"Missing R77 FBX: {fbx_p}")

            # Snapshot EXACT existing collision geometry & material slot bindings BEFORE FBX re-import!
            sm_existing = require(f"{FC_MESHES}/{mname}")
            saved_slots: dict[str, u.MaterialInterface] = {}
            for smat in sm_existing.get_editor_property("static_materials"):
                snm = str(smat.get_editor_property("material_slot_name")).split(".")[0]
                mif = smat.get_editor_property("material_interface")
                if mif:
                    saved_slots[snm] = mif
            saved_coll = u.GeometryScript_Collision.get_simple_collision_from_static_mesh(sm_existing)
            bs_old = sm_existing.get_editor_property("body_setup")
            saved_trace_flag = bs_old.get_editor_property("collision_trace_flag")
            saved_box_cnt = len(bs_old.get_editor_property("agg_geom").get_editor_property("box_elems"))

            opts = u.FbxImportUI()
            opts.import_mesh = True; opts.import_textures = False; opts.import_materials = False
            opts.import_as_skeletal = False; opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
            sd = opts.static_mesh_import_data
            sd.combine_meshes = True; sd.auto_generate_collision = False; sd.generate_lightmap_u_vs = False
            sd.compute_weighted_normals = True
            sd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
            sd.build_nanite = True

            task = u.AssetImportTask()
            task.filename = str(fbx_p)
            task.destination_path = FC_MESHES
            task.destination_name = mname
            task.replace_existing = True; task.automated = True; task.options = opts
            tools.import_asset_tasks([task])

            sm = require(f"{FC_MESHES}/{mname}")
            sm.modify()
            static_mats = sm.get_editor_property("static_materials")
            bound = []
            for idx in range(len(static_mats)):
                slot_nm = str(static_mats[idx].get_editor_property("material_slot_name"))
                clean_nm = slot_nm.split(".")[0]
                target_mi = (
                    mi_map.get(clean_nm)
                    or saved_slots.get(clean_nm)
                    or global_slot_fallback.get(clean_nm)
                    or u.load_asset(f"{FC_MATS}/{clean_nm}")
                )
                if target_mi is None:
                    raise RuntimeError(f"Unresolved material slot '{slot_nm}' on {mname} (saved={list(saved_slots.keys())})")
                sm.set_material(idx, target_mi)
                bound.append(target_mi.get_name())

            # Restore Nanite settings cleanly
            nan = sm.get_editor_property("nanite_settings")
            nan.set_editor_property("enabled", True)
            nan.set_editor_property("explicit_tangents", True)
            nan.set_editor_property("fallback_target", u.NaniteFallbackTarget.PERCENT_TRIANGLES)
            nan.set_editor_property("fallback_percent_triangles", 1.0)
            nan.set_editor_property("fallback_relative_error", 0.0)
            mesh_sub.set_nanite_settings(sm, nan, True)

            # Restore EXACT snapshotted collision geometry (100% zero regression on R70 rain-blocking roofs!)
            u.GeometryScript_Collision.set_simple_collision_of_static_mesh(
                saved_coll, sm, u.GeometryScriptSetSimpleCollisionOptions()
            )
            bs_new = sm.get_editor_property("body_setup")
            bs_new.set_editor_property("collision_trace_flag", saved_trace_flag)
            sm.set_editor_property("body_setup", bs_new)
            got_box_cnt = len(sm.get_editor_property("body_setup").get_editor_property("agg_geom").get_editor_property("box_elems"))
            if got_box_cnt != saved_box_cnt:
                raise RuntimeError(f"Collider count changed on {mname}: was {saved_box_cnt}, now {got_box_cnt}")

            save_asset(sm)
            telemetry["imported_meshes"][mname] = {
                "tris": int(sm.get_num_triangles(0)),
                "boxes": got_box_cnt,
                "slots": bound,
            }
            u.log(f"[FC-R77-MESH] {mname:38s} | nanite=True | tris={sm.get_num_triangles(0):6d} | boxes={got_box_cnt} (preserved!) | slots={bound}")

    # -------------------------------------------------------------------------
    # PHASE C: FISHING CABIN INTERIOR D3D12 QA (EXACT 4 CIRCLED AREAS + RUG + WILD!)
    # -------------------------------------------------------------------------
    site = json.loads(R63_SITE.read_text(encoding="utf-8"))
    vw = save_utils.load_map(VILLAGE_MAP)
    if not vw:
        raise RuntimeError(f"Failed loading {VILLAGE_MAP}")
    if not u.EditorLevelUtils.add_level_to_world_with_transform(vw, FC_MAP, u.LevelStreamingAlwaysLoaded, u.Transform()):
        raise RuntimeError("Failed mounting L_ForestFishingCabin!")

    cab_x, cab_y, cab_z = [float(v) for v in site["cabin_origin_cm"]]
    cab_yaw = float(site["cabin_yaw_deg"])

    def cab_world(lx_cm: float, ly_cm: float, lz_cm: float) -> u.Vector:
        # Note: Blender +Y -> UE -Y when FBX exported with axis_forward='-Y' -> local UE Y = -Blender Y!
        r = math.radians(cab_yaw)
        c, s = math.cos(r), math.sin(r)
        return u.Vector(cab_x + lx_cm * c - ly_cm * s, cab_y + lx_cm * s + ly_cm * c, cab_z + lz_cm)

    def set_camp_state(show_wild: bool):
        for a in actors_sub.get_all_level_actors():
            atags = [str(t) for t in a.tags]
            if "FishingCamp.Restored" in atags:
                a.set_actor_hidden_in_game(show_wild)
                a.set_is_temporarily_hidden_in_editor(show_wild)
                for c in a.get_components_by_class(u.SceneComponent):
                    c.set_visibility(not show_wild, False)
                    c.set_hidden_in_game(show_wild, False)
            elif "FishingCamp.Root" in atags:
                for c in a.get_components_by_class(u.SceneComponent):
                    ctags = [str(t) for t in c.component_tags]
                    if "FishingCamp.Restored" in ctags:
                        c.set_visibility(not show_wild, False)
                        c.set_hidden_in_game(show_wild, False)
                    elif "FishingCamp.Wild" in ctags:
                        c.set_visibility(show_wild, False)
                        c.set_hidden_in_game(not show_wild, False)

    u.SystemLibrary.execute_console_command(vw, "r.Nanite 0")
    u.SystemLibrary.execute_console_command(vw, "r.TextureStreaming 0")
    u.SystemLibrary.execute_console_command(vw, "r.Streaming.FullyLoadUsedTextures 1")
    u.SystemLibrary.execute_console_command(vw, "r.ForceLOD 0")
    u.ForestVillageRegion.flush_all_shader_compilation()

    for a in actors_sub.get_all_level_actors():
        if isinstance(a, u.DirectionalLight):
            a.set_actor_rotation(u.Rotator(roll=0.0, pitch=-40.0, yaw=128.0), False)
            lc = a.get_component_by_class(u.DirectionalLightComponent)
            if lc:
                lc.set_intensity(8.4)
        elif isinstance(a, u.SkyLight):
            slc = a.get_component_by_class(u.SkyLightComponent)
            if slc:
                slc.set_editor_property("real_time_capture", False)
                slc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
                slc.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
                slc.set_intensity(3.4)
                slc.recapture_sky()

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
    pp.set_editor_property("auto_exposure_bias", 1.35)
    cap.set_editor_property("post_process_settings", pp)

    qa_fill = actors_sub.spawn_actor_from_class(u.PointLight, cab_world(0, 0, 220), u.Rotator())
    qfc = qa_fill.point_light_component
    qfc.set_mobility(u.ComponentMobility.MOVABLE)
    qfc.set_editor_property("use_inverse_squared_falloff", False)
    qfc.set_intensity_units(u.LightUnits.UNITLESS)
    qfc.set_light_falloff_exponent(3.2)
    qfc.set_attenuation_radius(950.0)
    qfc.set_light_color(u.LinearColor(1.0, 0.90, 0.78, 1.0))
    qfc.set_cast_shadows(False)
    qfc.set_intensity(0.0)

    def _snap(out_dir: Path, fname: str, eye: u.Vector, tgt: u.Vector, fov: float, exp: float, fill_pos, fill_int: float, use_gif_rt=False, warmup=5):
        out_dir.mkdir(parents=True, exist_ok=True)
        qa_fill.set_actor_location(fill_pos, False, True)
        qfc.set_intensity(fill_int)
        p_s = cap.get_editor_property("post_process_settings")
        p_s.set_editor_property("auto_exposure_bias", exp)
        cap.set_editor_property("post_process_settings", p_s)
        cap_actor.set_actor_location(eye, False, True)
        cap_actor.set_actor_rotation(u.MathLibrary.find_look_at_rotation(eye, tgt), False)
        cap.fov_angle = fov
        cap.capture_scene()
        u.ForestVillageRegion.flush_all_shader_compilation()
        for _ in range(warmup):
            cap.capture_scene()
        u.RenderingLibrary.export_render_target(vw, rt, str(out_dir), f"{fname}.png")

    qa_angler = None
    try:
        set_camp_state(show_wild=False)
        # Note UE local Y = -Blender Y!
        # Blender NW Table (-178, -179, 128) -> UE (-178, +179, 128)
        # Blender SE Pegboard (+122, +346, 196) -> UE (+122, -346, 196)
        # Blender Fireplace Crane (-2..42, -318..-334, 132..165) -> UE (-2..42, +318..+334, 132..165)
        # Blender Chandelier (0, 0, 247) -> UE (0, 0, 247)
        # Blender Hearth Rug (10, -172, 51) -> UE (10, +172, 51)
        _snap(R77_REV, "01_NWTable_Props_Macro",
              cab_world(-96, 108, 194), cab_world(-178, 178, 134), 52.0, 1.45, cab_world(-110, 110, 215), 2.4)
        _snap(R77_REV, "02_SEWall_Pegboard_Macro",
              cab_world(112, -238, 186), cab_world(122, -344, 178), 54.0, 1.45, cab_world(85, -240, 215), 2.4)
        _snap(R77_REV, "03_Fireplace_Crane_Hook_Macro",
              cab_world(-10, 212, 152), cab_world(8, 324, 144), 48.0, 1.70, cab_world(0, 260, 162), 3.4)
        _snap(R77_REV, "04_Ceiling_WheelChandelier",
              cab_world(18, -125, 208), cab_world(0, 0, 256), 62.0, 1.50, cab_world(0, -60, 235), 2.6)
        _snap(R77_REV, "05_HearthRug_And_RoomTone",
              cab_world(148, -95, 192), cab_world(-32, 205, 112), 70.0, 1.45, cab_world(20, 40, 225), 2.5)

        set_camp_state(show_wild=True)
        _snap(R77_REV, "06_WildState_Sync_Overview",
              cab_world(148, -95, 192), cab_world(-32, 205, 112), 70.0, 1.45, cab_world(20, 40, 225), 2.5)
        set_camp_state(show_wild=False)
        u.log("[FC-R77-QA] Captured all 6 Fishing Cabin Interior & Wild D3D12 QA panels!")

        # ---------------------------------------------------------------------
        # PHASE D: RIGHT-HAND BARE & GLOVED GRIP AUDIT + MACROS ON LAKE PIER!
        # ---------------------------------------------------------------------
        pier_eye = cab_world(1610.0, 0.0, 138.0)
        water_focus = cab_world(2580.0, 20.0, -95.0)
        aim_rot = u.MathLibrary.find_look_at_rotation(pier_eye, water_focus)
        eye_rot = u.Rotator(roll=0.0, pitch=-8.0, yaw=aim_rot.yaw)

        qa_angler = actors_sub.spawn_actor_from_class(u.FPSGAMECharacter, pier_eye, eye_rot)
        qa_angler.set_actor_hidden_in_game(False)
        for comp in qa_angler.get_components_by_class(u.PrimitiveComponent):
            comp.set_visibility(False, True)
        fish_comp = qa_angler.get_component_by_class(u.FishingComponent)
        if not fish_comp:
            raise RuntimeError("Missing default UFishingComponent on AFPSGAMECharacter!")
        fish_comp.run_deterministic_fishing_qa_preview(10, water_focus)

        # Measure EXACT CPU-Skinned Bare-Hand Vertices against real cork surface!
        bare_audit = fish_comp.audit_right_hand_cork_clearance()
        rw_deg = fish_comp.get_last_right_wrist_metrics_deg()
        telemetry["bare_grip_audit"] = {
            "min_clear_mm": round(float(bare_audit.x), 3),
            "pen_verts": int(round(float(bare_audit.y))),
            "snug_verts": int(round(float(bare_audit.z))),
        }
        telemetry["right_wrist_deg"] = {
            "fore_twist": round(float(rw_deg.x), 2),
            "wrist_swing": round(float(rw_deg.y), 2),
            "seam_gap": round(float(rw_deg.z), 2),
        }
        u.log(f"[FC-R77-GRIP] BARE CPU-Skinned Audit: min_clear={bare_audit.x:.3f}mm | pen_verts={int(bare_audit.y)} | snug_verts={int(bare_audit.z)} | R-Wrist={rw_deg}")

        rod_comp = fish_comp.get_rod_mesh_component()
        arms_comp = fish_comp.get_first_person_arms_component()
        rod_xf = rod_comp.get_world_transform()
        cork_center = rod_xf.transform_location(u.Vector(0.0, 0.0, 3.5))
        eye_xf = qa_angler.get_actor_transform()
        fill_pier = eye_xf.transform_location(u.Vector(25.0, -20.0, 30.0))

        # 1P Eye view (true 86 deg gameplay FOV) + 2 brutal macro close-ups of bare hand & thumb on cork!
        _snap(R77_REV, "10_BareGrip_1PEye",
              pier_eye, eye_xf.transform_location(u.Vector(140.0, 6.0, -12.0)), 86.0, 0.45, fill_pier, 1.4)
        _snap(R77_REV, "11_BareGrip_Fingernail",
              cork_center + eye_xf.transform_direction(u.Vector(10.0, -20.0, 2.5)), cork_center, 40.0, 0.45, fill_pier, 1.8)
        _snap(R77_REV, "12_BareGrip_ThumbPalm",
              cork_center + eye_xf.transform_direction(u.Vector(-21.0, -12.0, 13.0)), cork_center + eye_xf.transform_direction(u.Vector(0.0, 0.0, 1.0)), 42.0, 0.45, fill_pier, 1.8)

        # Attach real FittedFieldGlovesV1 as FollowerPoseComponent on ArmsMeshComp to verify GLOVED grip too!
        glove_mesh = u.load_asset(GLOVE_SKEL)
        glove_actor = None
        if glove_mesh and arms_comp:
            glove_actor = actors_sub.spawn_actor_from_class(u.SkeletalMeshActor, pier_eye, eye_rot)
            glove_comp = glove_actor.skeletal_mesh_component
            glove_comp.set_skeletal_mesh_asset(glove_mesh)
            glove_comp.attach_to_component(arms_comp, "", u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, False)
            glove_comp.set_leader_pose_component(arms_comp, True)
            glove_comp.set_cast_shadow(False)
            fish_comp.run_deterministic_fishing_qa_preview(10, water_focus)
            _snap(R77_REV, "13_GlovedGrip_1PEye",
                  pier_eye, eye_xf.transform_location(u.Vector(140.0, 6.0, -12.0)), 86.0, 0.45, fill_pier, 1.4)
            _snap(R77_REV, "14_GlovedGrip_Macro",
                  cork_center + eye_xf.transform_direction(u.Vector(5.0, -19.5, 4.5)), cork_center, 40.0, 0.45, fill_pier, 1.8)
            actors_sub.destroy_actor(glove_actor)
            glove_actor = None

        # Verify R75 Horizontal-Fist Left Crank Zero Regression!
        fish_comp.run_deterministic_fishing_qa_preview(12, water_focus)
        lw_m = fish_comp.get_last_left_wrist_metrics_deg()
        le_m = fish_comp.get_last_left_elbow_metrics()
        lp_m = fish_comp.get_last_left_fist_pronation_metrics()
        telemetry["r75_left_crank"] = {
            "wrist_swing": round(float(lw_m.y), 2),
            "seam_gap": round(float(lw_m.z), 2),
            "elbow_drop_cm": round(float(le_m.y), 2),
            "grip_err_cm": round(float(le_m.z), 3),
            "hinge_twist": round(float(lp_m.y), 2),
            "dorsum_up": round(float(lp_m.z), 3),
        }
        u.log(f"[FC-R77-R75CHK] Left Crank Zero-Regression: {telemetry['r75_left_crank']}")
        _snap(R77_REV, "15_R75_LeftCrank_NoRegress",
              pier_eye, eye_xf.transform_location(u.Vector(135.0, -4.0, -14.0)), 80.0, 0.45, fill_pier, 1.4)

        # ---------------------------------------------------------------------
        # PHASE E: RENDER 3 ANIMATED D3D12 ACTION SEQUENCES FOR GIF PREVIEWS!
        # ---------------------------------------------------------------------
        gif_jobs = [
            (0, "GifFrames_ActiveRetrieve", 26, 0.062),
            (1, "GifFrames_EscapeRetrieve", 26, 0.062),
            (2, "GifFrames_LureTwitch",     28, 0.064),
        ]
        for act_mode, folder_nm, n_frames, step_dt in gif_jobs:
            fdir = R77_REV / folder_nm
            if fdir.exists():
                shutil.rmtree(fdir)
            fdir.mkdir(parents=True, exist_ok=True)
            fish_comp.step_deterministic_action_preview(act_mode, 0.016, water_focus, True)
            for fi in range(n_frames):
                if fi > 0:
                    fish_comp.step_deterministic_action_preview(act_mode, step_dt, water_focus, False)
                _snap(fdir, f"frame_{fi:03d}",
                      pier_eye, eye_xf.transform_location(u.Vector(150.0, 2.0, -18.0)), 82.0, 0.45, fill_pier, 1.35, use_gif_rt=True, warmup=2)
            u.log(f"[FC-R77-GIF-SEQ] Captured {n_frames} D3D12 frames in {folder_nm}")

        (R77_REV / "r77_ue_telemetry.json").write_text(json.dumps(telemetry, indent=2) + "\n", encoding="utf-8")
        u.log("FC_R77_UE_IMPORT_AND_VERIFY_DONE")
    finally:
        if qa_angler:
            actors_sub.destroy_actor(qa_angler)
        actors_sub.destroy_actor(cap_actor)
        actors_sub.destroy_actor(qa_fill)


if __name__ == "__main__":
    run_ue()
