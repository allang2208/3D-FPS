"""Closeout P0 asset hardening (run when UnrealEditor.exe is closed):
1. Set loading_behavior = FORCE_INLINE on all 27 SoundWaves in
   /Game/Weapons/DanWesson715/BasiliskR2/Audio (6) & /Game/Weapons/DanWesson715/BasiliskFullR1/Audio (21)
   matching PKM/M249/M870 MW19 Foley audio zero-cutoff standard.
2. Enable used_with_static_lighting = True on /Game/Weapons/M249/Surface20261108/Master/M_M249MagazineSurface29.
"""
import unreal as u

ar = u.AssetRegistryHelpers.get_asset_registry()
ar.wait_for_completion()

saved = 0
for pkg in ("/Game/Weapons/DanWesson715/BasiliskR2/Audio", "/Game/Weapons/DanWesson715/BasiliskFullR1/Audio"):
    for ad in ar.get_assets_by_path(pkg, recursive=True):
        if str(ad.asset_class_path.asset_name) != "SoundWave":
            continue
        p = str(ad.package_name)
        sw = u.load_asset(p)
        if not sw:
            continue
        if sw.get_editor_property("loading_behavior") != u.SoundWaveLoadingBehavior.FORCE_INLINE:
            sw.set_editor_property("loading_behavior", u.SoundWaveLoadingBehavior.FORCE_INLINE)
            assert u.EditorAssetLibrary.save_loaded_asset(sw, only_if_is_dirty=False), f"Save failed: {p}"
            saved += 1
            u.log(f"SET_FORCE_INLINE: {p}")

mat_p = "/Game/Weapons/M249/Surface20261108/Master/M_M249MagazineSurface29"
mat = u.load_asset(mat_p)
if mat and not bool(mat.get_editor_property("used_with_static_lighting")):
    mat.set_editor_property("used_with_static_lighting", True)
    assert u.EditorAssetLibrary.save_loaded_asset(mat, only_if_is_dirty=False), f"Save failed: {mat_p}"
    saved += 1
    u.log(f"SET_STATIC_LIGHTING: {mat_p}")

u.log(f"CLOSEOUT_ASSET_FIX_DONE saved={saved}")
