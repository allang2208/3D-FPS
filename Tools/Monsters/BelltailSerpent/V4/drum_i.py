"""Belltail: one planted 15 s performance, ten contacts on a 60 Hz clock."""
import json
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run

BATCH = "Motion_V4_I_20261224"
OUT = run.rig.RECEIPT.parent / BATCH
SRC = run.rig.BASE / BATCH
NAME = "A_Belltail_TailDrum"
SAMPLES = SRC / "Samples" / (NAME + ".npz")
FBX = SRC / "FBX" / (NAME + ".fbx")
RIG = SRC / "Rig" / (NAME + ".blend")
BEATS = list(range(36, 900, 90))
os.environ["NUMBA_CACHE_DIR"] = str(run.rig.PROJECT / "Work/BelltailSerpent/Motion_V4_I/numba")


def bake():
    import numpy as np
    from choreography import REST, T, S, Y, P, R, AY, AP, AR, PIN, J, HOOK, key, mix, rise, beat
    from solve import solve, V, labels

    with np.load(run.rig.BASE / "Motion_V3_20261224/Samples/A_Belltail_Idle.npz") as idle:
        ready = idle["angles"][0]
    f = np.arange(901.)[:, None]
    # Keep the belly wound throughout. After each plant the narrow links prise
    # the casting loose, then a broader arch builds from the base outwards.
    hold = beat(f, 0, 31, 859, 900)
    v = np.tile(REST, (len(f), 1))
    v[:, PIN] = 0
    v[:, AY] = mix(REST[AY], HOOK, hold)
    v[:, Y] = mix(REST[Y], [21, 36, 47, 43, 30, 19, 9, 1], hold)
    v[:, P] = mix(REST[P], [16, 44, 73, 85, 76, 49, 20, -5], hold)
    v[:, R] += hold * T * 10
    v[:, 0:2] += hold * [12, -35]
    v[:, Y] += 8 * np.sin(f * (np.pi / 90)) * T * hold
    arch = np.array([0, 0, 0, 0, 0, 1, 6, 14, 24, 39, 51, 63, 74, 82, 85, 83, 78, 69, 56, 43, 31])
    for i, contact in enumerate(BEATS):
        t = f - contact
        amp = (1., .91, .96, 1.04, .93)[i % 5]
        lag = t - 4*S
        rise_start = -36 if i == 0 else -78
        hoist = key(lag, rise_start, 0, -25, .58, -17, .96, -13, 1, -7, .98, 0, 0)
        fall = key(t, -14, 1, -10, .97, -7, .88, -4, .65, -2, .36, -1, .19, 0, 0)
        lift = mix(hoist, fall, rise(t, -13, -8))*amp
        v[:, AP] += arch*lift
        v[:, AR] -= 15*np.sin(np.pi*S)*lift
        v[:, AY] += 19*lift*rise(S, .24, .87)
        v[:, AP] += 1.6*rise(S, .53, .83)*beat(lag, -2, 2, 3, 8)*rise(t, 0, 3)
        v[:, AR] += 6*np.sin(1.1*t-6*S)*np.sin(np.pi*S)*beat(t, 0, 2, 3, 12)
        # Neck acts as a counterweight. Delay the chin a little on recoil.
        load = beat(t, rise_start, -16, -10, 0)
        brace = beat(t, -10, 0, 5, 28)
        v[:, 0:2] += load*[18, 22] + brace*[10, -10]
        v[:, P] += T*key(t-2*T, rise_start, 0, -14, 17, -9, 15, 1, -18, 5, -12, 13, 4, 26, 0)
        v[:, R] += T*(9*brace-6*load)
        v[:, J:J+1] -= 17*load+32*brace
    v = mix(ready, v, beat(f, 0, 10, 885, 900))
    result = solve(v, ready, ready)
    np.savez(SAMPLES, **result)
    # Derive the gameplay origin from the contact patch of the rigid casting,
    # converted from Blender -Y forward to the yaw-corrected actor axes.
    metal = V[labels == 34]
    planted = result["mat"][BEATS, 34]
    xyz = metal @ planted[:, :, :3].transpose(0, 2, 1) + planted[:, None, :, 3]
    contacts = []
    for cloud in xyz:
        x, y, z = cloud[cloud[:, 2] <= cloud[:, 2].min()+1.5].mean(axis=0)
        contacts.append([-y, -x, z])
    track = dict(name=NAME, fps=60, intervals=900, beats=BEATS, local_cm=np.round(contacts, 2).tolist())
    (OUT / "attack.json").write_text(json.dumps(track, indent=2), encoding="utf8")
    root = "/Game/Monsters/BelltailSerpent"
    job = dict(source_fbx=str(FBX), destination_path=root+"/Animations", asset_name=NAME,
               skeleton=root+"/SK_BelltailSerpent_Skeleton", preview_mesh=root+"/SK_BelltailSerpent",
               fps=60, loop=False, enable_root_motion=False, force_root_lock=True,
               metadata={"Source": "Belltail V4I / Blender 5.1", "ImpactFrames": ",".join(map(str, BEATS))})
    (OUT / "import_spec.json").write_text(json.dumps(dict(animations=[job]), indent=2), encoding="utf8")
    print(track)


def export():
    import bpy
    import master
    run.STRIKE, run.STRIKE_TAKE, run.STRIKE_FBX = NAME, SAMPLES, FBX
    master.export_attack()
    scene = bpy.context.scene
    for i, frame in enumerate(BEATS):
        scene.timeline_markers.new(f"Impact {i+1}", frame=frame)
    scene.frame_set(0)
    bpy.ops.wm.save_as_mainfile(filepath=str(RIG))


if __name__ == "__main__":
    for directory in (SAMPLES.parent, RIG.parent, FBX.parent, OUT):
        directory.mkdir(parents=True, exist_ok=True)
    {"bake": bake, "export": export}[sys.argv[-1]]()
