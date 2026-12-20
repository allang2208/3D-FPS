"""Rigid FK and actual weighted Jason/Kaitlin skin samples for fitting local T8 furniture tracks."""
import json, numpy as np, math, sys, os
from pathlib import Path
from scipy.spatial.transform import Rotation as R
from scipy.ndimage import map_coordinates
def rd(p):return json.loads(Path(p).read_text(encoding="utf-8-sig"))
def unit(v):
    d=np.linalg.norm(v)
    return v/max(1.e-12,d)
def ease(x):
    v=max(0.,min(float(x),1.))
    return v*v*v*(10+v*(-15+6*v))
def turn(axis,degs):return R.from_rotvec(unit(np.array(axis,dtype=float))*math.radians(degs)).as_matrix()
def orient(a,b):
    x=unit(a);y=unit(b);ax=np.cross(x,y)
    if (ax@ax)<1.e-14:return np.eye(3)
    return R.from_rotvec(unit(ax)*math.atan2(np.linalg.norm(ax),x@y)).as_matrix()
def mixR(a,b,t):
    return R.from_rotvec(R.from_matrix(b@a.T).as_rotvec()*t).as_matrix()@a
def matrix(data):
    f=np.asarray(data);out=np.zeros((*f.shape[:-1],4,4))
    out[...,:3,:3]=R.from_quat(f[...,3:7].reshape(-1,4)).as_matrix().reshape((*f.shape[:-1],3,3))*f[...,None,7:10]
    out[...,:3,3]=f[...,:3];out[...,3,3]=1
    return out
class Skeleton:
    def __init__(self,d):
        self.folder=d
        rig=rd(d/'rig.json');self.rig=rig;self.names=rig['names'];self.idx={k:i for i,k in enumerate(self.names)}
        self.parent=rig['parents'];self.children=[[] for _ in self.names]
        for i,j in enumerate(self.parent):
            if j>=0:self.children[j].append(i)
        self.ref=self.fk(np.array(rig['reference']))
        self.skin={};self.bind={}
        for geoName in ('body','head'):
            g=rd(d/(geoName+'.json'))
            group_names=[b['name'] for b in g['bones']]
            mb=matrix([b['bind'] for b in g['bones']]);self.bind.update({n:r for n,r in zip(group_names,mb) if n not in self.bind})
            pos=np.array(g['positions']);skin=g['weights']
            if geoName=='head':
                # Head mesh includes expression joints. Carry its skull in the native head bind space.
                sel=pos[:,2]>np.percentile(pos[:,2],32.)
                v=pos[sel];h=mb[group_names.index('head')]
                self.skin['head']=[(self.idx['head'],(v-h[:3,3])@h[:3,:3])]
                continue
            regions={}
            for i,links in enumerate(skin):
                n=group_names[max(links,key=lambda a:a[1])[0]]
                region=None
                if n.endswith(('_l','_r')):
                    if n.startswith(('hand_','index_','thumb_','middle_','ring_','pinky_')):region='hand'+n[-2:]
                    if n.startswith(('foot_','ball_','toe_')):region='foot'+n[-2:]
                    if n.startswith('calf_'):region='calf'+n[-2:]
                    if n.startswith('thigh_'):region='thigh'+n[-2:]
                    if n.startswith('lowerarm_'):region='arm'+n[-2:]
                if n=='pelvis' or n.startswith('pelvis_'):region='hips'
                if n.startswith(('spine_','clavicle_')):region='torso'
                if region:regions.setdefault(region,[]).append(i)
            for k,inds in regions.items():
                t=self.idx.get(k, self.idx['pelvis' if k=='hips' else 'spine_04' if k=='torso' else 'lowerarm'+k[-2:]])
                h=mb[group_names.index(self.names[t])]
                self.skin[k]=[(t,(pos[inds]-h[:3,3])@h[:3,:3])]
            self.samples={}
            for k,inds in regions.items():
                pack={}
                for row,i in enumerate(inds):
                    for b,weight in skin[i]:
                        pack.setdefault(b,[]).append((row,i,weight))
                vals=[]
                for key,arr in pack.items():
                    row,ids,w=np.array(arr).T;h=mb[key]
                    local=(pos[ids.astype(int)]-h[:3,3])@h[:3,:3]
                    vals.append((self.idx[group_names[key]],row.astype(int),local*w[:,None],w[:,None]))
                self.samples[k]=(len(inds),vals)
    def verts(self,w,name):
        if name=='head':
            (j,v),=self.skin[name];return v@w[j,:3,:3].T+w[j,:3,3]
        count,s=self.samples[name];points=np.zeros((count,3))
        for j,rows,v,x in s:points[rows]+=(v@w[j,:3,:3].T+x*w[j,:3,3])
        return points
    def fk(self,f):
        w=matrix(f)
        for i,p in enumerate(self.parent):
            if p>=0:w[...,i,:,:]=w[...,p,:,:]@w[...,i,:,:]
        return w
    def bone(self,f,n):
        links=[]
        while n>=0:links.append(n);n=self.parent[n]
        return np.linalg.multi_dot(matrix(f[links[::-1]])) if len(links)>1 else matrix(f[links[0]])
    def rotate(self,f,n,r):
        i=self.idx[n];p=self.parent[i]
        local=self.bone(f,p)[:3,:3].T@r
        f[i,3:7]=R.from_matrix(local).as_quat()
    def setpoint(self,f,n,p):
        i=self.idx[n];w=self.bone(f,self.parent[i])
        f[i,:3]=np.linalg.solve(w[:3,:3],p-w[:3,3])
    def solve(self,f,names,goal,pole,rot):
        a,b,c=[self.idx[n] for n in names]
        wa=self.bone(f,a);wb=wa@matrix(f[b]);wc=wb@matrix(f[c])
        x,y,z=wa[:3,3],wb[:3,3],wc[:3,3]
        d=unit(goal-x);L=np.linalg.norm(y-x);M=np.linalg.norm(z-y)
        reach=max(abs(L-M)+.08,min(L+M-.04,np.linalg.norm(goal-x)))
        axis=unit(pole-x-d*(d@(pole-x)))
        if np.linalg.norm(axis)<.1:axis=unit(y-x-d*(d@(y-x)))
        h=(L*L-M*M+reach*reach)/(2*reach)
        joint=x+d*h+axis*math.sqrt(max(0,L*L-h*h))
        q1=orient(y-x,joint-x)
        q2=orient(q1@(z-y),x+reach*d-joint)
        self.rotate(f,names[0],q1@wa[:3,:3])
        self.rotate(f,names[1],q2@q1@wb[:3,:3])
        self.rotate(f,names[2],rot)
def ground(surface,v,origin,side=1):
    return map_coordinates(surface,[origin[0]+v[:,1]+200,origin[1]-v[:,0]*side+200],order=1,mode='nearest')
