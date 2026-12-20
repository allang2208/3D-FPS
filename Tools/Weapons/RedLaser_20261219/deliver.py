"""Create the editable millimetre master, the gun-space library, and one material/LOD FBX sets.
Run blender in background with -- <source-dir> <work-dir>.
"""
from pathlib import Path
import bpy,sys,bmesh,json,re,os,math,numpy as np
from mathutils import Matrix,Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.dont_write_bytecode=True
from tangents import new_mesh
dst,tmp=[Path(p).resolve() for p in sys.argv[sys.argv.index('--')+1:][:2]]
TEX=dst/'Textures'
FBX=dst/'FBX';FBX.mkdir(exist_ok=True)
def info(name):return json.loads((tmp/(name+'.json')).read_text())
def read(name):return dict(np.load(tmp/(name+'.npz')))
low=read('low');low.update(uv=np.load(tmp/'uv.npy'))
tags=info('low');variants=info('fitted');dens=info('density')
rev=os.environ.get('RL01_BUILD','R2')
high_source=tmp/'RL01_High_R3.blend' if rev=='R3' else dst.parent/'Concept_R1/RL01_concept.blend'
def reset():
    global scene
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    scene=bpy.context.scene
    scene.unit_settings.system='METRIC'
    scene.unit_settings.scale_length=1.
    scene.unit_settings.length_unit='MILLIMETERS'
    scene.render.engine='CYCLES'
    scene.view_settings.view_transform='AgX';scene.view_settings.look='AgX - Medium High Contrast'
    scene['Artwork']='FPSGAME   •   Red Laser   /   '+rev
    scene['Textures']='4K linear data, sRGB base & emission. MikkTSpace GL in Blender. DirectX variant supplied separately.'
    scene['Status']='Authoring delivery. No engine installation or gameplay test.'
def group(label,parent=None,hide=False):
    col=bpy.data.collections.new(label);(parent or scene.collection).children.link(col)
    col.hide_render=hide;col.hide_viewport=hide
    return col
def add(label,me,col,mat=None):
    ob=bpy.data.objects.new(label,me);col.objects.link(ob)
    if mat:me.materials.append(mat)
    return ob
def lighting_view(center,distance,dir):
    for area in bpy.context.screen.areas:
        if area.type!='VIEW_3D':continue
        s=area.spaces.active;s.region_3d.view_rotation=(-Vector(dir)).to_track_quat('-Z','Y')
        s.region_3d.view_location=center;s.region_3d.view_distance=distance
        s.clip_start=.00005;s.clip_end=100;s.lens=68;s.overlay.show_overlays=False
        s.shading.type='MATERIAL'
        s.shading.studiolight_rotate_z=.61
        s.shading.studiolight_background_alpha=.15
        s.shading.studiolight_intensity=1.4
