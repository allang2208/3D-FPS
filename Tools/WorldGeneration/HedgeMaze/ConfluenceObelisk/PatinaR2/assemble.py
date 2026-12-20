"""Build the Blender master and four centred export meshes from the common atlas coordinates."""
from pathlib import Path
from mathutils import Vector as V, Matrix
from math import radians
import bpy,bmesh,sys,json,os,numpy as np
cache=Path(sys.argv[-2]);root=Path(sys.argv[-1]);out=root/'Export'
info=json.loads((cache/'layout.json').read_text(encoding='utf8'))
data=np.load(cache/'surface.npz');co=data['P'];quad=data['Q'];uv=data['UV']
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
scene=bpy.context.scene;scene.name='HC | Obelisk of the Split Halo'
scene.unit_settings.system='METRIC';scene.unit_settings.scale_length=.01
scene.unit_settings.length_unit='METERS'
scene.render.engine='CYCLES'
bpy.context.preferences.filepaths.save_version=0
scene.view_settings.view_transform='AgX'
scene.world=bpy.data.worlds.new('Neutral studio')
scene.world.color=(.17,.17,.17)
def rotate(p):return V((p[1],-p[0],p[2]))
tuning=Path(__file__).with_name('tuning.py')
exec(compile(tuning.read_text(encoding='utf8'),str(tuning),'exec'))
def material(kind):
    sheet=kind if kind in ('Plinth','Bronze','Shaft') else 'Relic'
    mat=bpy.data.materials.new('M_HC_'+kind)
    mat.use_nodes=True
    mat.diffuse_color=dict(Shaft=(.208,.18,.146,1.),Plinth=(.13,.128,.104,1.),Bronze=(.355,.186,.061,1.),Glass=(.031,.29,.25,1.),Silk=(.018,.013,.013,1.))[kind]
    mat.metallic=.78 if kind=='Bronze' else 0.
    mat.roughness=.39 if kind=='Bronze' else .61
    mat['atlas']=sheet
    nodes=mat.node_tree.nodes;wire=mat.node_tree.links.new;nodes.clear()
    def add(k,x,y,name):
        n=nodes.new(k);n.location=(x,y);n.label=name
        return n
    coords=add('ShaderNodeUVMap',-1510,340,'Primary atlas · 4096²');coords.uv_map='UV0_Surface'
    def tex(s,x,y,color=False):
        node=add('ShaderNodeTexImage',x,y,s)
        key='T_HC_'+sheet+'_'+s+'.png'
        im=bpy.data.images.get(key)
        if im is None:
            im=bpy.data.images.load(str(root/'Textures'/sheet/key),check_existing=True)
            im.colorspace_settings.name='sRGB' if color else 'Non-Color'
        node.image=im;node.width=234
        wire(coords.outputs['UV'],node.inputs['Vector'])
        return node.outputs[0]
    surface=add('ShaderNodeBsdfPrincipled',80,465,'Layered finish · '+kind)
    output=add('ShaderNodeOutputMaterial',499,452,'Cycles / Eevee')
    wire(surface.outputs['BSDF'],output.inputs['Surface'])
    albedo=tex('BaseColor',-1080,700,True);pack=tex('ORM',-1080,366)
    split=add('ShaderNodeSeparateColor',-682,246,'Occlusion   /   Roughness   /   Metallic')
    wire(pack,split.inputs[0])
    tint=add('ShaderNodeMixRGB',-416,648,'Contact shading · 24%')
    tint.blend_type='MULTIPLY';tint.inputs[0].default_value=.24
    wire(albedo,tint.inputs[1]);wire(split.outputs[0],tint.inputs[2])
    col,rough=tint.outputs['Color'],split.outputs[1]
    if kind in ('Shaft','Plinth','Bronze'):
        tweak=add('ShaderNodeGroup',-52,644,'R2 · 风化微调（0 为烘焙原色）')
        tweak.node_tree=patina_group(kind=='Bronze');tweak.width=278
        surface.location=(374,458);output.location=(812,458)
        wire(col,tweak.inputs[0]);wire(rough,tweak.inputs[1]);wire(tex('WeatherMask',-1080,-719),tweak.inputs[2])
        col,rough=tweak.outputs[0],tweak.outputs[1]
    wire(col,surface.inputs['Base Color']);wire(rough,surface.inputs['Roughness'])
    wire(split.outputs[2],surface.inputs['Metallic'])
    normal=add('ShaderNodeNormalMap',-436,-99,'OpenGL +Y  |  Tangent space')
    normal.uv_map='UV0_Surface'
    wire(tex('NormalGL',-1080,-13),normal.inputs['Color'])
    wire(normal.outputs[0],surface.inputs['Normal'])
    height=tex('Height16',-1080,-358)
    disp=add('ShaderNodeDisplacement',-448,-415,'Optional true displacement · cm · leave bypassed with normal')
    disp.space='OBJECT'
    disp.inputs['Scale'].default_value={'Shaft':1.26,'Plinth':1.26,'Bronze':.45,'Relic':.205}[sheet]
    wire(height,disp.inputs['Height'])
    if kind=='Glass':
        surface.inputs['IOR'].default_value=1.493
        surface.inputs['Coat Weight'].default_value=.21
        wire(tex('Transmission',-1080,-715),surface.inputs['Transmission Weight'])
        wire(tex('Emissive',-1080,-1077,True),surface.inputs['Emission Color'])
        surface.inputs['Emission Strength'].default_value=.65
    if kind=='Silk':
        surface.inputs['Sheen Weight'].default_value=.28
        surface.inputs['Sheen Roughness'].default_value=.65
        wire(tex('Opacity',-1080,-715),surface.inputs['Alpha'])
        mat.use_backface_culling=False
    return mat
