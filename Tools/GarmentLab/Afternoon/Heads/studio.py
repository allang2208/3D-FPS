"""Pair both heads with their native R3 collections; export Blender, head-only and dressed GLBs."""
from pathlib import Path
import os,json,bpy
from mathutils import Vector
revision=Path(os.environ['DN_WORK'])
wisp=globals().get('wisp_batch',False)
lantern=globals().get('lantern_batch',False) or wisp
sky=globals().get('sky_batch',False) or lantern
fitted=revision.parent.name=='Garments'
carry=globals().get('carry_batch',False)
src=revision.parents[1]/'Heads/R2' if fitted else revision
if carry:src=Path(os.environ['AF_DAY'])
out=src/'Game';a=revision/'Author'
hood_out=revision/'Hood/Game' if fitted and not carry else out
shell=sky or (revision/'Game/Keratin_BaseColor.png').is_file()
battle=(revision/'Game/Hide_BaseColor.png').is_file()
if shell:
    import sys
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Shell'))
    from studio_surface import set_surface
donor=a/'Afternoon_Kaitlin.blend' if fitted else src.parents[1]/'Garments/R3/Author/Afternoon_Kaitlin.blend'
if sky:donor=Path(os.environ['AF_SIX'])/'Author/Afternoon_Kaitlin.blend'
bpy.ops.wm.open_mainfile(filepath=str(donor))
if sky and bpy.data.collections.get('WhiteDragon'):
    # Omit the old alternate outfit only in this in-memory everyday head assembly.
    alternate=bpy.data.collections['WhiteDragon']
    for unused in list(alternate.objects):
        if len(unused.users_collection)==1 and unused.type=='MESH':
            bpy.data.objects.remove(unused,do_unlink=True)
    bpy.data.collections.remove(alternate)
bpy.context.preferences.filepaths.save_version=0
scene=bpy.context.scene
arm=bpy.data.objects['Kaitlin'];arm.hide_set(False)
def xyz(q):return (q[0],-q[1],q[2])
def surface(label,base,rough=.6,metal=0.,normal=None,mr=None,gl=False,glow=0.,lens=False):
    mat=bpy.data.materials.new('Afternoon | '+label);mat.use_nodes=True
    nt=mat.node_tree;bs=nt.nodes.get('Principled BSDF');link=nt.links.new
    def node(kind,x,y):
        n=nt.nodes.new('ShaderNode'+kind);n.location=(x,y);return n
    def texture(path,space,y):
        n=node('TexImage',-1110,y);n.image=bpy.data.images.load(str(path),check_existing=True)
        n.image.colorspace_settings.name=space;n.extension='EXTEND';return n.outputs['Color']
    if isinstance(base,tuple):
        mat.diffuse_color=(*base,1.);bs.inputs['Base Color'].default_value=(*base,1.)
        bs.inputs['Emission Color'].default_value=(*base,1.)
    else:
        col=texture(base,'sRGB',440)
        link(col,bs.inputs['Base Color'])
        if glow:link(col,bs.inputs['Emission Color'])
    bs.inputs['Emission Strength'].default_value=glow
    bs.inputs['Metallic'].default_value=metal;bs.inputs['Roughness'].default_value=rough
    if lens:
        # Thin coated dielectric; use alpha rather than refraction through the whole head.
        bs.inputs['Alpha'].default_value=.105;bs.inputs['IOR'].default_value=1.485
        bs.inputs['Coat Weight'].default_value=.72;bs.inputs['Coat Roughness'].default_value=.072
        mat.surface_render_method='BLENDED';mat.use_backface_culling=True
    if mr:
        split=node('SeparateColor',-740,60);link(texture(mr,'Non-Color',95),split.inputs[0])
        link(split.outputs[1],bs.inputs['Roughness']);link(split.outputs[2],bs.inputs['Metallic'])
    if normal:
        if shell and label=='Wool':
            set_surface(label,nt,bs,split)
            normal=hood_out/'Hood_NormalGL.png';gl=True
        rgb=texture(normal,'Non-Color',-395)
        if not gl:
            sep=node('SeparateColor',-793,-356);link(rgb,sep.inputs[0])
            inv=node('Math',-615,-545);inv.operation='SUBTRACT';inv.inputs[0].default_value=1.;link(sep.outputs[1],inv.inputs[1])
            combined=node('CombineColor',-414,-355)
            for j,e in enumerate([sep.outputs[0],inv.outputs[0],sep.outputs[2]]):link(e,combined.inputs[j])
            rgb=combined.outputs[0]
        nm=node('NormalMap',-209,-332);link(rgb,nm.inputs['Color']);link(nm.outputs[0],bs.inputs['Normal'])
    return mat
