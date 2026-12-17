"""Read the real UE asset graph. No writes to packages in this pass."""
from pathlib import Path
exec((Path(__file__).parent/'host.py').read_text(encoding='utf8'))
import traceback,collections
phase='after' if '-finalread' in u.SystemLibrary.get_command_line().lower() else 'before'
sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
catalog=json.loads((stage/'Content/ColdSteelData/hedgemaze_catalog.json').read_bytes())
refs=collections.defaultdict(list)
issues=[];materials={};textures={};meshes={}
def path(o):return o.get_path_name().split('.')[0] if o else ''
def get(o,key,default=None):
    try:return o.get_editor_property(key)
    except:return default
def value(t):return str(t).split('.')[-1].split(':')[0].strip('>')
def link(p,k):refs[p.split('.')[0]].append(k)
for k,p in catalog['meshes'].items():link(p,k)
for k in ['SM_CW2_Outflow']:link('/Game/Fluids/ClearwaterV2/'+k,'T3 runtime')
for base in ['Dungeons/HedgeMaze','Fluids/ClearwaterV2']:
    for f in (stage/'Content'/base).rglob('SM*.uasset'):
        link('/Game/'+str(f.relative_to(stage/'Content').with_suffix('')).replace(chr(92),'/'),'archive')
def texture(t):
    p=path(t)
    if not p or p in textures:return
    try:x,y=int(t.blueprint_get_size_x()),int(t.blueprint_get_size_y())
    except:x,y=-1,-1
    textures[p]=dict(size=[x,y],tc=value(get(t,'compression_settings')),never=bool(get(t,'never_stream')),vt=bool(get(t,'virtual_texture_streaming')),cap=get(t,'max_texture_size',0),bias=get(t,'lod_bias',0),group=value(get(t,'lod_group')))
def mat(o):
    p=path(o)
    if not p or p in materials:return p
    m=o.get_base_material()
    try:nodes0=L.get_material_expressions(m)
    except:nodes0=[]
    tags=[];texs=set()
    for n in nodes0:
        if isinstance(n,u.MaterialExpressionCustom):
            c=textprop(n,'code')
            if any(s in c.lower() for s in ['pomshadow','parallax','gradx,grady','hith','height search','pomt','pomsteps','pom step','pomheight']):tags.append('pom')
        t=get(n,'texture')
        if t and isinstance(t,u.Texture2D):texture(t);texs.add(path(t))
    if isinstance(o,u.MaterialInstanceConstant):
        for v in get(o,'texture_parameter_values',[]):
            t=get(v,'parameter_value')
            if t and isinstance(t,u.Texture2D):texture(t);texs.add(path(t))
    try:wpo=L.get_material_property_input_node(m,mp.MP_WORLD_POSITION_OFFSET)
    except:wpo=None
    materials[p]=dict(base=path(m),blend=value(get(m,'blend_mode')),model=value(get(m,'shading_model')),nano=get(m,'used_with_nanite'),ism=get(m,'used_with_instanced_static_meshes'),wpo=bool(wpo and 'Constant' not in wpo.get_name()),pom=bool(tags),tex=sorted(texs))
    return p
def readmesh(p):
    o=must(p)
    if not isinstance(o,u.StaticMesh):raise RuntimeError('Not mesh '+p)
    n=get(o,'nanite_settings');b=get(o,'body_setup');g=get(b,'agg_geom')
    simple=[len(get(g,k,[])) for k in ('box_elems','sphere_elems','sphyl_elems','convex_elems')]
    count=o.get_num_lods() if hasattr(o,'get_num_lods') else sub.get_lod_count(o)
    tris=[];verts=[]
    for i in range(count):
        try:tris.append(int(o.get_num_triangles(i)))
        except:
            try:tris.append(int(sub.get_number_tris(o,i)))
            except:tris.append(-1)
        try:verts.append(int(sub.get_number_verts(o,i)))
        except:verts.append(-1)
    try:screen=list(sub.get_lod_screen_sizes(o))
    except:screen=[]
    src=tris[0] if tris else -1
    if n.enabled or src<0:
        try:
            lod=u.GeometryScriptMeshReadLOD()
            lod.set_editor_property('lod_type',u.GeometryScriptLODType.SOURCE_MODEL)
            dm,status=u.GeometryScript_AssetUtils.copy_mesh_from_static_mesh_v2(o,u.new_object(u.DynamicMesh),u.GeometryScriptCopyMeshFromAssetOptions(),lod)
            if status==u.GeometryScriptOutcomePins.SUCCESS:
                src=u.GeometryScript_MeshQueries.get_triangle_count(dm) if not hasattr(dm,'get_triangle_count') else dm.get_triangle_count()
                if isinstance(src,tuple):src=src[-1]
        except Exception as exc:issues.append('source '+p+str(exc))
    return dict(refs=refs[p],nanite=bool(n.enabled),fb=n.fallback_percent_triangles,gen=value(get(n,'generate_fallback')),target=value(get(n,'fallback_target')),tangent=get(n,'explicit_tangents'),source=src,tris=tris,verts=verts,screen=screen,simple=simple,ctf=value(get(b,'collision_trace_flag')),colLOD=get(o,'lod_for_collision'),slots=[mat(o.get_material(i)) for i in range(len(get(o,'static_materials',[])))],radius=round(o.get_bounds().sphere_radius,2))
def finish():
    if hasattr(u,'AssetCompilingManager'):
        m=u.AssetCompilingManager
        (m.get() if hasattr(m,'get') else m.get_asset_compiling_manager()).finish_all_compilation()
try:
    world=u.EditorLoadingAndSavingUtils.load_map('/Game/GameMaps/Design/L_HedgeMaze_Subject')
    finish()
    actors=u.get_editor_subsystem(u.EditorActorSubsystem)
    comps=[]
    for a in actors.get_all_level_actors():
        for c in a.get_components_by_class(u.StaticMeshComponent):
            sm=c.static_mesh
            if not sm or not c.is_visible() or get(c,'hidden_in_game'):continue
            p=path(sm)
            if not p.startswith('/Game/'):continue
            link(p,'level')
            comps.append(dict(actor=a.get_actor_label(),mesh=p,mat=[mat(c.get_material(i)) for i in range(c.get_num_materials())],
                count=c.get_instance_count() if isinstance(c,u.InstancedStaticMeshComponent) else 1,
                rt=get(c,'visible_in_ray_tracing'),df=get(c,'affect_distance_field_lighting'),cull=get(c,'instance_end_cull_distance',get(c,'ld_max_draw_distance'))))
    record(phase+'-level',comps)
except Exception:issues.append(traceback.format_exc())
for k,p in catalog['materials'].items():
    try:mat(must(p))
    except Exception:issues.append('catalog '+k+' '+p)
for pkg in ['GardenWeather','ClearwaterV2','ClearwaterV2Rain']:
    for f in (stage/'Content/Fluids'/pkg).glob('M*.uasset'):
        if f.stem.startswith(('M_','MI_')):mat(must('/Game/Fluids/'+pkg+'/'+f.stem))
for i,p in enumerate(refs):
    try:meshes[p]=readmesh(p)
    except Exception:issues.append('mesh '+p+' '+traceback.format_exc()[-300:])
    if i%30==0:
        record(phase+'-meshes',meshes)
        print('CLOSEOUT meshes',i,len(refs),p,flush=True)
finish()
for key,data in [('meshes',meshes),('materials',materials),('textures',textures),('issues',issues)]:record(phase+'-'+key,data)
print('CLOSEOUT SAVED',len(meshes),len(materials),len(textures),len(issues),flush=True)
