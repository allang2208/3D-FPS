"""RL-01: derive two constrained tessellations from the exact accepted construction.
High detail solids feed the transfer cage. No scene render and no engine operations."""
from pathlib import Path
import bpy,sys,re,numpy as np,json,bmesh,math,os
from mathutils import Matrix
dst,tmp=[Path(p).resolve() for p in sys.argv[sys.argv.index('--')+1:][:2]]
recipe=Path(__file__).with_name('concept.py')
high=dst.parent/'Concept_R1'/'RL01_concept.blend'
bpy.ops.wm.open_mainfile(filepath=str(high),load_ui=False,use_scripts=False)
r3=os.environ.get('RL01_BUILD','R2')=='R3'
if r3:
    sys.dont_write_bytecode=True
    sys.path.insert(0,str(recipe.parent))
    from detail_r3 import install
    install(True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(tmp/'RL01_High_R3.blend'),relative_remap=False,compress=True)
def stem(o):return re.sub(r'\.\d+$','',o.name)
def kind(o):
    return int(o.users_collection[0].name[:2])
def decal(o):
    return (kind(o)==4 or stem(o) in {'Bore','Countersink','Six lobe  /  captive','Witness','Pointer','Dial • tick','Print','Power','Bezel notch','Milled grip floor','Relief','Slot floor','Recess','Shoe grip','Tail grip','Key ridge','Tread'} or o.name.startswith('Etch'))
def extract(o,dep):
    ev=o.evaluated_get(dep)
    m=ev.to_mesh()
    m.calc_loop_triangles()
    nv=len(m.vertices);nt=len(m.loop_triangles)
    v=np.empty(nv*3,'f');faces=np.empty(nt*3,'i');idx=np.empty(nt,'i')
    m.vertices.foreach_get('co',v);m.loop_triangles.foreach_get('vertices',faces)
    m.loop_triangles.foreach_get('material_index',idx)
    codes=np.array([int(mt.name[:2]) if mt else 1 for mt in m.materials],np.int16)
    mat=codes[idx]
    vert=v.reshape(-1,3);fac=faces.reshape(-1,3)
    mtx=np.array(ev.matrix_world,dtype='f')
    vert=vert@mtx[:3,:3].T+mtx[:3,3]
    cl=np.empty(len(m.loops)*3,'f');imap=np.empty(nt*3,'i')
    m.corner_normals.foreach_get('vector',cl);m.loop_triangles.foreach_get('loops',imap)
    no=(cl.reshape(-1,3)[imap]@np.linalg.inv(mtx[:3,:3])).reshape(-1,3,3)
    no/=np.maximum(np.linalg.norm(no,axis=2,keepdims=True),1e-9)
    ev.to_mesh_clear()
    return vert,fac,mat,no
def dump(highest):
    bpy.context.view_layer.update()
    dep=bpy.context.evaluated_depsgraph_get()
    V=[];F=[];M=[];N=[];I=[];tags=[];nv=0
    # The first 67 part IDs stay aligned with the original shell and material masks.
    for o in sorted(bpy.context.scene.objects,key=lambda a: stem(a) in {'Crown tread','Plunger tread','Recessed socket'}):
        if o.type not in ('MESH','FONT') or kind(o) not in (2,3,4,5,6,7):continue
        if not highest and decal(o):continue
        v,f,m,n=extract(o,dep)
        V.append(v);F.append(f+nv);M.append(m);N.append(n)
        I.append(np.full(len(f),len(tags),'i'));nv+=len(v)
        tags.append((o.name,kind(o),decal(o),list(o.get('lathe',[]))))
    loc=tmp/('high' if highest else 'low')
    loc.with_suffix('.json').write_text(json.dumps(tags))
    np.savez(loc.with_suffix('.npz'),p=np.concatenate(V),f=np.concatenate(F),m=np.concatenate(M),n=np.concatenate(N),i=np.concatenate(I))
    print(loc.name,len(tags),nv,sum(map(len,F)),flush=True)
dump(True)
# Reuse procedural limits and feature profiles, with radial samples fitted to each optical radius.
s=recipe.read_text(encoding='utf-8-sig').split('# Studio, fixed')[0]
s=s.replace('v.segments=segments','v.segments=(2 if b>=.2 else 1)').replace('if b>0:', 'if b>=.088:')
s=s.replace('r,k=6','r,k=3')
s=s.replace('return extr(name,ax,circle(u,v,r,n),d,e,mat,b)', 'return extr(name,ax,circle(u,v,r,min(n,48 if r>6 else 32 if r>2 else 20)),d,e,mat,b)')
s=s.replace('for d,r in profile3:', 'n=min(n,48 if max(q[1] for q in profile3)>6 else 32)\n    for d,r in profile3:')
s=s.replace('circle(0,0,r,144)','circle(0,0,r,48)').replace('circle(0,0,5.48,144)','circle(0,0,5.48,48)')
s=s.replace('[.06,.48,1.1,1.6,2.14,2.6,3.1,3.6,4.1,4.6,4.9,5.28,5.48]','[.48,1.6,2.6,3.6,4.6,5.48]')
# Shell booleans and active cut profiles stay present. Avoid subpixel bevel loops on knurl faces.
s=s.replace("return extr(name,ax,pts,d,e,mat,b)","return extr(name,ax,pts,d,e,mat,0)")
s=s.replace("return finish(o,b)\ndef ring","o['lathe']=[ax,u,v,n,len(profile3)]"+chr(10)+"    return finish(o,0)"+chr(10)+"def ring")
s=s.replace("return extr(name,ax,pts,d,e,mat,0)","ob=extr(name,ax,pts,d,e,mat,0)"+chr(10)+"    ob['lathe']=[ax,u,v,len(pts),0]"+chr(10)+"    return ob")
scope={'__file__':str(recipe)}
exec(compile(s,str(recipe),'exec'),scope)
if r3:install(False)
dump(False)
