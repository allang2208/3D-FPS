"""Build offline LOD meshes from the same immutable indices. Parts, UV islands, hard edges and joints stay separate."""
from pathlib import Path
import sys,json,re,math
import bpy,bmesh
from mathutils import Vector,Matrix,Euler
import numpy as np
from collections import Counter
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from model import root,slots,revision
base=root/'GameMesh'
meta=json.loads((base/'parts.json').read_text())
ranges=json.loads((base/'ranges.json').read_text())
with np.load(base/'DEB01_LOD0.npz') as src:
    V=src['pos'];N=src['norm'];UV=src['uv'].reshape(-1,3,2);F=src['tri'];M=src['section'];AO=src['occlusion']
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
sc=bpy.context.scene
sc['asset']=f'DEB-01 | {revision} | Game mesh. LOD sets are alternatives.'
sc.view_settings.view_transform='Khronos PBR Neutral'
sc.world=bpy.data.worlds.new('Studio environment')
sc.world.color=(.26,.26,.26)
imgs=[]
for label in ('BC','ORM','N'):
    image=bpy.data.images.load(str(root/'Textures'/('T_DEB01_'+label+'.tga')))
    if label!='BC':image.colorspace_settings.name='Non-Color'
    image.pack();imgs.append(image)
def material(name):
    mat=bpy.data.materials.new(name);mat.use_nodes=True
    nt=mat.node_tree
    def node(which,x,y):
        n=nt.nodes.new('ShaderNode'+which);n.location=(x,y);return n
    link=nt.links.new
    bs=nt.nodes.get('Principled BSDF')
    bs.location=(580,350)
    nt.nodes.get('Material Output').location=(940,350)
    base,orm,normal=[node('TexImage',-1070,y) for y in (750,380,-60)]
    for i,m in enumerate([base,orm,normal]):m.image=imgs[i]
    attr=node('VertexColor',-700,890);attr.layer_name='Contact'
    ao=node('SeparateColor',-696,390);link(orm.outputs[0],ao.inputs[0])
    tint=base.outputs[0]
    for i,k in enumerate((attr.outputs[0],ao.outputs[0])):
        mul=node('MixRGB',-385+i*240,745);mul.blend_type='MULTIPLY';mul.inputs[0].default_value=.77
        link(tint,mul.inputs[1]);link(k,mul.inputs[2]);tint=mul.outputs[0]
    link(tint,bs.inputs['Base Color']);link(ao.outputs[1],bs.inputs['Roughness']);link(ao.outputs[2],bs.inputs['Metallic'])
    sep=node('SeparateColor',-697,-81);link(normal.outputs[0],sep.inputs[0])
    rev=node('Math',-461,-188);rev.operation='SUBTRACT';rev.inputs[0].default_value=1.;link(sep.outputs[1],rev.inputs[1])
    comb=node('CombineColor',-224,-81)
    for i,s in enumerate((sep.outputs[0],rev.outputs[0],sep.outputs[2])):link(s,comb.inputs[i])
    normalmap=node('NormalMap',100,-71);link(comb.outputs[0],normalmap.inputs['Color']);link(normalmap.outputs[0],bs.inputs['Normal'])
    return mat
mats=[material(s) for s in slots]
if revision in ('R3','R4'):
    if revision=='R4':import rear_tab_r4 as controls
    else:import rear_tab_r3 as controls
    control_palette=json.loads((root/'Textures/atlas.json').read_text())['slots']
def last_level(name):
    if revision in ('R3','R4') and name.startswith(('DEB / Inner roll','DEB / Upper roll')):return 1
    # Drop only artwork laid over a solid base. No deletions from the back wall, sight, or protective return.
    if name.startswith(('Rakers','VB / Wing grooves','VB / Micro ridges','VB / Wing glint','VB / Pin dot',
                        'VB / Diamond reflection','Rear top   /   hash','VB / Index deboss','Index /',
                        'Index   /','VB / Bow outline','Slide stop','DEB / Window ferrule','Grip accent',
                        'PV2 / Slide and sights / Hex drive','Rear top   /   longitudinal tick')):return 0
    if name.startswith(('DEB / Conformal','VB / Polished','VB / Satin separation','VB / Top satin',
                        'VB / Wing shoulder','VB / Rear inlay','VB / Thumb bevel','VB / Rear graphite',
                        'VB / Wing knurl','VB / Concentric pivot inset','VB / Satin track','VB / Light falloff',
                        'VB / Stud','VB / Pivot stain','VB / End key','VB / Dark core',
                        'PV2 / Slide and sights / Seat','PV2 / Slide and sights / Head','PV2 / Skeleton hammer / Flute',
                        'DEB / Nickel gauge','VB / Fender','VB / Wing satin','VB / Button face','VB / Reverse medallion')):return 1
    if name.startswith(('VB / Bow','VB / Concentric','VB / Diamond','VB / Pivot sleeve','R4 / Satin','VB / Index',
                        'Rear top','DEB / Upper ferrule','DEB / Palm ferrule','VB / Housing','VB / Window',
                        'VB / Top inlay','VB / Thin shoe','VB / Top satin')):return 2
    return 3

def make_mesh(name,vids,tris,uv,normal,slot,occlusion):
    me=bpy.data.meshes.new(name)
    me.from_pydata(vids,[],tris,shade_flat=False)
    me.materials.append(mats[slot])
    me.update()
    tex=me.uv_layers.new(name='UVMap')
    tex.data.foreach_set('uv',np.asarray(uv,dtype=np.float32).ravel())
    col=me.color_attributes.new(name='Contact',type='FLOAT_COLOR',domain='POINT')
    buf=np.ones((len(vids),4),dtype=np.float32);buf[:,:3]=occlusion[:,None]
    col.data.foreach_set('color',buf.ravel())
    me.normals_split_custom_set(np.array(normal).reshape(-1,3).tolist())
    return me

