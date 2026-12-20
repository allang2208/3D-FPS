"""BL-01. Use the exact selected R1b scene. Keep the relieved and undercut hardware in 3D."""
from pathlib import Path
import bpy,sys,json,math,re,bmesh,os,numpy as np
from mathutils import Vector
sys.dont_write_bytecode=True
dst,tmp=[Path(v).resolve() for v in sys.argv[sys.argv.index('--')+1:][:2]]
rl=Path(__file__).resolve().parents[2]/'RedLaser_20261219'
bpy.ops.wm.open_mainfile(filepath=str(dst.parent/'Concept_R1b'/'BL01_Concept.blend'),load_ui=False,use_scripts=False)
bpy.context.preferences.filepaths.save_version=0
scene=bpy.context.scene
ob=bpy.data.objects['BL-01  /  Faceted stencil']
ob.hide_render=ob.hide_viewport=False
bpy.data.objects.remove(bpy.data.objects['BL-01  /  Noto Sans SC Bold'],do_unlink=True)
for c in list(scene.collection.children):
    if c.name[:2] in ('00','07','08'):
        for o in list(c.objects):bpy.data.objects.remove(o,do_unlink=True)
        bpy.data.collections.remove(c)
scene.render.use_compositing=False;scene.compositing_node_group=None
scene['Inscription']='B  /  custom chamfered stencil, baked from the selected native solid'
scene['concept']='BL-01 • finished source, gold silk effect excluded'
bpy.ops.wm.save_as_mainfile(filepath=str(dst/'BL01_High.blend'),relative_remap=False,compress=True)
def stem(o):return re.sub(r'\.\d+$','',o.name)
def kind(o):return int(o.users_collection[0].name[:2])
def decal(o):
    label=stem(o)
    if kind(o)==3:
        # Preserve the three layers of the sun and 32 separate tapered rays.
        return label.startswith(('Circle','Cardinal facet','Hour','Sun • needle','Sun • rosette','Sun • inner','Pilot','Trailing','Guidestar','Short needle'))
    return label.startswith(('Lens • spanner','Flush longitudinal','Witness','Rotation index','Pressure pad • star','Pilot','BL-01','Shoe • cut','Gill • shadow'))
lib=(rl/'model.py').read_text(encoding='utf8')
bits=lib[lib.index('def extract('):lib.index('# Reuse procedural')]
bits=bits.replace('int(mt.name[:2]) if mt else 1','int(mt.name[3:5]) if mt else int(m.materials[0].name[3:5])')
exec(compile(bits,str(rl/'model.py'),'exec'))
def rebuild(o,verts,faces,indices=None,angle=.52):
    previous=o.data
    data=bpy.data.meshes.new(o.name)
    data.from_pydata(verts,[],faces);data.update()
    for mat in previous.materials:data.materials.append(mat)
    if indices is not None:
        for p,i in zip(data.polygons,indices):p.material_index=i
    bm=bmesh.new();bm.from_mesh(data)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    for f in bm.faces:f.smooth=True
    for e in bm.edges:
        e.smooth=e.is_manifold and e.calc_face_angle(0)<angle
    bm.to_mesh(data);bm.free()
    o.data=data
def sample(o,k,m,n,closed=True,rows=None,axis=0):
    rows=rows or list(range(m))
    vert=[tuple(o.data.vertices[j*k+round(l*k/n)].co) for j in rows for l in range(n)]
    faces=[(j*n+i,j*n+(i+1)%n,(j+1)%len(rows)*n+(i+1)%n,(j+1)%len(rows)*n+i) for j in range(len(rows)-int(not closed)) for i in range(n)]
    if not closed:faces.extend([list(range(n-1,-1,-1)),list(range(len(vert)-n,len(vert)))])
    rebuild(o,vert,faces)
    if closed:o['lathe']=[float(axis),0.,0.,float(n),float(len(rows))]
def screw(o):
    N=48
    raw=np.array([tuple(v.co) for v in o.data.vertices]).reshape(12,N,3)
    ax=int(np.argmin(np.ptp(raw[0],axis=0)))
    radius=float(np.linalg.norm(raw[0,0]-raw[0].mean(0))/1.023)
    n=36 if radius>1.9 else 24
    v=raw[:,::2,:] if n==24 else raw[:,[round(i*N/n) for i in range(n)],:]
    seq=[0,1,3,0,2,0,1,3,1,0,2,2]
    f=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(11) for i in range(n)]
    f.extend([list(range(n-1,-1,-1)),list(range(11*n,12*n))])
    idx=[seq[j//n] for j in range(n*11)]+[2,2]
    o.modifiers.clear();rebuild(o,v.reshape(-1,3).tolist(),f,idx,.42)
    o['lathe']=[-1.,float(n),radius,1.,float(ax)]
def simplify(o):
    k=stem(o);nv=len(o.data.vertices)
    for m in o.modifiers:
        if m.type=='BEVEL':
            if m.width<.085:m.show_viewport=False
            else:m.segments=2 if m.width>.20 else 1
    if k.startswith('Stepped captive'):
        screw(o);return
    if k.startswith(('Aurum •','Fine polished','Front recess','Heel • champagne','Nose • armour','Knife bevel')):
        # Treat octagonal trim as a turned profile with eight unequal edges.
        o.modifiers.clear()
        o['lathe']=[0.,0.,0.,8.,4.]
        return
    if k in ('Wheel • 52 flutes','Zero wheel • knurl'):
        o.modifiers.clear()
        o['lathe']=[0. if k.startswith('Wheel') else 2.,0.,0.,float(nv//2),0.]
        return
    if k=='Glass • amber meniscus':
        sample(o,144,14,64,False,[0,2,4,6,8,9,11,12,13])
        o['cylinder']=0
        return
    if nv==512 or (nv==1120 and k.startswith('Double lip')):
        ax=1 if kind(o)==3 or 'Shoe' in k else 2 if k.startswith(('Zero','Power')) else 0
        o.modifiers.clear()
        sample(o,128 if nv==512 else 160,4 if nv==512 else 7,56 if ax==0 else 36,axis=ax)
        return
    if nv in (192,128) and k not in ('Cap • inset ridge',):
        ax=1 if kind(o)==3 else (2 if k.startswith('Zero wheel') else 0)
        sample(o,nv//2,2,56 if ax==0 and nv==192 else 40,False,axis=ax)
        o['cylinder']=ax
    if k.startswith(('Gilded ray','Cardinal ray')):
        o.modifiers.clear()
        # A single continuous blade-shaped UV shell for each chased gold facet.
        o['lathe']=[-3.,float(nv//4),0.,0.,0.]
    if k in ('Tail key • real traction','Grip rib • rounded'):
        for m in o.modifiers:
            if m.type=='BEVEL':m.segments=2
    if k in ('Isolation gasket','Lower gilt reveal','Side escutcheon','Tail shield','Faceted sealed capsule','Cap • inset ridge','Machined clamp','Saddle • base','Obsidian cowl'):
        # Keep boolean edges around the real bores and simplify flat internal coplanar loops only.
        bm=bmesh.new();bm.from_mesh(o.data)
        bmesh.ops.dissolve_limit(bm,angle_limit=math.radians(.02),verts=list(bm.verts),edges=list(bm.edges),delimit={'NORMAL','MATERIAL'})
        bm.to_mesh(o.data);bm.free();o.data.update()
for o in list(scene.objects):
    if o.type=='MESH' and kind(o)>1 and not decal(o):simplify(o)
dump(False)
(tmp/'axis.json').write_text(json.dumps({o.name:int(o['cylinder']) for o in scene.objects if 'cylinder' in o}))
