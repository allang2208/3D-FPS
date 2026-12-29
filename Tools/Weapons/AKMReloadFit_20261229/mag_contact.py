"""Trace the two box magazines against one another in the MW19 action before the drop."""
from pathlib import Path
import re,json,numpy as np,bpy
from mathutils import Quaternion
from mathutils.bvhtree import BVHTree
base=Path(__file__).resolve().parents[3]
work=base/'Work'/Path(__file__).resolve().parent.name
art=(base/'Content').resolve().parent/'ArtProduction/SourceAssets/Weapons'
root=art/'AKM_MW19_20261218'
probe=json.loads((root/'Game_R1/Receipts/ue_akm_a762_probe.json').read_text())
def rot(q):return np.array(Quaternion([q[3],*q[:3]]).to_matrix())
def mesh(fn):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fn))
    o=next(x for x in bpy.context.scene.objects if x.type=='MESH')
    return np.array([(o.matrix_world@v.co)[:] for v in o.data.vertices])*[100,-100,100],[tuple(f.vertices) for f in o.data.polygons]
def bvh(v,f):return BVHTree.FromPolygons(v.tolist(),f)
s=np.diag([-1.,1.,1.])
data={}
grip,gf=mesh(art/'ResonanceGrip_20261220/Model_R2/FBX_Fitted/AKM/SM_HRX8M_AKM_LOD0.fbx')
gb=bvh(grip+[0.,0.,.76-grip[:,2].max()],gf)
tracks=(base/'Source/FPSGAME/Weapons/AKMBoxTracks.inl').read_text()
def matrix(m):
    w=np.eye(4);w[:3,:3]=s@m[:3,:3]@s;w[:3,3]=s@m[:3,3]/.985
    return w
def moved(m,p):return p@m[:3,:3].T+m[:3,3]
for fam in ['AKM','A762']:
    b=probe['meshes'][fam]['bones']['WPN_SOCKET_Magazine']
    l=probe['anims'][fam+'_idle']['bones']['WPN_SOCKET_Magazine']
    for extended in [False,True]:
        if extended and fam=='AKM':
            v,f=mesh(root/'ReloadFit_20261229/SM_ExtMag_AKM40_Continuous.fbx')
            v=(v-b['g_pos'])@rot(b['g_rot'])
        elif extended:
            v,f=mesh(base/'SourceAssets/A762ExtendedMagazine20261001/Exports/SM_A762_ext_mag_Continuous07.fbx')
        else:
            v,f=mesh(art/f'DroppedMagazines_20261218/DropMagFBX/SM_DropMag_{fam.lower()}.fbx')
        points=v@rot(l['l_rot']).T+np.array(l['l_pos'])*100
        ref=bvh(points,f)
        for name,release,end in [('reload',50,55),('reload_empty',44,47)]:
            d=np.load(root/f'R1/Animation/Poses/{name}.npz')
            actors=d['actors'].astype(float)
            begin=np.flatnonzero(d['vis_mag'][:,0])[0]
            rel=np.linalg.inv(actors[:,6])@actors[:,5]
            keys=tracks.split('FKey '+('Empty' if name=='reload_empty' else 'Tactical')+'[]')[1].split('};')[0]
            curves=[]
            for keyline in keys.splitlines():
                if 'FQuat' not in keyline:continue
                x=np.array([float(v) for v in re.findall(r'-?[0-9]+[.][0-9]+',keyline)])
                m=np.eye(4);m[:3,:3]=rot(x[:4]);m[:3,3]=100*x[4:]
                curves.append(m)
            intersections={};original={};grip_hits={}
            for i in range(begin,release):
                old=matrix(np.linalg.inv(actors[i,0])@actors[i,6])
                original[i]=len(ref.overlap(bvh(moved(matrix(rel[i]),points),f)))
                new=moved(curves[i-begin],v)
                intersections[i]=len(ref.overlap(bvh(moved(np.linalg.inv(old),new),f)))
                if fam=='AKM':grip_hits[i]=len(gb.overlap(bvh(new,f)))
            target=moved(matrix(np.linalg.inv(actors[end,0])@actors[end,5]),points)
            delta=10*np.max(np.linalg.norm(target-moved(curves[-1],v),axis=1))
            key=f'{fam}_{"ext" if extended else "standard"}_{name}'
            data[key]=dict(pre_frames=sum(1 for n in original.values() if n),post_frames=sum(1 for n in intersections.values() if n),black_falcon_grip_frames=sum(1 for n in grip_hits.values() if n) if fam=='AKM' else None,source_end_error_mm=round(delta,5))
            print(key,data[key])
(work/'mag_contact.json').write_text(json.dumps(data,indent=2))
