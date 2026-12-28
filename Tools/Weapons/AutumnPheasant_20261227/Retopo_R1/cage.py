"""Retain the exact 725 bind frame. Rebuild pad/seal/fastener edge loops from authored sections."""
import sys, bpy, bmesh, math, re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths_r import *
import numpy as np
from mathutils import Matrix,Vector
sys.path.insert(0,str(HERE.parent/'Stock_R1'))
from palette import FINISH
from collections import defaultdict
def rings(label,n):
    # Keep the two radiused shoulders on every trim layer, with fewer planar cap rings.
    if n==8512:
        keep=[0,5,11,17,23,27,30,31,32,33,35,37,38,40,42,43,44,45,48,52,58,64,70,75]
        dense=label in ['Swept overmould','Heel rim','Satin load plate']
        return 112,keep,80 if dense else 56
    if label=='Shoulder chevron':return 18,[0,1,3,5,8,11,14,17,20,22,24,27,30,33,36,39,41,43,44],12
    if label=='Mould parting':return 10,list(range(0,125,3))+[124],8
    if label in ['Counterbore','Turned trim','Dished seat','Broached drive']:
        return 72,list(range(n//72)),36 if label=='Broached drive' else 24
    if label=='Sculpted grip back':return 92,sorted({0,1,3,172,174,175,*range(5,172,4)}),64
    if label=='Recessed satin leaf':return 90,[0,1,2,3,4,8,15,23,29,32],60
    if label in ['Rolled escutcheon','Champagne outline']:return 90,list(range(n//90)),60
    if label=='Continuous back trim':return 10,list(range(0,76,4))+[76],8
    if n==640 and label in ['Throat','Shoulder lip','Coupling neck','Collar bezel','Engraved line','Shaft','Satin sleeve','Witness ring','Shaft shoulder','Datum ring','Shoulder step']:
        return 64,list(range(10)),36
def rebuild(src,recipe):
    step,rows,radial=recipe
    assert len(src.vertices)==step*(rows[-1]+1)
    assert len(src.polygons[-1].vertices)==step,(src.name,len(src.polygons[-1].vertices),step)
    pick=[round(j*step/radial) for j in range(radial)]
    pts=[src.vertices[r*step+j].co.copy() for r in rows for j in pick]
    faces=[];slots=[]
    for i,row in enumerate(rows[:-1]):
        for j,angle in enumerate(pick):
            a=i*radial+j;b=i*radial+(j+1)%radial
            faces.append((a,b,b+radial,a+radial))
            slots.append(src.polygons[row*step+angle].material_index)
    faces.extend([tuple(reversed(range(radial))),tuple(range(len(pts)-radial,len(pts)))])
    slots.extend([src.polygons[-2].material_index,src.polygons[-1].material_index])
    raw=bpy.data.meshes.new(src.name+' • retopology')
    raw.from_pydata(pts,[],faces)
    for m in src.materials:raw.materials.append(m)
    raw.polygons.foreach_set('material_index',np.array(slots,'i'))
    bm=bmesh.new();bm.from_mesh(raw)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    for f in bm.faces:f.smooth=True
    for e in bm.edges:e.smooth=e.calc_face_angle(0)<.63
    bm.to_mesh(raw);bm.free();raw.update()
    return raw
def reduce_part(src,ratio,label):
    # Triangle donors only. Hold UV borders, steel/rubber boundaries and sharp ridges
    # at higher cost. Unmodified donor remains the projection surface.
    o=bpy.data.objects.new('detail budget',src.copy());bpy.context.scene.collection.objects.link(o)
    group=o.vertex_groups.new(name='Field')
    bm=bmesh.new();bm.from_mesh(o.data);bm.verts.index_update()
    pin=set();trim=set();seam=set()
    uv=bm.loops.layers.uv.active
    for e in bm.edges:
        a,b=e.verts
        if len(e.link_faces)!=2:
            pin.update([a.index,b.index]);continue
        f,g=e.link_faces
        if f.material_index!=g.material_index:pin.update([a.index,b.index])
        elif e.calc_face_angle(0)>.49:trim.update([a.index,b.index])
        elif uv:
            l,k=e.link_loops
            if l.vert!=k.vert:k=k.link_loop_next
            if (l[uv].uv-k[uv].uv).length>.0002:seam.update([a.index,b.index])
    bm.free()
    group.add(list(range(len(src.vertices))),1.,'REPLACE')
    if seam: group.add(list(seam),.28,'REPLACE')
    if trim: group.add(list(trim),.15,'REPLACE')
    if pin: group.add(list(pin),.035,'REPLACE')
    d=o.modifiers.new('Feature weighted field','DECIMATE')
    d.ratio=ratio;d.use_collapse_triangulate=True;d.vertex_group=group.name;d.vertex_group_factor=.00005
    dg=bpy.context.evaluated_depsgraph_get()
    new=bpy.data.meshes.new_from_object(o.evaluated_get(dg),depsgraph=dg)
    bpy.data.objects.remove(o,do_unlink=True)
    print(label,len(src.loop_triangles),len(new.loop_triangles),len(pin),len(trim),len(seam),flush=True)
    return new
def fetch(coll,k,n,dtype):
    t=np.empty(len(coll)*n,dtype)
    coll.foreach_get(k,t)
    return t.reshape(-1,n) if n>1 else t
def furniture(src,me):
    # Use the master's extents to lock UV0 grain phase between the two versions.
    xyz=fetch(src.vertices,'co',3,'f')
    dims=np.maximum(np.ptp(xyz,axis=0),1.e-8)
    pos=(fetch(me.vertices,'co',3,'f')-xyz.min(0))/dims
    idx=fetch(me.loops,'vertex_index',1,'i')
    u=np.empty((len(idx),2),'f')
    bands=[]
    for mat in me.materials:
        nm=mat.name.split('|')[-1].split('.')[0].strip() if mat else FINISH[0][0]
        bands.append(next(x[-2:] for x in FINISH if x[0]==nm))
    for f in me.polygons:
        low,high=bands[f.material_index]
        a,b=[(1,2),(0,2),(0,1)][np.argmax(np.abs(f.normal[:]))]
        start=f.loop_start;sl=slice(start,start+f.loop_total)
        u[sl,0]=.012+min(.971,dims[a]*7.4)*pos[idx[sl],a]
        u[sl,1]=(low+14+(high-low-28)*min(1.,dims[b]*3900/(high-low)*6.4)*pos[idx[sl],b])/4096
    return u
def chunk(key,name,raw,m,slot,M,num):
    if slot=='trim':
        u=furniture(raw,m);slot=2 if key=='Xuanyu' else 4
    else:
        u=fetch(m.uv_layers.active.data,'uv',2,'f')
    ids=fetch(m.polygons,'material_index',1,'i')
    if slot=='collar':
        bands=np.array([0,1536,2048,2560,3328,3712,4096])
        loc=np.array([int(t.name.split('/')[1].strip().split(' ')[0])-1 for t in m.materials])
        ix=np.repeat(loc[ids],fetch(m.polygons,'loop_total',1,'i'))
        u[:,0]=u[:,0]*(.24 if 'saddle' in name else .74)+(.752 if 'saddle' in name else .008)
        u[:,1]=(bands[ix]+8+u[:,1]*(np.diff(bands)[ix]-16))/4096
        slot=0
    m.transform(M);m.update();m.calc_loop_triangles()
    v=fetch(m.vertices,'co',3,'f')
    t=fetch(m.loop_triangles,'vertices',3,'i')
    l=fetch(m.loop_triangles,'loops',3,'i')
    pid=fetch(m.loop_triangles,'polygon_index',1,'i')
    mats=ids[pid]+1 if slot=='QR' else np.full(len(t),slot,'i')
    n=fetch(m.corner_normals,'vector',3,'f')[l]
    return dict(v=v,f=t,n=n,uv=u[l],mat=mats,g=np.full(len(t),num,'i'))
def gather(chunks):
    out={};offset=0
    for record in chunks:
        record['f']+=offset;offset+=len(record['v'])
    for k in chunks[0]:out[k]=np.concatenate([x[k] for x in chunks])
    a,b,c=out['v'][out['f']].transpose(1,0,2)
    cross=np.cross(b-a,c-a)
    span=np.maximum.reduce([np.linalg.norm(p,axis=1) for p in [b-a,c-a,b-c]])
    area=np.linalg.norm(cross,axis=1)
    keep=area>span*np.where(span>.02,.000004,.00000018)
    for k in out:
        if k!='v':out[k]=out[k][keep]
    used,fi=np.unique(out['f'],return_inverse=True)
    out['v']=out['v'][used];out['f']=fi.astype('i').reshape(-1,3)
    n=out['n'];face=(cross[keep]/area[keep,None])[:,None,:]
    out['n']=np.where((np.sum(n*face,axis=-1,keepdims=True)>.005),n,face)
    u=out['uv'];a,b,c=u.transpose(1,0,2);ab=b-a;ac=c-a
    wrong=np.abs(ab[:,0]*ac[:,1]-ab[:,1]*ac[:,0])<np.maximum(1.e-12,1.e-5*np.linalg.norm(ab,axis=1)*np.linalg.norm(ac,axis=1))
    u[wrong]=np.mean(u[wrong],axis=1,keepdims=True)+np.array([[-1,-1],[1,-1],[0,1]])*.55/4096
    return out
def process(key):
    rear=key!='BL01'
    bpy.ops.wm.open_mainfile(filepath=str(stock/'725_Rears.blend' if rear else A/'Fittings_R1/AP725_Fittings.blend'),load_ui=False)
    sc=bpy.context.scene
    if rear:
        groups=['xuanyu'] if key=='Xuanyu' else ['all common','fitted seat','qr_performance']
        obs=[o for o in sc.objects if o.type=='MESH' and o.get('APX2_rear') in groups]
        T=Matrix(read(A/'Game_R1/Source/matrix.json')['T'])
    else:
        obs=[o for k in ['Collar','BL01'] for o in bpy.data.collections['AP7 | '+k].objects if o.type=='MESH']
        data=read(A/'Fittings_R1/Fittings.json');scale=data['art_scale']
        origin=Vector(read(A/'R6/Rig.json')['points'][data['joint']])
        T=Matrix.Diagonal((-scale,-scale,scale,1))@Matrix.Translation(-origin)
    for o in obs:o.animation_data_clear();o.hide_viewport=False;o.hide_set(False);o.hide_render=False
    bpy.context.view_layer.update()
    high=[];low=[];parts=[]
    for num,o in enumerate(obs):
        base=o.name.split('.')[0].split(' • ')[-1]
        dg=bpy.context.evaluated_depsgraph_get()
        M=T@o.matrix_world
        raw=bpy.data.meshes.new_from_object(o.evaluated_get(dg),preserve_all_data_layers=True,depsgraph=dg)
        for j,t in enumerate(raw.materials):
            if t is None and j<len(o.data.materials):raw.materials[j]=o.data.materials[j]
        slot='trim';recipe=None;ratio=None
        if not rear:
            if o.name.startswith('SM_BL01'):slot=1;ratio=.307
            else:slot='collar';ratio=.297 if 'saddle' not in o.name else .292
        elif o.name.startswith(('01 • Circassian','725 • Walnut palm')):slot=0
        elif o.name.startswith('22 • Grip cap'):slot=1
        elif base=='03 / SM_PerformanceStock':
            slot='QR';ratio=.101
            with bpy.data.libraries.load(str(ROOT/'SourceAssets/Super90CommonStocks20261013/qr_performance_Editable.blend'),link=False) as (_,link):
                link.objects=['SM_PerformanceStock']
            ref=link.objects[0].data;raw.materials.clear()
            for mat in ref.materials:raw.materials.append(mat)
            raw.polygons.foreach_set('material_index',fetch(ref.polygons,'material_index',1,'i'))
        else:
            recipe=rings(base,len(raw.vertices))
            if base=='Crescent yoke':ratio=.61
            if not recipe and len(o.modifiers) and any(m.type=='BEVEL' for m in o.modifiers):
                for m in o.modifiers:
                    if m.type=='BEVEL':m.segments=2
                bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get()
                light=bpy.data.meshes.new_from_object(o.evaluated_get(dg),depsgraph=dg)
            else:light=None
        if recipe:light=rebuild(raw,recipe)
        elif ratio:light=reduce_part(raw,ratio,base)
        elif slot!='trim' or light is None:light=raw.copy()
        low.append(chunk(key,o.name,raw,light,slot,M,num))
        high.append(chunk(key,o.name,raw,raw,slot,M,num))
        parts.append(dict(name=o.name,group=num,original=len(high[-1]['f']),candidate=len(low[-1]['f']),method='profile' if recipe else 'constrained' if ratio else 'bevel' if len(low[-1]['f'])!=len(high[-1]['f']) else 'retained'))
    write(W/(key+'-parts.json'),parts)
    for tag,items in [('hi',high),('lo',low)]:
        d=gather(items)
        print(key,tag,len(d['f']),np.bincount(d['mat']),d['v'].min(0),d['v'].max(0),flush=True)
        np.savez(W/(key+'-'+tag+'.npz'),**d)
for key in (sys.argv[sys.argv.index('--')+1:] or ['Xuanyu','BL01','QR']):process(key)
