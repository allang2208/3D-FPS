"""Headless UE 5.8 probe for SK_M4_BareArmsV7 (91 Manny arm/spine/ik bones) and SK_Bow_BareArmsV7
(bow_grip / bow_nock conventions) -> Work/FrontierBow_Apex_Game_20261222/source_rigs_probe.json."""
import json
from pathlib import Path
import unreal as u

OUT = Path(r"D:\FPS3D\FPSGAME\Work\FrontierBow_Apex_Game_20261222\source_rigs_probe.json")
OUT.parent.mkdir(parents=True, exist_ok=True)


def dump_mesh(asset_path: str) -> dict:
    sk = u.load_asset(asset_path)
    assert sk is not None, f"Missing SkeletalMesh: {asset_path}"
    mod = u.SkeletonModifier()
    assert mod.set_skeletal_mesh(sk), f"SkeletonModifier failed on {asset_path}"
    bnames = [str(b) for b in mod.get_all_bone_names()]
    bones = {}
    for i, bn in enumerate(bnames):
        p = str(mod.get_parent_name(bn))
        if p == "None":
            p = None
        lt = mod.get_bone_transform(bn, False)
        gt = mod.get_bone_transform(bn, True)
        bones[bn] = dict(
            index=i, parent=p,
            l_pos=[lt.translation.x, lt.translation.y, lt.translation.z],
            l_rot=[lt.rotation.x, lt.rotation.y, lt.rotation.z, lt.rotation.w],
            l_scl=[lt.scale3d.x, lt.scale3d.y, lt.scale3d.z],
            g_pos=[gt.translation.x, gt.translation.y, gt.translation.z],
            g_rot=[gt.rotation.x, gt.rotation.y, gt.rotation.z, gt.rotation.w],
            g_scl=[gt.scale3d.x, gt.scale3d.y, gt.scale3d.z],
        )
    mats = [str(s.material_slot_name) for s in sk.get_editor_property("materials")]
    return dict(path=asset_path, all_bones=bnames, bones=bones, materials=mats)


def main():
    res = {
        "M4_BareArmsV7": dump_mesh("/Game/Characters/ModularOutfit20260924/BarePalmV7/M4/SK_M4_BareArmsV7"),
        "Bow_BareArmsV7": dump_mesh("/Game/Weapons/DarkBow20260925/ContactV9/SK_Bow_BareArmsV7"),
    }
    OUT.write_text(json.dumps(res, indent=2), encoding="utf8")
    print(f"PROBED_OK M4={len(res['M4_BareArmsV7']['all_bones'])} Bow={len(res['Bow_BareArmsV7']['all_bones'])} -> {OUT}", flush=True)


if __name__ == "__main__":
    main()
