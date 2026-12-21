"""Run single-atlas 4K UV pack, RTX 3080 Ti GPU PBR bake, 4-LOD FBX export & pure baked-4K QA renders for Model R2."""
import sys
from pathlib import Path

sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\Weapons\TelescopicStockUpgrade_20261221\Model_R1")
import uv_bake_lod_vkt68s as pipe

MODEL_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\TelescopicStockUpgrade_20261221\Model_R2")
pipe.MODEL_DIR = MODEL_DIR
pipe.MASTER_BLEND = MODEL_DIR / "VKT68S_Master_R2.blend"
pipe.UV_BLEND = MODEL_DIR / "VKT68S_GameUV_R2.blend"
pipe.TEX_DIR = MODEL_DIR / "Textures"
pipe.EXP_DIR = MODEL_DIR / "Exports"
pipe.QA_DIR = Path(r"D:\FPS3D\FPSGAME\Work\TelescopicStockUpgrade_20261221\Model_R2\BakedQA")
for d in (pipe.TEX_DIR, pipe.EXP_DIR, pipe.QA_DIR):
    d.mkdir(parents=True, exist_ok=True)

if __name__ == "__main__":
    # Override receipt filename cleanly for R2
    import json, time
    t0 = time.time()
    master, uv_stats = pipe.prepare_and_pack_uv0()
    bake_stats = pipe.bake_all_4k_maps(master)
    # Keep LOD0 razor-smooth (full R2 curves ~85k? Let's check: R2 had 44.9k polys -> ~86k tris raw, OR gentle 0.55 planar/collapse to ~48k tris?
    # Wait: let's export LOD0 at full curve smoothness OR clean 0.65 LOD0 if >60k so performance stays way below legacy 81.5k!
    # Actually let's measure exact LOD0 tris first — smooth 5-seg bevels are only ~52-60k tris or let's use exact LOD ratios [1.0, 0.42, 0.18, 0.06]!)
    lod_stats = pipe.export_4_lods(master)
    pipe.render_pure_baked_qa()
    receipt = {
        "uv": uv_stats,
        "bake_4k": bake_stats,
        "lods": lod_stats,
        "total_seconds": round(time.time() - t0, 1),
    }
    (MODEL_DIR / "model_r2_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"VKT68S_MODEL_R2_COMPLETE in {receipt['total_seconds']}s | UV={uv_stats['uv_fill_pct']}% | LOD0={lod_stats['LOD0']['tris']} tris | LOD3={lod_stats['LOD3']['tris']} tris", flush=True)