def material(polymer=False):
    m=bpy.data.materials.new('M_RL01_Polymer715_4K' if polymer else 'M_RL01_Graphite_4K')
    m.diffuse_color=(.034,.038,.043,1);m.use_nodes=True
    tree=m.node_tree;tree.nodes.clear()
    def node(t,n,x,y):
        a=tree.nodes.new(t);a.name=n;a.label=n;a.location=(x,y);return a
    wire=tree.links.new
    p=node('ShaderNodeBsdfPrincipled','RL-01  /  Clean PBR',440,550);p.width=265
    out=node('ShaderNodeOutputMaterial','Surface',850,550);wire(p.outputs[0],out.inputs[0])
    uv=node('ShaderNodeUVMap','Primary atlas',-1330,230);uv.uv_map='UV0_PBR'
    def image(name,x,y,rgb=False):
        a=node('ShaderNodeTexImage',name,x,y);a.width=222
        a.image=bpy.data.images.load(str(TEX/('T_RL01_'+name+'_4K.png')),check_existing=True)
        a.image.colorspace_settings.name='sRGB' if rgb else 'Non-Color'
        a.extension='EXTEND';a.interpolation='Linear'
        wire(uv.outputs[0],a.inputs[0]);return a.outputs[0]
    bc=image('BaseColor',-950,830,True)
    orm=image('ORM',-950,504)
    split=node('ShaderNodeSeparateColor','AO   /   Roughness   /   Metallic',-628,514)
    wire(orm,split.inputs[0])
    # AO is kept in red for the engine. A small adjustable amount in Blender compensates for the studio's flat ambient light.
    ao=node('ShaderNodeMixRGB','Cavity influence',-59,812)
    ao.blend_type='MULTIPLY';ao.inputs[0].default_value=.22
    wire(bc,ao.inputs[1]);wire(split.outputs[0],ao.inputs[2]);wire(ao.outputs[0],p.inputs['Base Color'])
    r,metal=split.outputs[1],split.outputs[2]
    if polymer:
        mask=image('ShellMask',-950,-550)
        def replace(n,original,target,y):
            a=node('ShaderNodeMixRGB',n,-60,y);wire(mask,a.inputs[0]);wire(original,a.inputs[1])
            a.inputs[2].default_value=(target,target,target,1);return a.outputs[0]
        metal=replace('715 • Polymer only',metal,0.,562);r=replace('715 • Rubbed polymer',r,.56,310)
    wire(r,p.inputs['Roughness']);wire(metal,p.inputs['Metallic'])
    normals=node('ShaderNodeNormalMap','Tangent space  /  +Y',-65,-40)
    normals.uv_map='UV0_PBR';wire(image('NormalGL',-950,141),normals.inputs['Color']);wire(normals.outputs[0],p.inputs['Normal'])
    wire(image('Emissive',-950,-192,True),p.inputs['Emission Color']);p.inputs['Emission Strength'].default_value=14
    optical=node('ShaderNodeMath','Lens clearcoat',-343,160);optical.operation='LESS_THAN'
    optical.inputs[1].default_value=.195;wire(split.outputs[1],optical.inputs[0])
    coat=node('ShaderNodeMath','Optical film',157,-268);coat.operation='MULTIPLY';coat.inputs[1].default_value=.43
    wire(optical.outputs[0],coat.inputs[0]);wire(coat.outputs[0],p.inputs['Coat Weight'])
    p.inputs['Coat Roughness'].default_value=.105
    return m
def save(name):
    for im in bpy.data.images:
        if im.source=='FILE' and im.name.startswith('T_RL01_'):
            im.filepath='//Textures/'+im.name
    bpy.ops.wm.save_as_mainfile(filepath=str(dst/name),relative_remap=False,compress=True)
    print('Written',name,flush=True)
def pack(v,f,n,uv):return {'p':v,'f':f,'n':n,'uv':uv}
def fragment(data,idx):
    ids,inv=np.unique(data['f'][idx].flatten(),return_inverse=True)
    return pack(data['p'][ids],inv.reshape(-1,3),data['n'][idx],data['uv'][idx])
def combine(a,b):
    return pack(np.vstack([a['p'],b['p']]),np.vstack([a['f'],b['f']+len(a['p'])]),np.vstack([a['n'],b['n']]),np.vstack([a['uv'],b['uv']]))
def part(label,g):
    return new_mesh(label,g['p']*.001,g['f'],g['n'],g['uv'])
def decimate(g,ratio):
    # Simplify at mm scale, keep all bearing triangles and both sockets out of the operation.
    me=new_mesh('Reduce',g['p'],g['f'],g['n'],g['uv'])
    ob=add('Reduce',me,scene.collection)
    m=ob.modifiers.new('Distance level','DECIMATE');m.ratio=ratio;m.use_collapse_triangulate=True
    bpy.context.view_layer.update()
    ev=ob.evaluated_get(bpy.context.evaluated_depsgraph_get());geo=ev.to_mesh()
    geo.calc_loop_triangles()
    p=np.empty(len(geo.vertices)*3,'f');geo.vertices.foreach_get('co',p)
    f=np.empty(len(geo.loop_triangles)*3,'i');geo.loop_triangles.foreach_get('vertices',f)
    idx=np.empty_like(f);geo.loop_triangles.foreach_get('loops',idx)
    n=np.empty(len(geo.loops)*3,'f');geo.corner_normals.foreach_get('vector',n)
    uv=np.empty(len(geo.loops)*2,'f');geo.uv_layers.active.data.foreach_get('uv',uv)
    ev.to_mesh_clear();bpy.data.objects.remove(ob,do_unlink=True)
    return pack(p.reshape(-1,3),f.reshape(-1,3),n.reshape(-1,3)[idx].reshape(-1,3,3),uv.reshape(-1,2)[idx].reshape(-1,3,2))
def marker(label,x,col,owner=None):
    ob=add(label,None,col);ob.parent=owner;ob.location=Vector(x)*.001
    ob.empty_display_type='PLAIN_AXES';ob.empty_display_size=.002;return ob
