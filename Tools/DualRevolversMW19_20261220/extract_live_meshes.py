"""Export exact live UE dual revolver SkeletalMeshes (SK_Dual_DW715_r/l & SK_Dual_RSH12_r/l) + material slot metadata from isolated Studio."""
from pathlib import Path
import json
import unreal as u

HERE = Path(__file__).resolve().parent
PROJ = HERE.parents[1]
WORK = PROJ / "Work" / HERE.name
OUT = WORK / "LiveSourceFBX"
OUT.mkdir(parents=True, exist_ok=True)

MESHES = {
    "DW715_r": "/Game/Weapons/PistolDualWield20260914/DW715/r/SK_Dual_DW715_r",
    "DW715_l": "/Game/Weapons/PistolDualWield20260914/DW715/l/SK_Dual_DW715_l",
    "RSH12_r": "/Game/Weapons/RSH12/Native71520261003/r/SK_Dual_RSH12_r",
    "RSH12_l": "/Game/Weapons/RSH12/Native71520261003/l/SK_Dual_RSH12_l",
}

meta = {}
for key, path in MESHES.items():
    sk = u.load_asset(path)
    if not sk:
        raise RuntimeError(f"Missing UE mesh: {path}")
    mats = []
    for i, s in enumerate(sk.materials):
        mats.append(dict(
            index=i,
            slot=str(s.material_slot_name),
            material=s.material_interface.get_path_name() if s.material_interface else None,
        ))
    sockets = []
    try:
        for si in range(sk.num_sockets()):
            sock = sk.get_socket_by_index(si)
            sockets.append(dict(
                name=str(sock.socket_name),
                bone=str(sock.bone_name),
                loc=[float(sock.relative_location.x), float(sock.relative_location.y), float(sock.relative_location.z)],
                rot=[float(sock.relative_rotation.pitch), float(sock.relative_rotation.yaw), float(sock.relative_rotation.roll)],
                scale=[float(sock.relative_scale.x), float(sock.relative_scale.y), float(sock.relative_scale.z)],
            ))
    except Exception:
        pass
    meta[key] = dict(path=sk.get_path_name(), materials=mats, sockets=sockets)
    print(f"EXPORT_LIVE {key}: mats={[(m['index'], m['slot']) for m in mats]} sockets={len(sockets)}", flush=True)

(OUT / "live_meshes_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf8")
print("EXPORT_LIVE_DONE", flush=True)