def lower(source,key,n,hidden):
    if revision in ('R3','R4') and key in ('DEB / Ceramic saddle','DEB / Round heel pad','DEB / Low swept tab'):
        return controls.distant(source,key,n,control_palette)
    # Simplify only triangles in a single part and chart. Keep hard cuts, UV breaks and boundaries.
    if key.startswith(('Viper   /   rear saddle','DEB / Enclosed nose','DEB / Continuous white',
                       'DEB / Dark return','DEB / Smoked display','DEB / Seam','Chine','Grip   /   two-tone')):
        return source
    if revision in ('R2','R3','R4') and key=='PV2 / Grip frame':return source
    if len(source.polygons)<115 or key.startswith(('VB /','DEB /','R4 /')):return source
    bm=bmesh.new();bm.from_mesh(source);bm.normal_update()
    boundary=set()
    uv=bm.loops.layers.uv.active
    for e in bm.edges:
        if not e.is_manifold or e.calc_face_angle(0)>.67 or not e.smooth or e.seam:
            boundary.update(v.index for v in e.verts);continue
        la,lb=e.link_loops
        for v in e.verts:
            a=(la if la.vert==v else la.link_loop_next)[uv].uv
            b=(lb if lb.vert==v else lb.link_loop_next)[uv].uv
            if (a-b).length>1e-6:boundary.add(v.index)
    bm.free()
    interior=[j for j in range(len(source.vertices)) if j not in boundary]
    if len(interior)<40:return source
    work=bpy.data.objects.new('Part simplification',source.copy());sc.collection.objects.link(work)
    sel=work.vertex_groups.new(name='Internal')
    sel.add(interior,1.,'REPLACE')
    modifier=work.modifiers.new('LOD interior','DECIMATE')
    modifier.vertex_group=sel.name;modifier.vertex_group_factor=1000
    modifier.use_collapse_triangulate=True
    modifier.ratio=max((.735,.46,.24)[n-1],1-.85*len(interior)/len(source.vertices))
    dep=bpy.context.evaluated_depsgraph_get()
    result=bpy.data.meshes.new_from_object(work.evaluated_get(dep),depsgraph=dep)
    bpy.data.objects.remove(work,do_unlink=True)
    # Perimeter-preserving fallback is part of the simplifier, including all UV seam endpoints.
    retained={tuple(v.co) for v in result.vertices}
    if any(tuple(source.vertices[i].co) not in retained for i in boundary):
        bpy.data.meshes.remove(result);return source
    return result
# Share immutable section meshes across levels. Separate collections for working in Blender.
containers=[]
for lv in range(4):
    layer=bpy.data.collections.new('LOD%d  |  DEB-01'%lv)
    sc.collection.children.link(layer)
    containers.append(layer)
counts=[Counter() for i in range(4)]
groups=[{} for c in containers]
pieces={}
for name,(start,end) in ranges.items():
    k=re.sub(r'\.\d+$','',name)
    slot=meta[name]['slot'];bone=meta[name]['bone']
    used,ids=np.unique(F[start:end].reshape(-1),return_inverse=True)
    source=make_mesh(name,V[used].tolist(),ids.reshape(-1,3).tolist(),UV[start:end],N[start:end],slot,AO[used])
    pieces[name]=[]
    for i in range(last_level(k)+1):
        me=source if i==0 else lower(source,k,i,None)
        amount=len(me.loop_triangles)
        counts[i][slots[slot]]+=amount;pieces[name].append(amount)
        if bone not in groups[i]:
            grp=bpy.data.collections.new('LOD%d | '%i+bone)
            groups[i][bone]=grp
            containers[i].children.link(grp)
        obj=bpy.data.objects.new('L%d | '%i+name,me)
        groups[i][bone].objects.link(obj)
        obj['joint']=bone;obj['slot']=slot
        obj.vertex_groups.new(name=bone).add(list(range(len(me.vertices))),1.,'REPLACE')
    if k=='DEB / Enclosed nose':print('DEB01 sections assembled',flush=True)
for c in containers[1:]:
    c.hide_render=True;c.hide_viewport=True
sc.unit_settings.system='NONE'
sc['directions']='Use Material Preview. Show only one LOD collection at a time. Spaces and part transforms match Master.'
sc['credit']='D_U | Low Poly TTI JW4 Pit Viper 2011 | CC BY 4.0 | FPSGAME DEB-01 derivative'
for screen in bpy.data.screens:
    for a in screen.areas:
        if a.type!='VIEW_3D':continue
        s=a.spaces.active;s.clip_end=5000;s.overlay.show_overlays=False
        s.shading.type='MATERIAL'
        s.region_3d.view_rotation=(Vector((490,-214,157))).to_track_quat('Z','Y')
        s.region_3d.view_location=(0,-43.24,-25);s.region_3d.view_distance=248;s.region_3d.view_perspective='ORTHO'
bpy.data.orphans_purge(do_local_ids=True,do_linked_ids=False,do_recursive=True)
bpy.ops.wm.save_as_mainfile(filepath=str(base/'PitViper2011_DEB01_Game.blend'),compress=True,relative_remap=False)
summary=[dict(level=i,sections=dict(a),triangles=sum(a.values())) for i,a in enumerate(counts)]
(base/'lods.json').write_text(json.dumps(dict(lods=summary,parts=pieces),indent=1))
print('DEB01 LODs',summary,flush=True)