def deco(g,scale):
    # presentation -X / bottom -Z to authored emitter +X / bearing +Z
    p=(g['p']*[-1,1,-1]+[-43.7,0,0])*scale
    return pack(p,g['f'],g['n']*[-1,1,-1],g['uv'])
def fitted(g,d,foot):
    gg=combine(deco(g,d['body_scale']),foot);t=np.array(d['frame']);R=t[:3,:3]
    gg['p']=gg['p']@R.T+t[:3,3]
    gg['n']=gg['n']@np.linalg.inv(R)
    return gg
def local_foot(foot):
    return pack(foot['p']*[-1,1,-1]+[-43.7,0,0],foot['f'],foot['n']*[-1,1,-1],foot['uv'])
def notes(lines):
    text=bpy.data.texts.new('README_RL01')
    text.write('\n'.join(lines).replace(' /   R2',' /   '+rev))
reset()
if rev=='R3':
    from detail_lods import profiles
    lods=profiles(low,tags,fragment,combine,decimate)
else:
    lods=[low,decimate(low,.48),decimate(low,.20)]
m=material()
details=group('01    RL-01  |  PBR   •   4K')
sections={i:group(title,details) for i,title in [(2,'A  /  Milled shell'),(3,'B  /  Ruby optical stack'),(5,'C  /  U • R turrets and pad'),(6,'D  /  Sealed tail'),(7,'E  /  Mount and shoe')]}
for i,(label,category,flag,lt) in enumerate(tags):
    a=fragment(low,low['i']==i)
    obj=add(label,part(label,a),sections[category],m)
    obj['source_part']=label
    # Real local origins for the controls and the individual fittings.
    centre=(a['p'].min(0)+a['p'].max(0))*.0005
    obj.data.transform(Matrix.Translation(-Vector(centre)))
    obj.location=centre
foot=local_foot(read('fitted/M4_1'))
add('M4 01 • bearing',part('M4 01 foot',foot),sections[7],m)
marker('SOCKET_Emitter',[-43.7,0,0],details)
marker('SOCKET_AimGuide',[-73.7,0,0],details)
for j,g in enumerate(lods):
    view=group(f'0{j+2}    M4  |  LOD{j}   •   Combined',hide=True)
    name='SM_RL01_M4_1_LOD'+str(j)
    add(name,part(name,combine(g,foot)),view,m)
# Original editable modifiers, lettering and stock; the camera rig and old comparison body stay in Concept_R1.
original=group('05    High  |  Engraving and hardware',hide=True)
with bpy.data.libraries.load(str(high_source),link=False) as (a,b):
    b.collections=[s for s in a.collections if s[:2] in ('01','02','03','04','05','06','07')]
for c in b.collections:
    original.children.link(c)
    for ob in c.objects:
        ob.matrix_world=Matrix.Diagonal((.001,.001,.001,1))@ob.matrix_world
        if ob.type=='EMPTY':ob.empty_display_size=.6
lighting_view((0,0,-.004),.151,(-1.065,-1,.51))
notes(['RL-01   /   R2','01   PBR individual parts, mounted on the M4 bearing.', '02–04   combined distance variants. Show one collection at a time.', '05   original editable cutters, flutes, optical stack and lettering.', 'Atlas UV0_PBR. The 715 finish is in the fitted library.','Use RL01_Fitted.blend or FBX for authored weapon frames. The master is centered for editing.'])
save('RL01_Master.blend')


