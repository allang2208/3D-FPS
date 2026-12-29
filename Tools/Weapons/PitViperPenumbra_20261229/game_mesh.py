"""Derive game sections first. Apply final UVs to the result and bind the Viper art-space groups."""
import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy,bmesh,json,math
import model,atlas,retopo_r1
from model import root,key,prev,slots
from mathutils import Vector,Matrix
from mathutils.bvhtree import BVHTree
from collections import Counter,defaultdict
import numpy as np
output=root/'GameMesh'
output.mkdir(exist_ok=True,parents=True)
panels=model.generate(False)
sc=bpy.context.scene
# The production rigs animate their top round separately. Retain the original concealed game prop.
with bpy.data.libraries.load(str(prev.parent/'Model_R5/Model/PitViper2011_VenomBite_R5.blend'),link=False) as (lib,dst):
    dst.objects=[n for n in lib.objects if n in ('PV2 / Top round cap','PV2 / Top round base')]
for ob in dst.objects:
    sc.collection.objects.link(ob)
    ob['joint']='WPN_Bullet';ob['section']=0;ob['graphic']=False
    m=next(m for m in bpy.data.materials if m.name.startswith('Graphite   |'))
    for i in range(len(ob.data.materials)):ob.data.materials[i]=m
    if not len(ob.data.materials):ob.data.materials.append(m)
bpy.context.view_layer.update()
graphics=[ob for ob in sc.objects if ob.get('graphic',False)]
shapes=[ob for ob in sc.objects if ob.type in ('MESH','CURVE') and ob not in graphics and not key(ob).startswith('Graphite   /   uniform')]
# Reduce the actual sweep profiles, not the whole assembled model.
def resample(o,k):
    if o.type!='MESH':return
    me=o.data
    if k in ('VB / Concentric pivot','VB / Diamond catch','VB / Concentric pivot inset','VB / Polished looping rim'):
        if k=='VB / Polished looping rim':
            rings,w=5,len(me.vertices)//5
            rail=np.array([tuple(v.co) for v in me.vertices]).reshape(rings,w,3).transpose(1,0,2)
            ids=retopo_r1.simplify(rail,.016)
        else:
            rings,w,step=(4,72,2) if k.endswith('inset') else (11,96,3)
            ids=list(range(0,w,step))
        idx=[i+w*j for j in range(rings) for i in ids]
        f=[];m=[]
        n=len(ids);rev=me.polygons[0].vertices[0]!=0
        for j in range(rings-1):
            for i in range(n):
                a=j*n+i;b=j*n+(i+1)%n
                f.append([a,b,b+n,a+n][::-1 if rev else 1]);m.append(me.polygons[j*w+ids[i]].material_index)
        if k!='VB / Polished looping rim':
            f.append(list(range(n*(rings-1),n*rings))[::-1 if rev else 1]);m.append(me.polygons[-1].material_index)
        retopo_r1.replace(o,[tuple(me.vertices[i].co) for i in idx],f,m,False)
    elif k=='Rakers':
        # Preserve every supported hexagon, trading the microscopic internal lip for the roughness change.
        out=[];fs=[];ms=[]
        for start in range(0,len(me.vertices),18):
            origin=len(out);sign=1 if me.vertices[start].co.x>0 else -1
            out.extend(tuple(v.co) for v in (me.vertices[start+i] for i in range(12)))
            for i in range(6):
                a=origin+i;b=origin+(i+1)%6
                fs.append([a,b,b+6,a+6][::sign]);ms.append(0)
            fs.append(list(range(origin+6,origin+12))[::sign]);ms.append(0)
        retopo_r1.replace(o,out,fs,ms,False)
    elif k in ('VB / Pivot sleeve','VB / Button face','VB / Stud brushed surround','VB / Stud outside',
               'VB / Pivot stain','VB / Pin dot','VB / Index stud','VB / Satin separation','VB / Thumb bevel'):
        w=len(me.vertices)//2
        if w>=28 and len(me.polygons)==w+2 and len(me.polygons[0].vertices)==w and len(me.polygons[1].vertices)==w:
            rows=np.array([tuple(v.co) for v in me.vertices]).reshape(2,w,3).transpose(1,0,2)
            selected=retopo_r1.simplify(rows,.019)
            n=len(selected);idx=selected+[i+w for i in selected]
            if n>=w:return
            rev=me.polygons[0].normal.x>0
            f=[list(reversed(range(n))),list(range(n,2*n))]+[[i,(i+1)%n,(i+1)%n+n,i+n] for i in range(n)]
            if rev:f=[a[::-1] for a in f]
            retopo_r1.replace(o,[tuple(me.vertices[j].co) for j in idx],f,[0]*len(f),False)