mats={'Hood':[] if battle else [surface('Wool',hood_out/'Hood_BaseColor.png',normal=hood_out/'Hood_NormalDX.png',mr=hood_out/'Hood_ORM.png'),
              surface('Brass',(.575,.312,.095),.285,.90),surface('Summer sea',src/'Source/Sea.png',glow=.88 if sky else .46),
              surface('Paper',(.955,.93,.83),glow=.28),surface('Glass',(.47,.69,.87),.076,lens=True)],
      'WhiteDragonHead':[] if sky else [surface('White dragon',out/'WhiteDragon_BaseColor.png',normal=out/'WhiteDragon_NormalGL.png',mr=out/'WhiteDragon_MR.png',gl=True)]}
def add_head(key,group):
    d=json.loads(((hood_out if key=='Hood' else out)/(key+'.json')).read_bytes());cursor=0;items=[]
    for part,count in d['sections']:
        f=d['triangles'][cursor:cursor+count];ids={};tri=[]
        for face in f:tri.append([ids.setdefault(i,len(ids)) for i in face])
        geo=bpy.data.meshes.new(part)
        geo.from_pydata([Vector(xyz(d['positions'][k]))*.01 for k in ids],[],tri);geo.update()
        ob=bpy.data.objects.new(part,geo);group.objects.link(ob);items.append(ob)
        ob.data.materials.append(mats[key][d['slots'][cursor]])
        uv=geo.uv_layers.new(name='Warp');idx=list(ids)
        for poly in geo.polygons:
            poly.use_smooth=True
            for c in poly.loop_indices:
                u,v=d['uv'][idx[geo.loops[c].vertex_index]];uv.data[c].uv=(u,1.-v)
        geo.normals_split_custom_set_from_vertices([xyz(d['normals'][i])for i in idx])
        deform={}
        for i,j in ids.items():
            for k,val in d['weights'][i]:
                if k not in deform:deform[k]=ob.vertex_groups.new(name=d['bones'][k])
                deform[k].add([j],val,'REPLACE')
        mod=ob.modifiers.new('Kaitlin','ARMATURE');mod.object=arm;ob.parent=arm
        cursor+=count
    return items
def export(name,items):
    bpy.ops.object.select_all(action='DESELECT')
    for ob in items:ob.select_set(True)
    arm.select_set(True);bpy.context.view_layer.objects.active=arm
    bpy.ops.export_scene.gltf(filepath=str(revision/'Game'/(name+'.glb')),export_format='GLB',use_selection=True,
        export_animations=False,export_skins=True,export_all_influences=True,export_image_format='AUTO')
for mode,key in [('Traveler','Hood'),('WhiteDragon','WhiteDragonHead')]:
    if sky and mode!='Traveler':continue
    if battle and mode=='Traveler':continue
    collection=bpy.data.collections[mode]
    collection.hide_viewport=False;collection.hide_render=False
    head=bpy.data.collections.new(key+' | head');collection.children.link(head)
    items=add_head(key,head);bpy.context.view_layer.update()
    if lantern:
        import runpy
        runpy.run_path(str(Path(__file__).resolve().parents[1]/'Lantern/mount.py'),
                       init_globals=dict(hood_mats=mats['Hood'],root=revision,clothes=collection,export_set=export,wisp=wisp))
    if not fitted or key=='Hood':export(key,items)
    export(mode+'_Dressed',list(collection.all_objects))
    collection.hide_viewport=True;collection.hide_render=True
active=bpy.data.collections['WhiteDragon' if battle else 'Traveler']
active.hide_viewport=False;active.hide_render=False
arm.hide_set(True)
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active
            space.region_3d.view_location=(0,0,.89);space.region_3d.view_distance=2.15
            space.region_3d.view_rotation=Vector((.28,1.,-.05)).to_track_quat('-Z','Y')
            space.overlay.show_overlays=False;space.shading.type='MATERIAL'
if sky:
    import runpy
    runpy.run_path(str(Path(__file__).resolve().parents[1]/'Sky/blender.py'),init_globals=dict(hood_mats=mats['Hood'],root=src if carry else revision))
    if lantern:
        runpy.run_path(str(Path(__file__).resolve().parents[1]/'Lantern/optics.py'),init_globals=dict(hood_mats=mats['Hood'],root=revision,wisp=wisp))
bpy.ops.file.pack_all()
filename='Afternoon_Carry.blend' if carry else ('Afternoon_Sky.blend' if sky else ('Afternoon_WhiteDragon.blend' if battle else 'Afternoon_BothForms.blend'))
bpy.ops.wm.save_as_mainfile(filepath=str(a/filename),compress=True)