mats={k:material(k) for k in ('Shaft','Plinth','Bronze','Glass','Silk')}
# Loft parameters are in a top-left raster convention. Rotate the island, never mirror.
U=np.zeros((len(co),2),'f');L=U.copy()
for c in info['charts']:
    it=slice(c['p'],c['p']+c['n'])
    a,b=uv[it,0],uv[it,1]
    if c['rotate']:a,b=1.-b,a
    U[it,0]=(c['x']+a*c['width'])/4096.
    U[it,1]=1.-(c['y']+b*c['height'])/4096.
    n=info['sheets'].index(c['sheet'])
    L[it]=U[it]*.5+[.5*(n%2),.5*(n//2)]
def collection(name):
    c=bpy.data.collections.new(name);scene.collection.children.link(c);return c
batches={};collections={}
for k in ('Obelisk','Pendulum','Veil_L','Veil_R'):
    batches[k]=[];collections[k]=collection('HC  |  '+k)
def batch(name):
    if 'Plumb' in name:return 'Pendulum'
    if 'Mourning veil' in name:return 'Veil_L' if int(name[-1])<=2 else 'Veil_R'
    return 'Obelisk'
render_stats={s:0. for s in info['sheets']}
manifest={}
def compose(name,groups,base):
    coords=[];polys=[];corner=[];soft=[];indices=[];palette=[]
    for group in groups:
        meta=info['groups'][group]
        kind=meta['mat']
        if kind not in palette:palette.append(kind)
        slot=palette.index(kind);lookup={}
        for c in info['charts']:
            if c['group']!=group:continue
            start=c['p']
            for i in range(start,start+c['n']):
                key=tuple(round(float(v),5) for v in co[i])
                if key not in lookup:lookup[key]=len(coords);coords.append(rotate(co[i])-base)
            to_id=[lookup[tuple(round(float(v),5) for v in row)] for row in co[start:start+c['n']]]
            for f in quad[c['f']:c['f']+c['count']].tolist():
                entries={};ids=[]
                for i in f:
                    k=to_id[i-start]
                    if k not in entries:entries[k]=[];ids.append(k)
                    entries[k].append(i)
                if len(ids)<3:continue
                # Repeated boundary vertices form a single pole triangle. Keep UVs centred in that fan.
                for k in ids:
                    t=entries[k]
                    if len(t)>1:
                        corner.append(np.r_[U[t].mean(0),L[t].mean(0)])
                    else:corner.append((*U[t[0]],*L[t[0]]))
                polys.append(ids);soft.append(c['soft']);indices.append(slot)
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(coords,[],polys);mesh.update()
    for key in palette:mesh.materials.append(mats[key])
    mesh.polygons.foreach_set('material_index',np.array(indices,dtype='i'))
    mesh.polygons.foreach_set('use_smooth',np.array(soft,dtype='?'))
    maps=np.array(corner,dtype='f')
    for i,s in enumerate(['UV0_Surface','UV1_Unique']):
        layer=mesh.uv_layers.new(name=s)
        layer.data.foreach_set('uv',np.ascontiguousarray(maps[:,2*i:2*i+2]).ravel())
    bm=bmesh.new();bm.from_mesh(mesh)
    for edge in bm.edges:
        if not edge.is_manifold or edge.calc_face_angle(0.)>radians(48):edge.smooth=False
    bm.to_mesh(mesh);bm.free();mesh.update()
    mesh.uv_layers.active_index=0;mesh.uv_layers[0].active_render=True
    ob=bpy.data.objects.new(name,mesh)
    ob.location=base
    return ob
# Keep the authored components separately selectable in the .blend.
for name,meta in info['groups'].items():
    typ=batch(name);batches[typ].append(name)
    ob=compose(name,[name],rotate(meta['pivot']))
    collections[typ].objects.link(ob)
    ob['export_group']=typ;ob['atlas']=meta['sheet'];ob['units']='cm'
bpy.context.view_layer.update()
# Preserve pivots for later motion. Local negative X is the front in UE.
origins={'Obelisk':V(),'Pendulum':rotate((0,0,470.))}
for key in ('Veil_L','Veil_R'):
    origins[key]=sum([rotate(info['groups'][g]['pivot']) for g in batches[key]],V())/len(batches[key])
# Save an editing view looking into the aperture. No scene render.
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type!='VIEW_3D':continue
        space=area.spaces.active;view=space.region_3d
        view.view_location=(0,0,311.);view.view_distance=1050.
        view.view_rotation=V((1.,-.16,-.07)).to_track_quat('-Z','Y')
        space.clip_start=.5;space.clip_end=20000.;space.overlay.show_floor=False
        space.shading.type='MATERIAL';space.shading.use_scene_lights=False;space.shading.use_scene_world=False
for im in bpy.data.images:
    if im.source=='FILE' and im.filepath:
        im.filepath_raw='//'+Path(im.filepath).relative_to(root).as_posix()
guide=bpy.data.texts.new('00 — 碑影庭院 · 制作说明')
guide.write('三路汇聚中庭 · 残环方尖碑 R2 · 材质组内可调苔色或铜绿、潮湿、边缘亮度。\n地面轴心位于原点，碑正面朝 -X。厘米单位，完整尺寸放置。\n四套 4096 图集。UV0_Surface 按材质分区，UV1_Unique 全件独占。\n垂锤两件共用 Z470 悬挂点。两侧黑纱按根部分件，支持后续摆动制作。\nGL 法线供 Blender，DX 法线供 UE。ORM 依次是遮蔽、粗糙度、金属度。\n贴图路径位于 //Textures，另存时保持相对路径。\n')
scene['asset']='HC Split Halo | Patina R2'
scene['placement']='Origin at paving. -X faces approach. Unit scale 0.01. Place at 1:1.'
scene['basis']='Courtyard 2560 x 2560 cm; floor plus 640.8 cm; pointed window through stone.'
bpy.ops.wm.save_as_mainfile(filepath=str(root/'HC_SplitHalo_Patina_R2.blend'),relative_remap=False,compress=True)
# Consolidate in memory only. One FBX / motion group and a single portable exchange record.
for key,names in batches.items():
    name='SM_HC_'+key;origin=origins[key]
    ob=compose(name,names,origin)
    sc=bpy.context.scene;sc.collection.objects.link(ob)
    ob.location=V()
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True);bpy.context.view_layer.objects.active=ob
    me=ob.data;bm=bmesh.new();bm.from_mesh(me)
    bmesh.ops.triangulate(bm,faces=list(bm.faces),quad_method='BEAUTY')
    bmesh.ops.delete(bm,geom=[f for f in bm.faces if f.calc_area()<1.e-8],context='FACES')
    bmesh.ops.delete(bm,geom=[v for v in bm.verts if not v.link_faces],context='VERTS')
    bm.normal_update()
    bm.to_mesh(me);bm.free();me.update()
    # Record the actual LOD0 triangles and UV areas alongside the assembly transforms.
    nt=len(me.polygons);nv=len(me.vertices);nl=len(me.loops)
    tex=np.empty(nl*2,'f');tex2=np.empty_like(tex)
    me.uv_layers[0].data.foreach_get('uv',tex);me.uv_layers[1].data.foreach_get('uv',tex2)
    tx=tex.reshape(-1,3,2).astype('d')
    e=tx[:,1]-tx[:,0];f=tx[:,2]-tx[:,0]
    tri_area=.5*np.abs(e[:,0]*f[:,1]-e[:,1]*f[:,0])
    ids=np.empty(nt,'i');me.polygons.foreach_get('material_index',ids)
    ns=[m.name for m in me.materials]
    for i,mat in enumerate(me.materials):
        sheet=mat['atlas'];render_stats[sheet]+=float(tri_area[ids==i].sum())
    me.calc_tangents(uvmap='UV0_Surface')
    pts=np.empty(nv*3,'f');me.vertices.foreach_get('co',pts)
    vi=np.empty(nl,'i');me.loops.foreach_get('vertex_index',vi)
    n=np.empty(nl*3,'f');t=np.empty_like(n);sg=np.empty(nl,'f')
    me.loops.foreach_get('normal',n);me.loops.foreach_get('tangent',t);me.loops.foreach_get('bitangent_sign',sg)
    np.savez(cache/(key+'.npz'),P=pts.reshape(-1,3)[vi],N=n.reshape(-1,3),T=t.reshape(-1,3),S=sg,
             A=tex.reshape(-1,2),B=tex2.reshape(-1,2),id=ids)
    me.free_tangents()
    bpy.ops.export_scene.fbx(filepath=str(out/(name+'.fbx')),use_selection=True,apply_scale_options='FBX_SCALE_UNITS',
                             mesh_smooth_type='FACE',use_tspace=True,bake_anim=False,path_mode='RELATIVE',add_leaf_bones=False)
    manifest[key]=dict(mesh=name,triangles=nt,slots=ns,assembly_blender_cm=list(origin),assembly_ue_cm=[origin.x,-origin.y,origin.z])
    print(key,nt,'triangles',ns,flush=True)
    bpy.data.objects.remove(ob,do_unlink=True)
stats={s:round(v*100.,2) for s,v in render_stats.items()}
print('UV0 area by atlas %',stats,flush=True)
(root/'Assembly.json').write_text(json.dumps(dict(units='cm',parts=manifest,atlas_area_pct=stats,triangles=sum(g['triangles'] for g in manifest.values()),rendered=False,ue_imported=False),indent=2))
