"""Prepare the actual R9 motion data for the local Foley selector. No UE assets are touched."""
import json, base64, os, re, sys
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent

def buf(x,dtype):
    return base64.b64encode(np.asarray(x,dtype=dtype).tobytes()).decode()

def prepare(base,review):
    os.environ['FPS_ART_PRODUCTION']=str(base/'ArtProduction')
    sys.path.insert(0,str(HERE.parent/'DeathR1'))
    import rig as r
    motion={p.name.split('.')[0]:r.read(p) for folder in [r.source,r.source.parent/'DeathR1']
            for p in sorted((folder/'Anim60').glob('*.json.gz'))}
    timing=json.loads((r.source/'Attacks/Timing.json').read_bytes())
    drop=json.loads((r.batch/'drop.json').read_bytes())
    baked=(r.project/'Source/FPSGAME/Monsters/PriestessGuardDrop.inl').read_text()
    # Unkeyed children have the same skin transform as their nearest animated parent.
    used={'root'} | set().union(*(a['tracks'] for a in motion.values()))
    included=[i for i,bone in enumerate(r.names) if bone in used]
    parent=[]
    for i in range(len(r.names)):
        while i not in included and i>0:i=r.parents[i]
        parent.append(included.index(i))
    js=np.array(parent)[r.joints]
    js[-r.shape['regions'][-1][2]:]=len(included)
    vertices=r.v
    top=np.argsort(-r.weights,axis=1)[:,:4]
    j=np.take_along_axis(js,top,axis=1)
    wt=np.take_along_axis(r.weights,top,axis=1)
    wt/=np.maximum(wt.sum(axis=1,keepdims=True),.00001)
    palette=['536375','15191d','364553','ca9953','7c8186','586372','55616a','41cfc5','85ffea','394452','434958','623f2e','637281','232637','a4a6a5']
    tri=np.array(r.shape['triangles'])
    mat=np.array(r.shape['triangle_materials'])
    keep=mat!=r.shape['material_slots'].index('RobeSimulationProxy')
    # Duplicate vertices only across material boundaries.
    u,indices=np.unique((tri[keep]*32+mat[keep,None]).flatten(),return_inverse=True)
    ii=u//32
    colors=np.array([list(bytes.fromhex(c)) for c in palette],dtype='uint8')[u%32]
    view=dict(pos=buf(vertices[ii],'<f4'),j=buf(j[ii],'u1'),w=buf(wt[ii],'<f4'),
              idx=buf(indices,'<u4'),color=buf(colors,'u1'),bones=len(included)+1,clips={})
    report={'frames':{},'gait':{},'attacks':timing,'drop':drop,'drive':{},'speed':{},'curves':{}}
    for key,a in motion.items():
        W=r.fk(r.tracks(a))
        n=len(W)
        report['frames'][key]=n-1
        report['gait'][key]=a.get('events',{})
        M=np.zeros((n,len(included)+1,3,4))
        M[:,:-1]=(W[:,included]@r.ibind[included])[:,:,:3]
        M[:,-1]=M[:,included.index(r.idb['hand_r'])]
        if key in drop:
            part=baked.split(' '+key+'Keys[] = {')[1].split('};')[0]
            values=np.array([[float(x.rstrip('f')) for x in row.split(',')]
                             for row in re.findall(r'\{([^{}]+)\}',part)])
            for t in range(drop[key]['release'],n):
                v=values[min(len(values)-1,t-drop[key]['release'])]
                T=r.m4(r.Q(v[3:]),v[:3])@r.m4(t=[0,0,-62])@np.linalg.inv(r.weaponRest)
                M[t,-1]=T[:3]
        view['clips'][key]=dict(frames=n-1,m=buf(M,'<f4'))
        if key in timing:
            path=json.loads((r.source/'Attacks'/(key+'_path.json')).read_bytes())
            edge=np.array(path['points_cm'])[:,3]
            edge[:,1]+=np.asarray(path['trajectory_y_cm'])*(1.25 if key=='Whirlwind' else 1.)
            speed=np.linalg.norm(np.gradient(edge,axis=0),axis=1)*.6
            report['speed'][key]=speed.round(4).tolist()
        # Differential rotation of shoulder plates, vambraces and hips controls the chatter bed.
        L=r.tracks(a)
        for tag,names in [('arms',['clavicle_l','clavicle_r','upperarm_l','upperarm_r','lowerarm_l','lowerarm_r']),
                          ('hip',['thigh_l','thigh_r','spine_01','spine_04'])]:
            q=L[:,[r.idb[name] for name in names],:3,:3]
            e=np.sqrt((np.gradient(q,axis=0)**2).sum((1,2,3)))
            report['curves'].setdefault(key,{})[tag]=e.round(6).tolist()
    (review/'guard.js').write_text('window.guard='+json.dumps(view,separators=(',',':'))+';',encoding='utf8')
    return report
