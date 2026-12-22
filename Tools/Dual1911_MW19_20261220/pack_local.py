"""Pack Showcase and all 24 individual dual-1911 clips into Blender local bone (loc, quat) keys."""
from pathlib import Path
import json
import sys
import numpy as np
from scipy.spatial.transform import Rotation as Rot

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
WORK = PROJECT / "Work" / HERE.name
MASTER = WORK / "Master"
SHOWCASE = MASTER / "Showcase"
CLIPS = WORK / "Clips"
LOCAL_CLIPS = WORK / "LocalClips"
LOCAL_CLIPS.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(PROJECT / "Tools/DualPistolFit_20261217"))
from rig import weapon, inv

NJ = weapon("N")


def channel(x):
    q = Rot.from_matrix(x[..., :3, :3].reshape(-1, 3, 3)).as_quat().reshape(x.shape[:-2] + (4,))[..., [3, 0, 1, 2]]
    if len(q) > 1:
        q[1:] *= np.cumprod(np.where((q[1:] * q[:-1]).sum(-1) < 0.0, -1.0, 1.0), axis=0)[..., None]
    return np.concatenate([x[..., :3, 3], q], axis=-1).astype("f4")


def relative(x, parent):
    a = inv(x[..., parent, :, :]) @ x
    a[..., 0, :, :] = x[..., 0, :, :]
    return a


def to_local_keys(world_arr):
    parent = NJ.parents
    local = inv(relative(NJ.rest, parent)) @ relative(world_arr.astype("d"), parent)
    values = channel(local)
    values[:, :, :3][np.abs(values[:, :, :3]) < 2e-5] = 0.0
    return values


def pack_mesh(side):
    m = np.load(NJ.folder / "Mesh.npz")
    chosen = NJ.gunfaces | ((NJ.slot < 3) & (NJ.right[NJ.t[:, 0].clip(0, NJ.n - 1)] == (side == "r")))
    ids, faces = np.unique(NJ.t[chosen], return_inverse=True)
    p = NJ.v.copy()
    # Use clean symmetric UE5 V9 open-hand rest mesh (NJ.raw) — zero closed-grip Nightjar sculpt offset!
    p[: NJ.n] = NJ.raw
    np.savez_compressed(
        WORK / f"N{side}_mesh.npz",
        names=NJ.names,
        parents=NJ.parents,
        rest=NJ.rest,
        points=p[ids],
        tri=faces.reshape(-1, 3),
        uv=NJ.uv[chosen],
        w=m["weight"][ids],
        mat=NJ.slot[chosen],
    )


def main():
    for side in ("r", "l"):
        pack_mesh(side)
        np.save(SHOWCASE / f"{side}_local.npy", to_local_keys(np.load(SHOWCASE / f"{side}.npy")))
    np.save(SHOWCASE / "CameraKeys.npy", channel(np.load(SHOWCASE / "Camera.npy").astype("d")))

    tl = json.loads((MASTER / "Timeline.json").read_text(encoding="utf8"))
    for name in tl["clips"]:
        d = np.load(CLIPS / f"{name}.npz")
        np.savez_compressed(
            LOCAL_CLIPS / f"{name}.npz",
            r=to_local_keys(d["r"]),
            l=to_local_keys(d["l"]),
            cam=channel(d["cam"].astype("d")),
            vis_r=d["vis_r"],
            vis_l=d["vis_l"],
        )
    print(f"Packed Showcase + {len(tl['clips'])} standalone clips into Blender local keys.")


if __name__ == "__main__":
    main()
