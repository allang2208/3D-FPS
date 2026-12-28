"""Extract the mounted models in their authored object frame. Keep material assignments, UV layers, normals and vertex colors."""
from pathlib import Path
import sys,bpy,numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from comp import *
def fetch(src,prop,n,typ='f'):
    a=np.empty(n*len(src),typ);src.foreach_get(prop,a)
    return a if n==1 else a.reshape(-1,n)
def getmesh(k,path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(path),use_anim=False,use_image_search=False)
    objs=[o for o in bpy.context.scene.objects if o.type=='MESH' and not o.name.startswith(('UCX_','UBX_'))]
    if len(objs)!=1:
        print('MULTI',k,[(o.name,len(o.data.vertices)) for o in objs],flush=True)
        for o in objs:o.select_set(True)
        bpy.context.view_layer.objects.active=objs[0]
        bpy.ops.object.join()
    o=objs[0];me=o.data
    print(k,list(o.location),list(o.rotation_euler),list(o.scale),flush=True)
    me.transform(o.matrix_world);me.update();me.calc_loop_triangles()
    vs=fetch(me.vertices,'co',3);f=fetch(me.loop_triangles,'vertices',3,'i');loops=fetch(me.loop_triangles,'loops',3,'i')
    ns=fetch(me.corner_normals,'vector',3)[loops]
    mat=fetch(me.polygons,'material_index',1,'i')[fetch(me.loop_triangles,'polygon_index',1,'i')]
    inp=dict(v=vs,f=f,n=ns,mat=mat)
    for j,uv in enumerate(me.uv_layers):inp['uv'+str(j)]=fetch(uv.data,'uv',2)[loops]
    for j,attr in enumerate(me.color_attributes):inp['color'+str(j)]=fetch(attr.data,'color',4)[f if attr.domain=='POINT' else loops]
    np.savez(ORIG/(k+'.npz'),**inp)
    slots=[t.name if t else '' for t in me.materials]
    write(ORIG/(k+'.json'),dict(slots=slots,source=str(path),channels=list(inp.keys())))
    print('HOST',k,len(vs),len(f),np.bincount(mat),vs.min(0).round(4),vs.max(0).round(4),list(inp.keys())[4:],flush=True)
args=sys.argv[sys.argv.index('--')+1:]
native={
    'AKM':'MeshyPerformanceStock20260913/AKM/SM_PerformanceStock.fbx',
    'HK416':'HK416AttachmentRepair20261001/Meshes/SM_HK416_qr_performance.fbx',
    'A762':'A762Meshy20260920/Accessories05/Exports/SM_A762_qr_performance.fbx',
    'M16':'M16UniversalAttachments20260920/Meshes/SM_M16_qr_performance.fbx',
    'SVD':'SVDStockAdapter20260923/Exports/SM_SVD_qr_performance.fbx',
    'LMG201':'LMG20120260927/Accessories22/Exports/SM_LMG201_qr_performance.fbx',
    'PKM':'PKMLowpoly20260922/Accessories14/Exports/SM_PKM_qr_performance.fbx',
    'M249':'M249Orpind20261107/Repair13/Exports/SM_M249_qr_performance.fbx'}
for name in (args or list(qr)):
    if name=='native':
        for k,source in native.items():getmesh('p'+k,ROOT/'SourceAssets'/source)
    elif name=='prototypes':
        for x,src in [('pM4','MeshyPerformanceStock20260913/M4/SM_PerformanceStock.fbx'),('pQBZ','MeshyPerformanceStock20260913/QBZ191/SM_PerformanceStock.fbx'),('pSuper90','Super90CommonStocks20261013/Meshes/SM_Super90_qr_performance.fbx'),('pM870','M870CommonFurniture20261016/Meshes/SM_M870_qr_performance.fbx')]:
            getmesh(x,ROOT/'SourceAssets'/src)
    else:getmesh(name,ORIG/(name+'.fbx'))
