"""Sample the actual rail-space grip geometry including receiver relief keys, in cm."""
from pathlib import Path
import os,json,bpy,numpy as np
tool=Path(__file__).resolve().parent
root=tool.parents[2]
out=root/'Work'/tool.parent.name/tool.name
src=root/'SourceAssets'
lib=Path(os.environ.get('FPS_WEAPON_ART','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))
C=np.array([[0.,-1.,0.],[1.,0.,0.],[0.,0.,1.]])
def geo(obj):
    me=obj.data
    me.calc_loop_triangles()
    pts=np.empty((len(me.vertices),3),'f')
    me.vertices.foreach_get('co',pts.ravel())
    tri=np.empty((len(me.loop_triangles),3),'i')
    me.loop_triangles.foreach_get('vertices',tri.ravel())
    return pts,tri
families=['vertical','tactical_vertical','prism','angled','canted']
for key in families:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    path=src/'ASH12UniversalAttachments20260919/Meshes'/('SM_ASH12_'+key+'.fbx')
    if key=='tactical_vertical':
        path=src/'TacticalVerticalForegrip20260919/Integration/ASH12/Export/SM_TacticalVerticalForegrip.fbx'
    bpy.ops.import_scene.fbx(filepath=str(path))
    meshes=[]
    for ob in bpy.context.scene.objects:
        if ob.type!='MESH':continue
        p,t=geo(ob)
        mw=np.array(ob.matrix_world)
        p=(p@mw[:3,:3].T+mw[:3,3])*100.
        p+=np.array([32. if key=='angled' else 30.,.0439,-14.0265])
        meshes.append((p@C.T)[t])
    g=np.vstack(meshes)
    print('MOUNT',key,g.shape,g.min((0,1)),g.max((0,1)),flush=True)
    np.save(out/(key+'.npy'),g.astype('f'))
for v,path in [('EX','ASH12EclipseX_20261215/Signal/EclipseSignal.blend'),('RL','ASH12RoseLine_20261215/Slim_20261217/ASH12_RoseLine_Slim.blend')]:
    bpy.ops.wm.open_mainfile(filepath=str(lib/path),load_ui=False)
    for key in ('base','vertical','prism','angled','canted'):
        meshes=[]
        for ob in bpy.context.scene.objects:
            if ob.type!='MESH' or not ob.get('atlas') or ob.get('socket')!='WPN_root':continue
            if ob.name.startswith('07  Spur') and key!='base':continue
            p,t=geo(ob)
            if ob.data.shape_keys and key!='base':
                orig=p.copy()
                for shape in list(ob.data.shape_keys.key_blocks)[1:]:
                    if shape.name.split('/')[-1].strip() in ('Spur',key):
                        q=np.empty_like(orig);shape.data.foreach_get('co',q.ravel())
                        p+=q-orig
            g=(p@C.T*100.)[t]
            g=g[(g[:,:,1].max(1)>15)&(g[:,:,1].min(1)<47)&(g[:,:,2].min(1)<-4.)]
            if len(g):meshes.append(g)
        np.save(out/(v+'_'+key+'.npy'),np.vstack(meshes).astype('f'))
