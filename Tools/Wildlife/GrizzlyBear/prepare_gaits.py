"""Bake Grab3D's grizzly locomotion from the original skin and local transforms."""
from pathlib import Path
import json
import struct
import sys

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.spatial.transform import Rotation
from scipy.ndimage import gaussian_filter1d

FPS = 60
# Duration in frames (without duplicated loop-end key), distance in metres per cycle.
GAITS = {'idle': (120, 0.0), 'walk': (60, 1.20), 'run': (36, 3.86)}
# GLB has a distinct right rear hock name. Work in original node indices.
PAWS = [(14, 13, 12, 11, 10), (19, 18, 17, 16, 15),
        (4, 3, 2, 1, 0), (9, 8, 7, 6, 5)]
ROOT = 40


class Bear:
    def __init__(self, src):
        raw = src.read_bytes()
        length = struct.unpack_from('<I', raw, 12)[0]
        self.asset = json.loads(raw[20:20+length])
        self.blob = memoryview(raw)[28+length:]
        self.nodes = self.asset['nodes'][:41]
        self.names = [n['name'] for n in self.nodes]
        self.rest = np.array([n['translation'] for n in self.nodes])
        self.parent = np.full(41, -1)
        for i, node in enumerate(self.nodes):
            for c in node.get('children', []):
                self.parent[c] = i
        skin = self.asset['skins'][0]
        joints = np.array(skin['joints'])
        self.ib = self.data(skin['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1)[np.argsort(joints)]
        self.bind = np.linalg.inv(self.ib)
        attr = self.asset['meshes'][0]['primitives'][0]['attributes']
        self.pos = self.data(attr['POSITION'])
        self.w = self.data(attr['WEIGHTS_0'])
        self.j = joints[self.data(attr['JOINTS_0'])]
        self.soles = []
        for chain in PAWS:
            # Sample physical pads rather than matching joint pivots to the floor.
            vertices = np.flatnonzero((np.isin(self.j,chain[-3:])*self.w).sum(axis=1) > .65)
            vertices = vertices[self.pos[vertices,1] < .145]
            _,ids = np.unique((self.pos[vertices]*150).round().astype(int),axis=0,return_index=True)
            self.soles.append(vertices[ids])

    def data(self, i):
        acc = self.asset['accessors'][i]
        view = self.asset['bufferViews'][acc['bufferView']]
        width = {'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}[acc['type']]
        ty = np.dtype({5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[acc['componentType']])
        return np.ndarray((acc['count'],width),dtype=ty,buffer=self.blob,
            offset=view.get('byteOffset',0)+acc.get('byteOffset',0),
            strides=(view.get('byteStride',width*ty.itemsize),ty.itemsize))

    def sample(self, name, count):
        an = next(c for c in self.asset['animations'] if c['name']==name)
        times = [self.data(s['input'])[:,0] for s in an['samplers']]
        # Walk and idle include the wrap frame. The run has 10 distinct poses.
        keys = max(map(len,times))
        period = keys if name == 'run' else keys-1
        points = np.arange(count)*period/count
        local = np.tile(np.eye(4),(count,41,1,1))
        for channel in an['channels']:
            i = channel['target']['node']
            path = channel['target']['path']
            s = an['samplers'][channel['sampler']]
            y = self.data(s['output']).astype(float)
            t = np.rint(times[channel['sampler']]*24).astype(int)
            if path == 'scale':
                continue  # rigid source transforms
            if path == 'rotation':
                for k in range(1,len(y)):
                    if np.dot(y[k-1],y[k])<0:
                        y[k] *= -1
            keep = t < period
            x = np.r_[t[keep], period]
            values = np.vstack((y[keep],y[0]))
            curve = CubicSpline(x,values,bc_type='periodic')(points)
            if path == 'rotation':
                local[:,i,:3,:3] = Rotation.from_quat(curve).as_matrix()
            else:
                local[:,i,:3,3] = curve
        return local

    def global_pose(self, local):
        world = local.copy()
        for i in range(ROOT-1,-1,-1):
            world[:,i] = world[:,self.parent[i]] @ local[:,i]
        return world

    def pads(self, world):
        skin = world @ self.ib
        out = []
        for v in self.soles:
            pos = np.column_stack((self.pos[v],np.ones(len(v))))
            p = np.zeros((len(world),len(v),3))
            for k in range(4):
                p += np.einsum('tvij,vj,v->tvi',skin[:,self.j[v,k],:3],pos,self.w[v,k])
            # Soft support centroid from the lowest band of skin.
            floor = np.quantile(p[:,:,1],.012,axis=1)
            wt = np.exp(-np.maximum(0,p[:,:,1]-floor[:,None])/.016)
            center = np.einsum('tv,tvi->ti',wt,p)/wt.sum(axis=1)[:,None]
            center[:,1] = floor
            out.append(center)
        return np.array(out)


# Contact midpoints / half durations from low, retracting paw pads, in source phases.
STANCE = {
    'walk': [(0.04,.253), (.54,.253), (.935,.265), (.433,.265)],
    'run':  [(.923,.063), (.808,.079), (.533,.077), (.677,.071)]
}


def norm(x):
    return np.linalg.norm(x,axis=-1,keepdims=True)


def vec(x):
    return x / np.maximum(1.e-8,norm(x))


def align(a,b):
    axis = np.cross(a,b)
    angle = np.arctan2(norm(axis),(a*b).sum(-1,keepdims=True))
    return Rotation.from_rotvec(vec(axis)*angle).as_matrix()


def plant_chain(world, chain, delta):
    # FABRIK on the upper limb, lower limb and hock. Keep the source's pad
    # articulation in world space and pass only unresolved reach to the girdle.
    positions = world[:,:,:3,3]
    source = positions[:,chain].copy()
    pts = source[:,:4].copy()
    lengths = norm(np.diff(pts,axis=1))
    goal = pts[:,3] + delta
    reach = lengths.sum(axis=1)
    travel = goal-pts[:,0]
    cap = np.minimum(norm(travel),reach*.997)
    attainable = pts[:,0] + vec(travel)*cap
    for _ in range(24):
        pts[:,3] = attainable
        for k in (2,1,0):
            pts[:,k] = pts[:,k+1] + vec(pts[:,k]-pts[:,k+1])*lengths[:,k]
        pts[:,0] = source[:,0]
        for k in (0,1,2):
            pts[:,k+1] = pts[:,k]+vec(pts[:,k+1]-pts[:,k])*lengths[:,k]
    pts += (goal-pts[:,3])[:,None]
    for k,bone in enumerate(chain[:3]):
        axis = align(source[:,k+1]-source[:,k],pts[:,k+1]-pts[:,k])
        world[:,bone,:3,:3] = axis @ world[:,bone,:3,:3]
    positions[:,chain[:4]] = pts
    world[:,chain[4],:3,3] += delta


def bake(rig, name):
    steps,stride = GAITS[name]
    local = rig.sample(name,steps)
    # Lower the shoulder girdle for a stocky plantigrade animal.
    local[:,ROOT,1,3] -= {'idle':.008,'walk':.052,'run':.041}[name]
    world = rig.global_pose(local)
    pads = rig.pads(world)
    phase = np.arange(steps)/steps
    for i,chain in enumerate(PAWS):
        feet = pads[i]
        if name == 'idle':
            anchor = feet.mean(axis=0)
            anchor[1] = .005
            shift = anchor-feet
        else:
            mid,radius = STANCE[name][i]
            time = (phase-mid+.5)%1-.5
            fade = .145 if name=='walk' else .065
            alpha = np.clip(1-(np.abs(time)-radius)/fade,0.,1.)
            alpha = alpha**2*(3-2*alpha)
            support = np.abs(time)<=radius
            target = feet.copy()
            target[:,0] = np.mean(feet[support,0])
            target[:,2] = np.median(feet[support,2]+time[support]*stride)-time*stride
            target[:,1] = .005
            shift = (target-feet)*alpha[:,None]
            # Keep swing clear even for the lead foot as it rolls off the ground.
            clearance = .005+(.05 if name=='walk' else .024)*(1-alpha)
            shift[:,1] = np.maximum(shift[:,1],clearance-feet[:,1])
            # Avoid mechanical changes of velocity on contact and release.
            shift = gaussian_filter1d(shift,.82,axis=0,mode='wrap')
        plant_chain(world,chain,shift)
    for i in range(ROOT):
        local[:,i] = np.linalg.inv(world[:,rig.parent[i]]) @ world[:,i]
    # Convert transforms from glTF (+Z forward, +Y up) to Blender (-Y forward, +Z up), cm.
    return np.concatenate([local,local[:1]])


def main(root):
    root = Path(root)
    rig = Bear(root/'Original/grizzly-bear-rigged/grizzly-bear-rigged.glb')
    recipe = {'names':rig.names,'parent':rig.parent,'bind':rig.bind}
    for name in GAITS:
        recipe[name] = bake(rig,name)
    # Original bind-space vertices indexed by position for weight transfer to the
    # high-resolution master. Merge coincident seam copies before projection.
    pos,first = np.unique(rig.pos,axis=0,return_index=True)
    recipe.update(pos=pos,joints=rig.j[first].astype(np.uint8),weights=rig.w[first])
    out = root/'Rig'
    out.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(out/'BearMotion.npz',**recipe)
    print('Prepared contact curves', GAITS, flush=True)


if __name__=='__main__':
    main(sys.argv[1])
