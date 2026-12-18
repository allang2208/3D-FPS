"""Convert final 60 Hz world poses into a single host skeleton's parent-local curves (location, quat_wxyz, scale)."""
from library import *

cal = load_cal()
mscale = float(cal['model_scale'])

# Single unified skeleton: 54 V9 arm/hand bones + 8 M4A1 weapon/prop/camera bones = 62 bones
JOINTS = bones + PART_NAMES
PAR_NAMES = meta['parents'] + [
    None,        # WPN_root
    'WPN_root',  # WPN_bolt
    'WPN_root',  # WPN_ChargingHandle
    'WPN_root',  # WPN_BoltCatch
    'WPN_root',  # WPN_Trigger
    'WPN_root',  # WPN_SOCKET_Magazine
    'WPN_root',  # M4_MagazineB
    None,        # Camera
]
PARENTS = [JOINTS.index(n) if n in JOINTS else -1 for n in PAR_NAMES]

# Rest pose transforms (in cm): V9 bind + M4A1 part pivots at assembly rest
rest = np.concatenate((bind.copy(), np.tile(np.eye(4), (len(PART_NAMES), 1, 1))), axis=0)
for pname, piv in M4_PIVOTS.items():
    rest[JOINTS.index(pname), :3, 3] = piv * mscale

def relative(data):
    delta = inv(data[..., PARENTS, :, :]) @ data
    for k, j in enumerate(PARENTS):
        if j < 0:
            delta[..., k, :, :] = data[..., k, :, :]
    return delta

bind_inverse = inv(relative(rest))

def convert(k):
    d = np.load(CLIPS_DIR / f'{k}.npz')
    m = d['actors'].astype('d')   # (T, 8, 4, 4)
    h = d['bones'].astype('d')    # (T, 54, 4, 4)
    vis = d['vis_mag']            # (T, 2) bool [magA, magB]

    # World transform of each part's pivot = actor_world @ part_rest_local
    model = m @ rest[len(bones):]
    pose = np.concatenate((h, model), axis=1)  # (T, 62, 4, 4)
    delta = bind_inverse @ relative(pose)

    p = delta[:, :, :3, 3]
    q = quat(delta[:, :, :3, :3])[:, :, [3, 0, 1, 2]]  # xyzw -> Blender wxyz
    q[1:] *= np.cumprod(np.where((q[1:] * q[:-1]).sum(-1) < 0, -1., 1.), axis=0)[:, :, None]

    scales = np.ones((len(h), len(JOINTS)), dtype='d')
    scales[:, JOINTS.index('WPN_SOCKET_Magazine')] = np.where(vis[:, 0], 1.0, 0.0)
    scales[:, JOINTS.index('M4_MagazineB')] = np.where(vis[:, 1], 1.0, 0.0)
    return np.concatenate((p, q, scales[:, :, None]), axis=-1).astype('f')

if __name__ == '__main__':
    timeline = []
    cursor = 1
    stack = []
    for section, keys in GROUPS.items():
        for key in keys:
            v = convert(key)
            fov = 65.0 if key in ('aim_idle', 'fire_ads') else 84.0 if (key == 'inspect' or section != '01_Standard') else 78.0
            timeline.append(dict(
                name=key,
                group=section,
                title=title(key),
                start=cursor,
                end=cursor + len(v) - 1,
                fov=fov,
            ))
            cursor += len(v)
            stack.append(v)

    np.save(WORK / 'local.npy', np.concatenate(stack, axis=0))
    np.savez(WORK / 'skin.npz', verts=ref.astype('f'), weights=wts.astype('f'),
             faces=faces, uv=F_v9['uv'][F_v9['tri']].reshape(-1, 2), rest=rest.astype('f'))
    (OUT / 'Timeline.json').write_text(json.dumps(dict(
        fps=60,
        model_scale=mscale,
        segments=timeline,
        bones=JOINTS,
        parents=PARENTS,
        rest=rest.tolist(),
    ), ensure_ascii=False, indent=2), encoding='utf8')
    print(f'CHANNELS_DONE segments={len(timeline)} total_frames={cursor - 1} bones={len(JOINTS)}', flush=True)
