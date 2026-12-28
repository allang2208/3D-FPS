from pathlib import Path
import sys,math,bpy,numpy as np
from mathutils import Vector,Matrix
here=Path(__file__).resolve().parent
sys.path[:0]=[str(here),str(here.parent/'Fittings_R1')]
from layout import *
import surfaces as sx
# Explicitly use the R6 fixture gallery's camera and lighting system.
from stage import stage,place
from softbox import light_case
def choose(u,d):
    ctrl=sc.objects['00 • 725 | 配件切换'];ctrl['Optic']=u;ctrl['Device']=d;ctrl.update_tag()
    sc.frame_set(sc.frame_current);bpy.context.view_layer.update()
def capture(name,target,eye,span,size,angle=0,ortho=False,samples=24,white=False):
    place(sc,target,eye,span,size,angle,ortho=ortho)
    sc.camera.data.sensor_fit='HORIZONTAL' if ortho else 'AUTO'
    if ortho and name=='top':
        sc.camera.matrix_world=Matrix.Translation(Vector(target)*.001+Vector((0,0,2)))
    elif ortho and name=='front':
        sc.camera.matrix_world=Matrix.Translation(Vector(target)*.001+Vector((-2,0,0)))@Matrix(((0,0,-1,0),(-1,0,0,0),(0,1,0,0),(0,0,0,1)))
    bg=sc.objects['AP7 • Cyclorama'];bg.hide_render=white
    sc.render.film_transparent=white
    sc.render.image_settings.color_mode='RGBA' if white else 'RGB'
    sc.cycles.samples=samples
    sc.render.filepath=str((GEO if white else REV)/(name+'.png'))
    bpy.ops.render.render(write_still=True)
    print('X725',name,flush=True)
def archive_geometry():
    pool={};data={}
    graph=bpy.context.evaluated_depsgraph_get()
    for o in sc.objects:
        if o.type!='MESH' or o.hide_render or not o.visible_get() or o.name in ['Slate','AP7 • Cyclorama']:continue
        key=o.get('panel')
        if not key:
            key={'tag_guard_attach':'forend','tag_stock_attach':'grip','tag_barrel_attach':'barrel'}.get(o.get('joint'),'receiver')
            if not o.get('joint'):key='optic' if ('Bridge' in o.name or 'RD01' in o.name) else 'device'
        oo=o.evaluated_get(graph)
        mesh=oo.to_mesh();mesh.calc_loop_triangles()
        vs=np.empty(len(mesh.vertices)*3,np.float32)
        mesh.vertices.foreach_get('co',vs)
        M=np.array(oo.matrix_world)
        pts=vs.reshape(-1,3)@M[:3,:3].T+M[:3,3]
        norms=np.empty_like(vs)
        mesh.vertices.foreach_get('normal',norms)
        normals=norms.reshape(-1,3)@np.linalg.inv(M[:3,:3])
        tris=np.empty(len(mesh.loop_triangles)*3,np.int32);mesh.loop_triangles.foreach_get('vertices',tris)
        oo.to_mesh_clear()
        if tris.size:pool.setdefault(key,[]).append((pts,normals,tris.reshape(-1,3)))
    for key,parts in pool.items():
        ids=np.cumsum([0]+[len(p[0]) for p in parts])
        data[key+'_p']=np.vstack([p[0] for p in parts])
        data[key+'_n']=np.vstack([p[1] for p in parts])
        data[key+'_tri']=np.vstack([p[2]+ids[j] for j,p in enumerate(parts)])
    np.savez_compressed(GEO/'project.npz',**data)
    print('X725 layers',list(pool.keys()),flush=True)
def short():
    # Use the approved Short_R1 profile exactly on the original master, without moving the mounts.
    v=json.loads((ARCHIVE/'Short_R1'/'Source'/'variant.json').read_text(encoding='utf-8'))
    for o in sc.objects:
        if o.type=='MESH' and o.get('joint')==v['parent'] and not o.hide_render:
            for p in o.data.vertices:p.co.x+=v['art_delta']*max(0,min(1,(v['rigid_rear']-p.co.x)/(v['rigid_rear']-v['rigid_tip'])))
            o.data.update()
    bpy.context.view_layer.update()
bpy.ops.wm.open_mainfile(filepath=str(BASE),load_ui=False)
sc=stage()
choose(2,4)
sx.finish()
light_case(sc,Matrix.Identity(4))
sc.view_settings.exposure=-.27
sc['AP725_release']='Modern_R1  /  玄羽'
sc.render.use_persistent_data=True
place(sc,(0,0,22),(-.16,-1,.24),1110,(3520,1344),-7)
bpy.context.view_layer.update()
archive_geometry()
sc.render.filepath='//725_X'
if '--front-only' in sys.argv:
    capture('front',(0,0,25),(-1,0,0),100,(580,1537),ortho=True,white=True,samples=20)
    sys.exit(0)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'725_X.blend'),compress=True)
capture('725_X_Atelier',(-12,0,20),(-.20,-1,.21),1090,(3520,1290),-7,samples=28)
capture('side',(0,0,25),(0,-1,0),1040,(6032,1537),ortho=True,white=True,samples=23)
capture('top',(0,0,0),(0,0,1),1040,(6032,475),ortho=True,white=True,samples=17)
capture('front',(0,0,25),(-1,0,0),100,(580,1537),ortho=True,white=True,samples=20)
for name,target,ray,w,a in [('I',(379,0,-8),(.30,-1,.34),268,5),('II',(103,0,44),(.33,-1,.33),155,-12),('III',(-65,0,49),(-.42,-1,.33),224,7)]:
    capture('725_X_'+name,target,ray,w,(1800,988),a,samples=31)
short();choose(0,0)
capture('725_X_Compact',(55,0,-1),(-.28,-1,.245),966,(3200,1120),-7,samples=25)
