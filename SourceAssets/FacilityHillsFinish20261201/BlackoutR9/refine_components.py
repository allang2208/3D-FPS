"""Rebuild the actual static components, in metres. Keep the source split UVs on decals
and trim sheets. Convert the planar triangle soup to islands before cutting edge radii."""
import bpy,bmesh,math,re,sys
from mathutils import Vector,Matrix
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from batch import *

def export(o,key):
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active=o
    o.select_set(True)
    o.name=o.data.name=key
    bpy.ops.export_scene.fbx(filepath=str(SRC/'Meshes'/(key+'.fbx')),use_selection=True,
        axis_forward='Y',axis_up='Z',use_mesh_modifiers=False,apply_unit_scale=True,
        apply_scale_options='FBX_SCALE_NONE',mesh_smooth_type='FACE',bake_anim=False,add_leaf_bones=False)

def polish(bm,edge_width,segments,renew_uv=False):
    bm.normal_update()
    bm.faces.ensure_lookup_table()
    bmesh.ops.dissolve_degenerate(bm,dist=0.000002,edges=list(bm.edges))
    if not renew_uv:
        bmesh.ops.dissolve_limit(bm,angle_limit=.00008,verts=list(bm.verts),edges=list(bm.edges),
            delimit={'NORMAL','MATERIAL','UV','SEAM'},use_dissolve_boundaries=False)
    bm.normal_update()
    layer=bm.loops.layers.uv.verify()
    # Metric box projection for a new material island or an unwrapped-less source face.
    # Align contiguous coplanar patches to one texel grid. Existing unwraps stay intact.
    def project(f):
        a=f.normal.absolute() if hasattr(f.normal,'absolute') else [abs(x) for x in f.normal]
        k=max(range(3),key=lambda i:a[i])
        s=1 if f.normal[k]>0 else -1
        i,j=[(1,2),(0,2),(0,1)][k]
        if k==1:s=-s
        for l in f.loops:l[layer].uv=(s*l.vert.co[i]/1.25,l.vert.co[j]/1.25)
    def texture(f):
        if not f.loops:return
        p=f.loops[0][layer].uv
        if all((l[layer].uv-p).length_squared<1.e-14 for l in f.loops):project(f)
    for f in bm.faces:
        if renew_uv:project(f)
        else:texture(f)
    # Only connected hard corners. Tiny fasteners and already-rounded pipe sectors
    # do not receive another bevel. Cap by the shortest incident edge at each end.
    edges=[]
    for e in bm.edges:
        if not e.is_contiguous or not e.is_manifold:continue
        angle=e.calc_face_angle(0.)
        if angle>.69:e.smooth=False
        if not .76<angle<2.5 or e.calc_length()<edge_width*2.5:continue
        if all(v.is_manifold and all(x.calc_length()>edge_width*2.4 for x in v.link_edges) for v in e.verts):edges.append(e)
    if edges:
        bands=bmesh.ops.bevel(bm,geom=edges,offset=edge_width,segments=segments,
            profile=.52,clamp_overlap=True,affect='EDGES',loop_slide=True,harden_normals=False)
        bm.normal_update()
        for f in bands['faces']:
            f.smooth=True
            if renew_uv:project(f)
            else:texture(f)
    bmesh.ops.triangulate(bm,faces=[f for f in bm.faces if len(f.verts)>4],ngon_method='BEAUTY')
    return len(edges)

def weighted(o):
    bpy.context.view_layer.objects.active=o
    o.select_set(True)
    a=o.modifiers.new('Machined normals','WEIGHTED_NORMAL')
    a.keep_sharp=True
    a.weight=65
    bpy.ops.object.modifier_apply(modifier=a.name)

def rebuild(key,row):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.fbx_import(filepath=str(SRC/'SourceMeshes'/(key+'.fbx')),use_custom_normals=True)
    objects=[x for x in bpy.context.scene.objects if x.type=='MESH']
    if len(objects)!=1:return 'multipart'
    o=objects[0];me=o.data
    if len(me.materials)!=len(row['slots']):return 'retain section mapping'
    me.transform(o.matrix_world.copy())
    o.parent=None;o.matrix_world=Matrix.Identity(4)
    # FBX metadata varies between exporter versions. Select the proper orthogonal
    # basis from the source AABB, never translate a local pivot or stretch a mesh.
    from itertools import permutations,product
    bounds=row['bounds']
    lo=[min(v.co[i] for v in me.vertices) for i in range(3)]
    hi=[max(v.co[i] for v in me.vertices) for i in range(3)]
    candidates=[]
    for order in permutations(range(3)):
        for signs in product((1,-1),repeat=3):
            mat=Matrix([[signs[i] if order[i]==j else 0 for j in range(3)] for i in range(3)])
            if mat.determinant()<0:continue
            for scale in [1,.01,100]:
                err=max(abs(bounds[j][i]-scale*100*(1 if i!=1 else -1)*signs[i]*
                    (lo if ((signs[i]<0)^(i==1))==bool(j) else hi)[order[i]]) for j in range(2) for i in range(3))
                candidates.append((err,mat*scale))
    err,rot=min(candidates,key=lambda x:x[0])
    if err>2:return 'retain extended bounds'
    me.transform(rot.to_4x4())
    for i,slot in enumerate(o.material_slots):
        slot.material=bpy.data.materials.new('R9_slot_%02d'%i)
    if me.has_custom_normals:
        bpy.context.view_layer.objects.active=o
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    bm=bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.000009)
    if not bm.faces:bm.free();return 'empty'
    masonry=re.search('floor|shell|wall|column|slab|paving|structure|roof|platform|stair|support|base',key,re.I)
    fine=re.search('pipe|rail|cable|vent|wire|grid|equipment|grate|hardware|truss|frame|chair|cart|rack|ladder',key,re.I)
    width=.00115 if fine else .004 if masonry else .002
    amount=polish(bm,width,1 if row['triangles']>3000 else 2)
    if not amount and len(bm.faces)>row['triangles']*.98:
        bm.free();return 'retain curved source'
    bm.to_mesh(me);bm.free();me.update()
    weighted(o)
    export(o,key)
    bpy.ops.wm.save_as_mainfile(filepath=str(SRC/'Components'/(key+'.blend')),compress=True)
    return dict(**row,bevel_edges=amount,radius_mm=width*1000,uv_channels=len(me.uv_layers))

if __name__=='__main__':
    (SRC/'Components').mkdir(exist_ok=True)
    (SRC/'Meshes').mkdir(exist_ok=True)
    rows=read(BATCH/'input_meshes.json')
    ledger=BATCH/'components.json'
    results=read(ledger) if ledger.exists() else {}
    for key,row in rows.items():
        if key in results:continue
        results[key]=rebuild(key,row)
        if len(results)%10==0:write(ledger,results)
    write(ledger,results)
    print('Blackout hard surfaces',sum(isinstance(x,dict) for x in results.values()),'of',len(results))
