"""Author a closed, conformal game-art saddle over the five approved integral rail meshes."""
import bpy,sys,math
from pathlib import Path
from math import sin,cos,pi
from mathutils import Vector,Matrix
from mathutils.bvhtree import BVHTree
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'Game_R2')]
from comp import *
from station import *
from refine import repair
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
scene=bpy.context.scene
source=read(FG/'models.json')
T=Matrix(read(AP/'Game_R1/Source/matrix.json')['T'])
mount=Matrix.Translation(Vector((ORIGIN[0],-ORIGIN[1],ORIGIN[2]))*.01)@Matrix.Rotation(pi/2,4,'Z')
with bpy.data.libraries.load(str(AP/'R6'/'AutumnPheasant.blend'),link=False) as (db,col):
    col.objects=['02 • Matching splinter forend']
fore=col.objects[0]
points=[mount.inverted()@T@v.co for v in fore.data.vertices]
surface=BVHTree.FromPolygons(points,[f.vertices[:] for f in fore.data.polygons])
def rise(x,y):
    p=surface.ray_cast(Vector((x,y,0)),Vector((0,0,1)))[0]
    if p is None:raise RuntimeError('Uncovered forearm artwork')
    return p.z+.00048
def sp(x,p=.205):return math.copysign(abs(x)**p,x)
def shape(phi):
    return .0802*sp(cos(phi),.16),.01255*sp(sin(phi),.27)
# Reserve the existing 4K AP725 stock atlas for graphite, satin titanium and gold.
bands=[(0,448),(448,768),(768,1216),(1216,1536)]
coat=bpy.data.materials.new('AP725_Saddle')
def sculpt():
    vs=[];fs=[];labels=[]
    def rings(rows,n,fn,bands):
        first=len(vs)
        for j,t in enumerate(rows):
            for i in range(n):vs.append(fn(t,i*2*pi/n))
            if j:
                for i in range(n):
                    a=first+j*n+i;b=first+j*n+(i+1)%n
                    fs.append((a-n,b-n,b,a));labels.append(bands[j-1])
        fs.append(tuple(reversed(range(first,first+n))));labels.append(0)
        fs.append(tuple(range(len(vs)-n,len(vs))));labels.append(0)
    def seat(q,ang):
        x,y=shape(ang);scale,z,f=q;x=x*scale-.033;y*=scale
        return (x,y,z+f*rise(x,y))
    profile=[(.946,.00439,0),(.964,.00454,0),(.972,.00478,0),(.974,.00509,0),
             (.978,.00517,0),(.978,.00539,0),(.974,.00546,0),(.972,.00559,0),
             (.989,.00597,0),(.996,.00614,0),(1,-.00114,1),(.998,-.00055,1),(.976,0,1)]
    profile +=[(j*.976/14,0,1) for j in range(13,0,-1)]
    rings(profile,112,seat,[2,2,1,1,3,3,1,2,0,0,0,0]+[0]*13)
    for x in (-.091,.025):
        for side in [-1,1]:
            def boss(t,a):
                r,dy=t
                return x+r*.632*cos(a),side*(dy+.00016),.00706+r*.632*sin(a)
            rings([(.00163,.0102),(.00166,.01198),(.00156,.01235),(.00132,.01245),(.00122,.01248),(.00108,.0125),(.00084,.01251),(.00056,.01248)],32,boss,[0,0,1,3,3,2,2])
    m=bpy.data.meshes.new('AP725 • forearm inlay')
    m.from_pydata(vs,[],fs);m.update()
    import bmesh
    bm=bmesh.new();bm.from_mesh(m);bm.faces.ensure_lookup_table()
    for j,f in enumerate(bm.faces):f.material_index=labels[j]
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    for e in bm.edges:e.smooth=e.calc_face_angle(0)<.54
    for f in bm.faces:f.smooth=True
    bm.to_mesh(m);bm.free();m.update()
    uv=m.uv_layers.new(name='UVMap')
    for f in m.polygons:
        lo,hi=bands[f.material_index]
        a,b=[(1,2),(0,2),(0,1)][max(range(3),key=lambda ax:abs(f.normal[ax]))]
        for j in f.loop_indices:
            p=m.vertices[m.loops[j].vertex_index].co
            u=.5+(p[a]+(.033 if a==0 else 0))*(5.8 if a==0 else 34)
            v=.5+(p[b]-(.007 if b==2 else 0.))*(34 if b==1 else 45)
            uv.data[j].uv=(u,(lo+14+(hi-lo-28)*v)/4096)
        f.material_index=0
    m.materials.append(coat)
    return m
saddle=sculpt()
directory=OUT/'Meshes';directory.mkdir(exist_ok=True)
record={}
for family,model in GRIPS.items():
    path=ART/source[model]
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.import_scene.fbx(filepath=str(path),use_anim=False)
    ob=next(o for o in bpy.context.selected_objects if o.type=='MESH')
    ob.data.transform(ob.matrix_world);ob.matrix_world=Matrix.Identity(4)
    # The donor contains two connected track layers above the handpiece.
    # Transform just those shells. Leave the wrist-facing geometry rigid.
    import bmesh
    bm=bmesh.new();bm.from_mesh(ob.data)
    seen=set();layers=0
    for seed in bm.verts:
        if seed in seen:continue
        island=[];stack=[seed];seen.add(seed)
        while stack:
            p=stack.pop();island.append(p)
            for e in p.link_edges:
                q=e.other_vert(p)
                if q not in seen:seen.add(q);stack.append(q)
        xmin=min(v.co.x for v in island);xmax=max(v.co.x for v in island)
        if xmin<-.0569 and xmax>.0569 and min(v.co.z for v in island)>-.0001:
            for v in island:
                v.co.x=v.co.x*(.079/.057)-.033
                v.co.y*=1.105
                v.co.z*=.664
            layers+=1
    if layers!=2:raise RuntimeError((family,layers))
    bm.to_mesh(ob.data);bm.free();ob.data.update()
    ob.data.transform(mount)
    me=ob.data
    while len(me.uv_layers)>1:me.uv_layers.remove(me.uv_layers[-1])
    me.uv_layers.active.name='UVMap'
    slots={}
    for idx,m in enumerate(list(me.materials)):
        alias='AP725_'+model+'_'+str(idx)
        me.materials[idx]=bpy.data.materials.new(alias);slots[alias]=idx
    support=bpy.data.objects.new('Rail seat',saddle.copy());scene.collection.objects.link(support)
    support.data.transform(mount)
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True);support.select_set(True);bpy.context.view_layer.objects.active=ob
    bpy.ops.object.join()
    name='SM_725_'+family
    ob.data=repair(ob.data);ob.name=ob.data.name=name
    ob['Selection']=family;ob['source']=str(source[model])
    bpy.ops.export_scene.fbx(filepath=str(directory/(name+'.fbx')),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',bake_anim=False,mesh_smooth_type='FACE',use_tspace=True,path_mode='STRIP')
    package=source[model].split('/')[0]
    record[family]=dict(asset=name,donor='/Game/Weapons/'+package+'/Meshes/SM_'+model+'_Super90',slots=slots,source=source[model],seat=ORIGIN)
    ob.hide_set(family!='angled');ob.hide_render=family!='angled'
    print('AP725_FOREGRIP',family,name,slots,flush=True)
scene.collection.objects.link(fore)
fore.matrix_world=T
write(OUT/'grip_meshes.json',record)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'725_Forearm.blend'),compress=True)
