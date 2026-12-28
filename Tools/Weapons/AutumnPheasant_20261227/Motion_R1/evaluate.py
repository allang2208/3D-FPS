"""Read the saved animation and evaluate the actual Blender NLA slots for review."""
import bpy,sys,numpy as np,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
sc=bpy.context.scene;cfg=json.loads((WORK/'config.json').read_text(encoding='utf8'))
takes=json.loads((FINAL/'Timeline.json').read_text(encoding='utf8'))
extras=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
arm=bpy.data.objects['M4_NativeReference']
weapon=bpy.data.objects['AP • Motion rig']
shells=[bpy.data.objects[q] for q in ['Live • A','Live • B','Ejected • A','Ejected • B']]
jointnames=[(arm,q) for q in cfg['bones']]+[(weapon,b.name) for b in weapon.data.bones]
lookup={q:i for i,(ob,q) in enumerate(jointnames)}
bindinv=[ob.data.bones[name].matrix_local.inverted() for ob,name in jointnames]
def get(src,key,shape,typ='f'):
    a=np.empty((len(src),shape),typ);src.foreach_get(key,a.ravel());return a
def geom(ob):
    m=ob.data;face=m.loop_triangles;m.calc_loop_triangles()
    loops=get(face,'loops',3,'i').reshape(-1)
    v=get(m.loops,'vertex_index',1,'i').ravel()
    co=get(m.vertices,'co',3)
    if m.uv_layers.active:
        m.calc_tangents(uvmap=m.uv_layers.active.name)
        uv=get(m.uv_layers.active.data,'uv',2)
        tan=get(m.loops,'tangent',3);sign=get(m.loops,'bitangent_sign',1)
    else:
        uv=np.zeros((len(v),2));tan=np.tile([0,0,1],(len(v),1));sign=np.ones((len(v),1))
    normal=get(m.loops,'normal',3)
    J=np.zeros((len(co),4),'f');W=J.copy()
    if ob in shells:
        J[:,0]=len(jointnames)+shells.index(ob)
        W[:,0]=1.
        material=get(m.polygons,'material_index',1,'i')[get(face,'polygon_index',1,'i').ravel()].repeat(3,0)+4
    else:
        names=[g.name for g in ob.vertex_groups]
        for vertex in m.vertices:
            w=sorted([(g.weight,lookup[names[g.group]]) for g in vertex.groups if names[g.group] in lookup],reverse=True)[:4]
            if not w:raise ValueError((ob.name,vertex.index))
            W[vertex.index,:len(w)]=[a for a,b in w];J[vertex.index,:len(w)]=[b for a,b in w]
        W/=np.maximum(1e-7,W.sum(1,keepdims=True))
        material=np.full((len(loops),1),ob.get('sheet',3))
    return np.hstack([np.hstack([co[v],normal,uv,tan,sign,J[v],W[v]])[loops],material]).astype('f')
objects=[o for o in sc.objects if o.type=='MESH' and o.get('joint')]+[bpy.data.objects['M4_BareArmsV6']]+shells
V=np.vstack([geom(o) for o in objects])
np.save(WORK/'draw.npy',V)
(STUDY/'joints.json').write_text(json.dumps(lookup,ensure_ascii=False),encoding='utf8')
M=np.zeros((sc.frame_end+1,len(jointnames)+len(shells),4,4),'f')
C=np.zeros((len(M),4,4),'f')
start=time.time()
keyframes=set([1,12,30,51,75,101,284,366,405,422,433,460,589,598,615,630,636,643,650,658,678,689,705,725,747,805,830,910,1040,1198,1216,1225,1240,1250,1270,1305,1344,1378,1408,1440,1470,1487,1533,1580,1607,1648,1933,2085,2168,2230,2323,2392,2450,2570,2805,2843,3067,3320,3374])
if 'quick' in extras:
    for t in takes:keyframes.update([t['start'],(t['start']+t['end'])//2,t['end']])
else:keyframes=range(1,sc.frame_end+1)
for f in sorted(keyframes):
    sc.frame_set(f)
    M[f]=np.asarray([ob.matrix_world @ ob.pose.bones[k].matrix @ inv for (ob,k),inv in zip(jointnames,bindinv)]+[o.matrix_world for o in shells])
    C[f]=np.asarray(sc.camera.matrix_world)
    if f%500==0:print(f,time.time()-start,flush=True)
np.savez(WORK/'poses.npz',m=M,c=C)
print('sampled',len(keyframes),'frames',len(V),'corners',time.time()-start,flush=True)
if 'quick' not in extras:
    report={}
    for t in takes:
        frames=slice(t['start'],t['end']+1);ds=np.load(WORK/'Takes'/(t['id']+'.npz'))
        a=M[frames,:len(cfg['bones'])]
        err=np.max(np.abs(ds['hands']-a))
        gun=ds['gun'].copy();gun[:,:3,:3]*=cfg['scale']
        pose=M[frames,lookup['tag_sling']]
        de=np.max(np.abs(pose-gun))
        report[t['id']]=dict(arms=float(err),gun=float(de),camera=float(np.max(abs(C[frames]-ds['camera']))),shells=float(np.max(abs(ds['rounds'][:,:,:3,3]-M[frames,-4:,:3,3]))))
    print('maximum', {k:max(v[k] for v in report.values()) for k in next(iter(report.values()))})
    (FINAL/'Playback.json').write_text(json.dumps(report,indent=2))
