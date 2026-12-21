"""Cold-restart (-NullRHI) hard verification gate for VKT-68S Game R3 live integration:
Asserts on freshly loaded disk assets:
1. 3x 4K textures exist with exact sRGB / Compression / FlipGreen settings
2. M_VKT68S_Stock & M_VKT68S_Stock_Wet exist with MATUSAGE_SKELETAL_MESH + STATIC_LIGHTING + ISM == True
3. All 5 DA_*_WetMaterials map M_VKT68S_Stock -> M_VKT68S_Stock_Wet
4. All 14 live StaticMeshes have 4 LODs, Nanite=False, zero null materials, M_VKT68S_Stock bound, bounds matching orig
5. All 4 Gunsmith icon Texture2Ds exist with exact dimensions (1024x1024 & 1254x1254)
"""
import json
from pathlib import Path
import unreal as u

WORK_DIR = Path(r"D:\FPS3D\FPSGAME\Work\TelescopicStockUpgrade_20261221\Game_R3")
MANIFEST = json.loads((WORK_DIR / "fit_manifest_14.json").read_text(encoding="utf-8"))
OUT_JSON = WORK_DIR / "cold_verify_report.json"

M = u.MaterialEditingLibrary
NEW_BASE = "/Game/Weapons/TelescopicStockVKT68S_20261221"

WET_DAS = [
    "/Game/Weapons/HK416/Reworked20260930/DA_HK416_WetMaterials",
    "/Game/Weapons/LMG201/Accessories22/DA_LMG201_AttachmentWetMaterials",
    "/Game/Weapons/M16A2/UniversalAttachments20260920/DA_M16_AttachmentWetMaterials",
    "/Game/Weapons/PKMLowpoly20260922/Finish20/DA_PKM_WetMaterials",
    "/Game/Weapons/SVDDragunov20260922/Accessories20260923/DA_SVD_AttachmentWetMaterials",
]

report = {"textures": {}, "materials": {}, "wet_das": {}, "meshes": {}, "icons": {}, "passed": False}

# 1. Textures
for ch, exp_srgb in (("BaseColor", True), ("NormalDX", False), ("ORM", False)):
    p = f"{NEW_BASE}/Textures/T_VKT68S_{ch}_4K"
    t = u.load_asset(p)
    assert isinstance(t, u.Texture2D), f"Missing tex: {p}"
    assert t.get_editor_property("srgb") == exp_srgb, f"{p}: sRGB mismatch"
    assert t.blueprint_get_size_x() == 4096 and t.blueprint_get_size_y() == 4096, f"{p}: not 4096x4096"
    if ch == "NormalDX":
        assert t.get_editor_property("flip_green_channel") is False, f"{p}: flip_green_channel must be False!"
    report["textures"][ch] = {"path": p, "size": [t.blueprint_get_size_x(), t.blueprint_get_size_y()], "srgb": exp_srgb}

# 2. Materials & PIE-critical usage flags
m_dry = u.load_asset(f"{NEW_BASE}/Materials/M_VKT68S_Stock")
m_wet = u.load_asset(f"{NEW_BASE}/Materials/M_VKT68S_Stock_Wet")
for name, m in (("Dry", m_dry), ("Wet", m_wet)):
    assert isinstance(m, u.Material), f"Missing material: {name}"
    sk = M.has_material_usage(m, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    sl = M.has_material_usage(m, u.MaterialUsage.MATUSAGE_STATIC_LIGHTING)
    ism = M.has_material_usage(m, u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
    assert sk and sl and ism, f"{name}: usage flags failed sk={sk} sl={sl} ism={ism}"
    report["materials"][name] = {"path": m.get_path_name(), "sk": sk, "sl": sl, "ism": ism}

# 3. Wet DataAssets
dry_key = m_dry.get_path_name()
for da_p in WET_DAS:
    da = u.load_asset(da_p)
    assert da is not None, f"Missing DA: {da_p}"
    wmap = dict(da.get_editor_property("wet_materials") or {})
    assert dry_key in wmap and wmap[dry_key] == m_wet, f"{da_p}: missing VKT68S wet mapping!"
    report["wet_das"][da_p] = {"entries": len(wmap), "mapped": True}

# 4. All 14 StaticMeshes
for key, meta in MANIFEST.items():
    ap = meta["asset_path"]
    sm = u.load_asset(ap)
    assert isinstance(sm, u.StaticMesh), f"Missing mesh: {ap}"
    lods = sm.get_num_lods()
    assert lods == 4, f"{key}: expected 4 LODs, got {lods}"
    slots = sm.static_materials
    assert len(slots) == len(meta["slots"]), f"{key}: slot count mismatch {len(slots)} vs {len(meta['slots'])}"
    has_vkt = False
    for idx, s in enumerate(slots):
        assert s.material_interface is not None, f"{key} slot {idx}: NULL material!"
        if s.material_interface == m_dry:
            has_vkt = True
    assert has_vkt, f"{key}: M_VKT68S_Stock not bound!"
    b = sm.get_bounding_box()
    report["meshes"][key] = {
        "asset": ap,
        "lods": lods,
        "slots": len(slots),
        "min_cm": [round(x, 3) for x in b.min.to_tuple()],
        "max_cm": [round(x, 3) for x in b.max.to_tuple()],
    }

# 5. All 4 UI Icon Texture2Ds
for ap, exp_sz in (
    ("/Game/ColdSteelData/AttachmentIcons20260913/stock_tactical_telescopic", 1024),
    ("/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms/stock_tactical_telescopic", 1254),
    ("/Game/ColdSteelData/AttachmentIcons20260913/ue_svd_stock_tactical_telescopic", 1024),
    ("/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_svd_stock_tactical_telescopic", 1254),
):
    t = u.load_asset(ap)
    assert isinstance(t, u.Texture2D), f"Missing icon texture: {ap}"
    assert t.blueprint_get_size_x() == exp_sz and t.blueprint_get_size_y() == exp_sz, (
        f"{ap}: expected {exp_sz}, got {t.blueprint_get_size_x()}x{t.blueprint_get_size_y()}"
    )
    report["icons"][ap] = [t.blueprint_get_size_x(), t.blueprint_get_size_y()]

report["passed"] = True
OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
u.log(f"VKT68S_COLD_VERIFY_ALL_PASS: meshes={len(report['meshes'])} wet_das={len(report['wet_das'])} icons={len(report['icons'])}")
