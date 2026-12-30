"""Re-fit the saved R1 gallop to the R2 bear, including its full plantar surface.

Use the R1 world-space wrist/hock and independent left and right tracks. Never
replay R1's three-link IK or use its wrist orientation as a joint constraint.
"""
from pathlib import Path
import json
import sys

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import Rotation

from prepare_gaits import Bear, GAITS, PAWS, STANCE
from plantigrade import fit_leg


def smoothstep(u):
    u = np.clip(u, 0., 1.)
    return u*u*(3.-2.*u)


def soften(series, width):
    return gaussian_filter1d(series, width, axis=0, mode='wrap')


def target(bear, reference, index):
    count, stride = GAITS['run']
    _, lower, wrist, foot, _ = PAWS[index]
    front = index < 2
    sign = 1 if index % 2 == 0 else -1
    mid, radius = STANCE['run'][index]
    offset = (np.arange(count)/count-mid+.5) % 1.-.5
    free = smoothstep((np.abs(offset)-radius)*count/3.5)
    support = np.abs(offset) <= radius
    wrist_pos = reference[:, wrist, :3, 3]
    goal = soften(wrist_pos, .63)
    # Preserve the lead/lag specific to this take instead of mirroring a gait.
    # Under load, regress an independent anchor on each original wrist path.
    anchor = np.median(wrist_pos[support], axis=0)
    anchor[2] = np.median(wrist_pos[support, 2] + stride*offset[support])
    goal[:, 0] = anchor[0] + free*(goal[:, 0]-anchor[0])
    goal[:, 2] += (1.-free)*(anchor[2]-stride*offset-goal[:, 2])

    # Preserve the tuck and opening of the original paws, excluding toe twist.
    # Read pitch from the forward axis rather than decomposing a wrapped Euler.
    forward = reference[:, :, :3, 2][:, [lower,foot]]
    angles = np.unwrap(np.arctan2(-forward[:,:,1], forward[:,:,2]), axis=0)
    pitch = soften(angles @ np.array([.23, .77]), .90)
    limit = np.radians(np.where(pitch < 0., 24., 56. if front else 62.))
    pitch = free*limit*np.tanh(pitch/limit)
    pad = Rotation.from_euler('x', pitch[:,None]).as_matrix()

    # Keep claw tips within the rigid pad. Only correct the minimum clearance;
    # do not replace the height or timing of the source aerial arc.
    points = bear.pos
    use = ((points[:,0]*sign > .1) & (points[:,1] < .083)
           & (points[:,2]*(1 if front else -1) > .10))
    local = points[use] - bear.bind[wrist,:3,3]
    floor = -(pad[:,1,:] @ local.T).min(axis=1) - .0006
    height = goal[:,1]-floor
    goal[:,1] = floor + free*(.026 + .012*np.logaddexp(0., (height-.026)/.012))
    return goal,pad,free


def match(bear, original):
    count = GAITS['run'][0]
    local = original[:count].copy()
    world = bear.global_pose(local)
    tracks = [target(bear, world, i) for i in range(4)]
    # When fore and rear paws cross under the body, split only the clearance
    # deficit between airborne limbs. Keep planted paws on their own anchors.
    for i in range(2):
        front,_,a = tracks[i]
        rear,_,b = tracks[i+2]
        gap = front[:,2]-rear[:,2]
        deficit = .014*np.logaddexp(0., (.341-gap)/.014)
        share = deficit/np.maximum(1.e-6, a+b)
        front[:,2] += a*share
        rear[:,2] -= b*share
    for i,(goal,pad,_) in enumerate(tracks):
        # R1 already has shoulder protraction. Retain its original anchor and
        # only allow a small additional glide at full reach.
        fit_leg(bear, world, i, goal, pad, glide=.20)
    # The parent curves for the pelvis, spine, chest, neck, head and tail are
    # copied directly. Only the twenty leg channels are solved again.
    for chain in PAWS:
        for node in chain:
            local[:,node] = np.linalg.inv(world[:,bear.parent[node]]) @ world[:,node]
    return np.concatenate([local,local[:1]])


def build(source, base, dest):
    bear = Bear(source/'Original/grizzly-bear-rigged/grizzly-bear-rigged.glb')
    with np.load(source/'Rig/BearMotion.npz') as old, np.load(base/'Rig/BearMotion.npz') as current:
        if list(old['names']) != list(current['names']) or not np.allclose(old['bind'], current['bind']):
            raise ValueError('Both releases must use the same grizzly rest skeleton')
        payload = {key: current[key] for key in current.files if key != 'run'}
        payload['run'] = match(bear, old['run'])
    dest.mkdir(parents=True,exist_ok=False)
    (dest/'Rig').mkdir()
    np.savez_compressed(dest/'Rig/BearMotion.npz', **payload)
    info = json.loads((base/'authoring.json').read_text(encoding='utf-8'))
    info.update(version='R3', base_mesh='R2', inherited=['Idle','Walk'], run_source='R1/Rig/BearMotion.npz',
                exported_fbx=['A_WL_GrizzlyBear_Run.fbx'], source_animations='Grab3D / Meshy Animation Library',
                motion_capture=False, textures_source='R2/Textures', mesh_fbx_source='R2/Exports')
    (dest/'authoring.json').write_text(json.dumps(info,indent=2),encoding='utf-8')


if __name__ == '__main__':
    build(*(Path(v) for v in sys.argv[1:4]))
