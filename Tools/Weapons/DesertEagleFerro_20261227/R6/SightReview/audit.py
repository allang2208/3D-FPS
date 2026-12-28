"""Read-only inspection of the R6 game-art fitting fixture, in armature rest space."""
from pathlib import Path
import sys,math,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from source import out,review,base
import bpy
import numpy as np
from mathutils import Vector,Matrix
from mathutils.bvhtree import BVHTree
from collections import Counter
REVIEW=review/'Sights'
receipt=json.loads((base.FIT/'ue5_import_receipt.json').read_text())['attachments']
guide=json.loads((base.FIT/'fitted_manifest.json').read_text())
order={kind:[k for k,v in guide['parts'].items() if v['category']==kind] for kind in ['optic','tactical','muzzle']}
def openfile():
    global sc,ctl,bones,objects,fixtures,root,eye,front,rear,dg
    bpy.ops.wm.open_mainfile(filepath=str(out/'DE50_Ferro_Fit.blend'))
    sc=bpy.context.scene;dg=bpy.context.evaluated_depsgraph_get()
    ctl=next(o for o in sc.objects if o.name.startswith('00 • FIT OPTIONS'))
    arm=next(o for o in sc.objects if o.type=='ARMATURE')
    bones={b.name:(arm.matrix_world@b.head_local)*1000 for b in arm.data.bones if b.name in ['WPN_root','WPN_FrontSight','WPN_RearSight','WPN_Barrel','WPN_Slide']}
    root=bones['WPN_root'];rear=bones['WPN_RearSight'];front=bones['WPN_FrontSight'];eye=rear-330*(front-rear).normalized()
    objects=[o for o in sc.objects if 'atlas' in o and not o.get('extension') and o.type=='MESH']
    fixtures={k:bpy.data.objects[v['category']+' | '+k] for k,v in guide['parts'].items() if v['category'] in order}
    setmode()
def setmode(optic=None,tactical=None,muzzle=None):
    selected={'optic':optic,'tactical':tactical,'muzzle':muzzle}
    for kind,value in selected.items():ctl[kind]=1+order[kind].index(value) if value else 0
    ctl['magazine']=0;ctl['grip']=0;ctl.update_tag();bpy.context.view_layer.update();dg.update()
    for k,o in fixtures.items():assert o.hide_render==(k not in selected.values()),k
    for ob in objects:
        if ob.data.shape_keys:
            key=ob.data.shape_keys.key_blocks[1]
            assert abs(key.value-float(bool(selected[key.name.split('_')[1].lower()])))<.01
def v3(v):return np.round(v[:],5).tolist()
def find(term):return [o for o in objects if term in o.name]
def geo(o,glass=True):
    ev=o.evaluated_get(dg) if 'atlas' in o else o
    mesh=ev.data;mw=ev.matrix_world
    vs=[(mw@p.co)*1000 for p in mesh.vertices]
    faces=[f.vertices[:] for f in mesh.polygons if glass or f.material_index not in (2,3)]
    return vs,faces
def bounds(obs):
    v=np.array([p[:] for ob in obs for p in geo(ob)[0]])
    return [v.min(0).round(5).tolist(),v.max(0).round(5).tolist()]
def bvh(obs,glass=True):
    verts=[];faces=[];tags=[]
    for ob in obs:
        v,f=geo(ob,glass);n=len(verts)
        verts.extend(v);faces.extend([[j+n for j in p] for p in f]);tags.extend([ob.name]*len(f))
    return BVHTree.FromPolygons(verts,faces),tags
def cast(tree,start,axis,limit=1500):
    p,n,idx,dist=tree[0].ray_cast(Vector(start),Vector(axis),limit)
    if p is None:return None
    return (p,tree[1][idx],dist)
def case(tree,start,axis,limit=1500):
    hit=cast(tree,start,axis,limit)
    return [hit[1],v3(hit[0]),round(hit[2],5)] if hit else None
def socket(k,name):
    u,v,w=receipt[k]['sockets'][name]
    return (fixtures[k].matrix_world@Vector((u*.01,-v*.01,w*.01)))*1000
def axis(k):
    aa,bb=('SightRear','SightFront') if k in order['optic'] else ('Emitter','AimGuide')
    p,q=socket(k,aa),socket(k,bb)
    return p,(q-p).normalized()
def details():
    print('Control',[(k,ctl[k]) for k in order],flush=True)
    print('Rig',[(k,v3(b)) for k,b in bones.items()],'eye',v3(eye))
    for o in objects:
        if 'Rear sight' in o.name or 'Front blade' in o.name or o.data.shape_keys:print(o.name,o.get('joint'),bounds([o]),o.data.shape_keys.key_blocks[1].name if o.data.shape_keys else '')
    for k in order['optic']+order['tactical']:
        setmode(**{guide['parts'][k]['category']:k})
        o=fixtures[k]
        print(k,'origin',v3(o.matrix_world.translation*1000),'bounds',bounds([o]),'tri',len(o.data.loop_triangles),'ue',receipt[k]['lods'][0],[(i,v.name) for i,v in enumerate(o.data.materials)],'axis',list(map(v3,axis(k))))
    setmode()
    print('dot overlap', [len(bvh([ob])[0].overlap(bvh(find('stepped horns'))[0])) for ob in find('Rear sight • dot')])
    print('iron axis hit',case(bvh(objects),eye,(front-rear).normalized()))
if __name__=='__main__':openfile();details()