# Export in each legacy authored frame, no parent scale compensation in the geometry.
reset()
materials={'graphite':material(),'polymer_715':material(True)}
library=[]
catalog={}
first=None
for k in ['M4_1']+sorted(set(variants)-{'M4_1'}):
    d=variants[k];foot=read('fitted/'+k);library.append(k)
    folder=FBX/k;folder.mkdir(exist_ok=True)
    mat=materials[d['finish']]
    col=group(k)
    files=[]
    for j,g in enumerate(lods):
        assembled=fitted(g,d,foot)
        label='SM_RL01_'+k+'_LOD'+str(j)
        mesh=part(label,assembled)
        ob=add(label,mesh,col,mat)
        if first is None:first=ob
        ob['host_variant']=k
        ob['source_fitting']=d['file'];ob['distance_level']=j
        bpy.ops.object.select_all(action='DESELECT')
        bpy.context.view_layer.objects.active=ob
        ob.select_set(True)
        marks=[]
        if j==0:
            for key,pos in d['sockets'].items():
                obj=marker('SOCKET_'+key,pos,col,ob);marks.append(obj)
                obj.select_set(True)
        path=folder/(label+'.fbx')
        state=bpy.ops.export_scene.fbx(filepath=str(path),use_selection=True,object_types={'MESH','EMPTY'},axis_forward='-Y',axis_up='Z',add_leaf_bones=False,bake_anim=False,mesh_smooth_type='FACE',use_tspace=True,path_mode='RELATIVE',embed_textures=False)
        if 'FINISHED' not in state:raise RuntimeError(str(path))
        files.append({'file':path.relative_to(dst).as_posix(),'triangles':len(assembled['f'])})
        if j==0:
            for mk in marks:
                mk.name=k+'__'+mk.name
                mk.select_set(False)
            ob.select_set(False)
        else:
            bpy.data.objects.remove(ob,do_unlink=True);bpy.data.meshes.remove(mesh)
    col.hide_render=col.hide_viewport=k!='M4_1'
    t=np.array(d['frame'])
    catalog[k]=dict(source='SourceAssets/'+d['file'],bearing=d.get('bearing',d['bearing_slots']),scale=d['body_scale'],
        original_socket_override=d.get('old_sockets',None),sockets_blender_mm=d['sockets'],
        sockets_ue_cm={name:[v[0]*.1,-v[1]*.1,v[2]*.1] for name,v in d['sockets'].items()},
        canonical_to_blender_mm=d['frame'],material=mat.name,files=files,
        uv_area=float(dens['uv_area_body']+d['bearing_uv_area']),bearing_triangles=d['bearing_triangles'])
    print('Fitted',k,[f['triangles'] for f in files],flush=True)
bpy.context.view_layer.objects.active=first
lighting_view(tuple((np.array(variants['M4_1']['frame'])@[-43.7,0,4,1])[:3]*.001),.16,tuple(np.array(variants['M4_1']['frame'])[:3,:3]@[1.065,-1,-.51]))
notes(['RL-01   /   R2   •   gun frames in metres','One collection per independent rail interface. Hide M4_1 before showing another. Frame selected to see a different gun origin.','The first level FBXs contain SOCKET_Emitter and SOCKET_AimGuide. LOD1/2 use the same origin and are geometry-only.','AKM chassis and M16 use M4. SVCh uses SVD. HK416 uses original mount_low with a recentered single housing.',*library])
save('RL01_Fitted.blend')
manifest={'model':'RL-01','revision':'Model_'+rev,'install_state':'Blender/FBX only','reference':'../Concept_R1/RL01_concept.blend',
    'primary_uv':'UV0_PBR','bake':dens,'body_triangles':[len(g['f']) for g in lods],
    'high_body_triangles':int(len(np.load(tmp/'high.npz')['f'])),
    'runtime_mapping':{'ue_m4a1':['M4_1','M4_2'],'ue_akm':['AKM_1','AKM_2'],'ue_akm / black_falcon_chassis':['M4_1','M4_2'],'ue_qbz191':['QBZ191_1','QBZ191_2'],'ue_m1911':['M1911'],'ue_pit_viper2011':['PitViper2011'],'ue_g18':['G18'],'ue_dan_wesson715':['DanWesson715'],'ue_rsh12':['RSH12'],'ue_ash12':['ASH12_1','ASH12_2'],'ue_m16a2':['M4_1'],'ue_a762':['A762_1','A762_2'],'ue_svd':['SVD_1','SVD_2'],'ue_svch':['SVD_1','SVD_2'],'ue_pkm_lowpoly':['PKM_1','PKM_2'],'ue_lmg201':['LMG201_1','LMG201_2'],'ue_hk416':['HK416_1','HK416_2'],'ue_super90':['Super90'],'ue_m870':['M870'],'ue_saiga12k':['Saiga12K_1','Saiga12K_2'],'ue_m24':['M24']},
    'variants':catalog}
if rev=='R3':
    manifest['relief_mm_full_size']={'top_treads':6,'top_height':.76,'rear_treads':9,'rear_height':.66,
        'socket_count':22,'head_below_land':[.174,.486],'drive_below_head':[.397,1.112]}
(dst/'RL01_manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
print('ARTWORK',len(catalog),'BASE',manifest['body_triangles'],'FITTED',[(min(r['files'][j]['triangles'] for r in catalog.values()),max(r['files'][j]['triangles'] for r in catalog.values())) for j in range(3)],flush=True)