for ob in shapes:
    k=key(ob)
    if not ob.get('closed_trim',False):resample(ob,k)
    if ob.type=='CURVE':
        ob.data.bevel_resolution=0;ob.data.resolution_u=2
    for mod in ob.modifiers:
        if mod.type=='BEVEL':mod.segments=1
    retopo_r1.prepare(ob,k)
    if k.startswith(('Slide stop','Rear top','Index /')) and ob.type=='MESH':
        me=ob.data;w=len(me.vertices)//2
        if w in (44,48) and len(me.polygons)==w+2:
            indices=([j*11+i for j in range(4) for i in (0,5,10)] if w==44 else list(range(0,w,3)))
            n=len(indices)
            corners=[tuple(me.vertices[j+i].co) for j in (0,w) for i in indices]
            faces=[tuple(range(n-1,-1,-1)),tuple(range(n,n*2))]+[(j,(j+1)%n,(j+1)%n+n,j+n) for j in range(n)]
            if me.polygons[0].normal.x>0:faces=[tuple(reversed(f)) for f in faces]
            retopo_r1.replace(ob,corners,faces,[0]*len(faces),False)
    if k=='Grip   /   two-tone heel':
        # Re-sample both edges together, leaving all mitres and the two tapered tips.
        me=ob.data
        rows=np.array([tuple(p.co) for p in me.vertices]).reshape(-1,2,3)
        chosen=retopo_r1.simplify(rows,.012)
        faces=[(j,j+2,j+3,j+1) for j in range(0,2*len(chosen)-2,2)]
        if me.polygons[0].normal.x<0:faces=[tuple(reversed(f)) for f in faces]
        retopo_r1.replace(ob,rows[chosen].reshape(-1,3).tolist(),faces,[0]*len(faces))
bpy.context.view_layer.update()
dep=bpy.context.evaluated_depsgraph_get()
geo=[];recipe={}
for ob in shapes:
    k=key(ob)
    ev=ob.evaluated_get(dep)
    me=bpy.data.meshes.new_from_object(ev,depsgraph=dep)
    me.transform(ob.matrix_world)
    if ob.matrix_world.to_3x3().determinant()<0:me.flip_normals()
    me.update()
    if not me.polygons:continue
    rec=dict(bone=ob['joint'],slot=ob['section'])
    if k.startswith(('PV2 /','SM_PitViper','VB /','Rakers')) and not k.startswith('PV2 / Slide and sights / Hex drive'):
        if model.revision in ('R2','R3','R4') and ((model.revision=='R4' and k=='PV2 / Chassis') or ob.get('closed_trim',False) or k in ('PV2 / Grip frame','VB / Thumb bevel')):
            rec['method']=model.revision+' oriented surface, preserve existing loops'
        else:
            me=retopo_r1.refit(me,k,rec)
    if k.startswith('Grip   /   two-tone heel'):
        bm=bmesh.new();bm.from_mesh(me)
        if sum(f.normal.x*f.calc_center_median().x for f in bm.faces)<0:
            bmesh.ops.reverse_faces(bm,faces=list(bm.faces))
        bm.to_mesh(me);bm.free();me.update()
    rec['triangles']=len(me.loop_triangles)
    recipe[ob.name]=rec
    geo.append((ob,me))
print('DEB01 sampled geometry',len(geo),sum(r['triangles'] for r in recipe.values()),flush=True)
(output/'parts.json').write_text(json.dumps(recipe,indent=1))
palette=(json.loads((root/'Textures/atlas.json').read_text())['slots'] if '--reuse-atlas' in sys.argv and model.revision=='R1'
         else atlas.make(root,graphics,panels))
# Freeze the final render triangles and corner normals. Every triangle belongs to exactly one rigid bone.
pos=[];tri=[];norm=[];uv=[];si=[];weights=defaultdict(list);span={};names=[]
for ob,me in geo:
    k=key(ob);offset=len(pos)
    pos.extend(tuple(v.co) for v in me.vertices)
    bone=ob['joint'];slot=ob['section']
    weights[bone].extend(range(offset,len(pos)))
    normals=me.corner_normals
    span[ob.name]=[len(tri),len(tri)+len(me.loop_triangles)]
    for t in me.loop_triangles:
        m=me.materials[t.material_index].name
        n=t.normal
        tag=atlas.field(m,n,t.center,k)
        tri.append(tuple(offset+j for j in t.vertices));si.append(slot)
        for i,j in zip(t.loops,t.vertices):
            norm.append(tuple(normals[i].vector))
            uv.append(atlas.coord(m,tag,me.vertices[j].co,n,palette))
    names.append(ob.name)
print('DEB01 UV projection complete',flush=True)
# Contact occlusion sampled against the final mesh, isolated by rigid joint and interchangeable section.
# This keeps a swappable skin or moving control from printing a permanent shadow on the body.
ao=np.ones(len(pos),dtype=np.float32)
batches=defaultdict(list)
for name,(a,b) in span.items():
    rec=recipe[name];batches[rec['bone'],rec['slot']].extend(range(a,b))
xyz=np.asarray(pos);tt=np.asarray(tri);nn=np.asarray(norm).reshape(-1,3,3)
for group,ids in batches.items():
    rows=tt[ids];tree=BVHTree.FromPolygons(pos,rows.tolist(),all_triangles=True)
    average=np.zeros_like(xyz)
    np.add.at(average,rows.reshape(-1),nn[ids].reshape(-1,3))
    for j in np.unique(rows):
        d=Vector(average[j])
        if d.length<.00001:continue
        d.normalize();t=d.orthogonal().normalized();b=d.cross(t)
        p=Vector(pos[j])+.026*d
        sumhit=0
        for side in (t,b,-t,-b):
            h=tree.ray_cast(p,(d*.63+side*.777).normalized(),1.5)[3]
            if h is not None:sumhit+=1-h/1.5
        ao[j]=1-.105*sumhit
np.savez_compressed(output/'DEB01_LOD0.npz',pos=xyz,tri=tt,norm=nn,uv=np.asarray(uv),section=np.array(si),occlusion=ao,
                     **{k:np.array(v) for k,v in weights.items()})
(output/'ranges.json').write_text(json.dumps(span,indent=1))
print('DEB01 baked vertex AO',len(pos),flush=True)
