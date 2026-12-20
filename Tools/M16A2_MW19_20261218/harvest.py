"""Collect the production FBXs in the same gun coordinates as M4's R8 master."""
import bpy,sys,json,os
from pathlib import Path
import numpy as np
T=Path(__file__).resolve().parent;P=T.parents[1];W=P/'Work'/T.name
S=P/'SourceAssets';A=Path(os.getenv('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
D=A/'M16DawnVerdict_20261214/Exports';X=A/'M16AstralOrrery_20261215/Exports'
B=S/'M16Gameplay20260919/Export'
W.mkdir(exist_ok=True,parents=True)
np.set_printoptions(precision=2,suppress=True)
def load(p,anim=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(p),use_anim=anim)
    bpy.context.view_layer.update()
    return next((o for o in bpy.context.scene.objects if o.type=='ARMATURE'),None)
def vec(q,key,size,dtype='f'):
    a=np.empty((len(q),size),dtype)
    q.foreach_get(key,a.ravel());return a
flip=np.diag([-100.,-100.,100.,1.])
surfaces={};keys=[];marks={};poses={}
def mesh(group,space):
    for ob in sorted(bpy.context.scene.objects,key=lambda o:o.name):
        if ob.type!='MESH' or any(n in ob.name.lower() for n in ('arm','manny','hand_l','hand_r')):continue
        me=ob.data;me.calc_loop_triangles()
        mat=space@np.array(ob.matrix_world)
        p=vec(me.vertices,'co',3)@mat[:3,:3].T+mat[:3,3]
        ix=vec(me.loops,'vertex_index',1,'i').ravel()
        n=vec(me.corner_normals,'vector',3)@np.linalg.inv(mat[:3,:3])
        n/=np.linalg.norm(n,axis=1,keepdims=True).clip(1e-8)
        uv=vec(me.uv_layers.active.data,'uv',2) if me.uv_layers.active else np.zeros((len(ix),2))
        tri=vec(me.loop_triangles,'loops',3,'i')
        mi=vec(me.loop_triangles,'material_index',1,'i').ravel()
        buf=np.column_stack([p[ix],n,uv]).astype('f')
        names=['WPN_root']+[q.name for q in ob.vertex_groups]
        group_index=np.zeros(len(p),dtype=int)
        if ob.vertex_groups:
            for vert in me.vertices:
                if vert.groups:group_index[vert.index]=max(vert.groups,key=lambda t:t.weight).group+1
        ids=group_index[ix[tri[:,0]]]
        for j in np.unique(mi):
            name=me.materials[j].name if len(me.materials)>j and me.materials[j] else 'Plain'
            for i in np.unique(ids[mi==j]):
                block=buf[tri[(mi==j)&(ids==i)].ravel()]
                b=names[i]
                surfaces[str(len(keys))]=block
                keys.append([group,ob.name,b,name])
                print('SURF',group,ob.name,b,name,len(block)//3,block[:,:3].min(0).round(1),block[:,:3].max(0).round(1),flush=True)
for v,path in [('OT',B/'SK_M16_Manny.fbx'),('DV',D/'SK_M16_DawnVerdict_Manny.fbx'),('AO',X/'SK_M16_AstralOrrery_Manny.fbx')]:
    arm=load(path)
    to=flip@np.linalg.inv(np.array(arm.matrix_world@arm.data.bones['WPN_root'].matrix_local))
    if v=='OT':
        rig_to=to
        marks={b.name:(to@np.array(arm.matrix_world@b.matrix_local))[:3,3].tolist() for b in arm.data.bones if b.name.startswith('WPN')}
    mesh(v,to)
for f in ['angled','vertical','tactical_vertical','canted','prism']:
    load(D/'M16NoRingForegrips'/('SM_M16_'+f+'.fbx'))
    mesh(f,flip)
for key,path in [('ext',S/'M16UniversalAttachments20260920/Meshes/SM_M16_ext_mag.fbx'),('drum',P/'Work/M4A1_MW19_Game_20261218/DrumV2_MW19/Export/SM_M16_large_drum.fbx')]:
    load(path);mesh(key,rig_to)
for i,path in enumerate(sorted((X/'AnimRings').glob('*Ring*.fbx'))):
    load(path);mesh('R'+str(i+1),flip)
np.savez(W/'surfaces.npz',**surfaces)
(W/'pieces.json').write_text(json.dumps(keys,indent=1),'utf8')
(W/'pivots.json').write_text(json.dumps(marks,indent=1),'utf8')
for f in ['base','angled','vertical','canted','prism']:
    arm=load(B/'A_M16_idle.fbx' if f=='base' else S/'M16UniversalAttachments20260920/Animations'/f/('A_M16_'+f+'_idle.fbx'),True)
    bpy.context.scene.frame_set(1);bpy.context.view_layer.update()
    inv=flip@np.linalg.inv(np.array(arm.matrix_world@arm.pose.bones['WPN_root'].matrix))
    def record(b,t):
        q=t@np.array(arm.matrix_world@b)
        q[:3,:3]/=np.linalg.norm(q[:3,:3],axis=0)
        return q.tolist()
    poses[f]={b.name:record(b.matrix,inv) for b in arm.pose.bones}
    poses[f+'_bind']={b.name:record(b.matrix_local,np.diag([100.,100.,100.,1.])) for b in arm.data.bones}
    print('POSE',f,np.array(poses[f]['hand_l'])[:3,3],np.array(poses[f]['hand_r'])[:3,3])
(W/'grips.json').write_text(json.dumps(poses),'utf8')
