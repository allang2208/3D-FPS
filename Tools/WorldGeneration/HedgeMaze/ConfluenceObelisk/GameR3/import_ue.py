"""UE5.8 traditional FBX and PBR with rail-driven WPO. Run only inside the blank stage."""
from pathlib import Path
import os,json,unreal as u
stage=Path(os.environ['HC_STAGE']);source=Path(os.environ['HC_ASSETS'])
r2=Path(os.environ['HC_R2']);recipe=Path(os.environ['HC_RECIPE'])
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=stage.resolve():
    raise RuntimeError('Run in the designated stage')
dest='/Game/Dungeons/HedgeMaze/ConfluenceObeliskR2'
lib=u.EditorAssetLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
ed=u.MaterialEditingLibrary
mp=u.MaterialProperty
mode=u.MaterialSamplerType
if not lib.does_directory_exist(dest):lib.make_directory(dest)
def must(path):
    obj=lib.load_asset(path)
    if not obj:raise RuntimeError(path)
    return obj
# Keep the saved render and LOD policy on future batch reimports.
import importlib.util as _hc_import
from pathlib import Path as _HCPath
_hc_spec = _hc_import.spec_from_file_location('court_asset_policy',_HCPath(__file__).resolve().parents[2]/'Closeout20261220/policy.py')
_hc_policy = _hc_import.module_from_spec(_hc_spec)
_hc_spec.loader.exec_module(_hc_policy)
def save(a):
    if isinstance(a,u.StaticMesh):_hc_policy.apply(a)
    if isinstance(a,u.Material):_hc_policy.set_material_flags(a)
    if not lib.save_loaded_asset(a,False):raise RuntimeError(a.get_path_name())
def load(file):
    task=u.AssetImportTask()
    task.filename=str(file);task.destination_path=dest;task.automated=True;task.replace_existing=True;task.save=False
    if file.suffix=='.fbx':
        opt=u.FbxImportUI()
        opt.automated_import_should_detect_type=False;opt.import_as_skeletal=False
        opt.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
        opt.import_materials=False;opt.import_textures=False
        data=opt.static_mesh_import_data
        data.import_uniform_scale=1.;data.convert_scene_unit=False;data.combine_meshes=False
        data.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        if file.stem=='SM_HC_Obelisk':
            data.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
            data.normal_generation_method=u.FBXNormalGenerationMethod.BUILT_IN
            data.remove_degenerates=True
        data.auto_generate_collision=False;data.one_convex_hull_per_ucx=True;data.generate_lightmap_u_vs=False
        task.options=opt
    tools.import_asset_tasks([task])
    return must(dest+'/'+file.stem)
atlas={}
for sheet in ('Shaft','Plinth','Bronze','Relic'):
    channels=['BaseColor','NormalDX','ORM']
    if sheet=='Relic':channels+=['Opacity','Emissive','Transmission','Thickness']
    for ch in channels:
        file=r2/'Textures'/sheet/('T_HC_'+sheet+'_'+ch+'.png')
        tx=load(file)
        linear=ch not in ('BaseColor','Emissive')
        fmt=u.TextureCompressionSettings
        tx.set_editor_property('srgb',not linear)
        tx.set_editor_property('compression_settings',fmt.TC_NORMALMAP if ch=='NormalDX' else (fmt.TC_MASKS if linear else fmt.TC_DEFAULT))
        save(tx);atlas[sheet,ch]=tx
def node(cls,x,y,**kw):
    obj=ed.create_material_expression(m,cls,x,y)
    for k,v in kw.items():obj.set_editor_property(k,v)
    return obj
def prop(n,p,output=''):
    if not ed.connect_material_property(n,output,getattr(mp,'MP_'+p)):raise RuntimeError(p)
def tex(sheet,ch,x,y):
    st=mode.SAMPLERTYPE_COLOR if ch in ('BaseColor','Emissive') else (mode.SAMPLERTYPE_NORMAL if ch=='NormalDX' else mode.SAMPLERTYPE_MASKS)
    return node(u.MaterialExpressionTextureSample,x,y,texture=atlas[sheet,ch],sampler_type=st)
def custom(code,ins,y,sz=3):
    expr=node(u.MaterialExpressionCustom,-452,y,output_type=u.CustomMaterialOutputType.CMOT_FLOAT3 if sz==3 else u.CustomMaterialOutputType.CMOT_FLOAT1)
    arr=[]
    for k in ins:
        param=u.CustomInput();param.set_editor_property('input_name',k);arr.append(param)
    expr.set_editor_property('inputs',arr)
    for k,(a,pin) in ins.items():
        if not ed.connect_material_expressions(a,pin,expr,k):raise RuntimeError(k)
    expr.set_editor_property('code',code)
    return expr
def material(kind):
    global m
    name='M_HC_'+kind
    m=must(dest+'/'+name) if lib.does_asset_exist(dest+'/'+name) else tools.create_asset(name,dest,u.Material,u.MaterialFactoryNew())
    ed.delete_all_material_expressions(m)
    if kind!='Silk':m.set_editor_property('used_with_instanced_static_meshes',True)
    if kind in ('Plinth','Shaft','Bronze','Iron','Banner'):m.set_editor_property('used_with_nanite',True)
    if kind in ('Silk','Banner'):m.set_editor_property('two_sided',True)
    if kind=='Silk':
        m.set_editor_property('blend_mode',u.BlendMode.BLEND_MASKED)
        m.set_editor_property('opacity_mask_clip_value',.46)
    if kind=='Glass':
        m.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT)
        m.set_editor_property('translucency_lighting_mode',u.TranslucencyLightingMode.TLM_SURFACE)
    if kind=='Iron':
        prop(node(u.MaterialExpressionConstant3Vector,-405,0,constant=u.LinearColor(.039,.032,.024,1.)),'BASE_COLOR')
        prop(node(u.MaterialExpressionConstant,-405,230,r=.61),'METALLIC')
        prop(node(u.MaterialExpressionConstant,-405,355,r=.50),'ROUGHNESS')
    elif kind=='Banner':
        n=node(u.MaterialExpressionTextureCoordinate,-991,0)
        prop(custom((recipe/'banner.ush').read_text(encoding='utf8'),{'UV':(n,'')},-80),'BASE_COLOR')
        prop(node(u.MaterialExpressionConstant,-420,388,r=.73),'ROUGHNESS')
    else:
        sheet='Relic' if kind in ('Silk','Glass') else kind
        albedo=tex(sheet,'BaseColor',-1140,-380)
        relief=tex(sheet,'NormalDX',-1140,-78)
        orm=tex(sheet,'ORM',-1140,227)
        prop(relief,'NORMAL','RGB')
        prop(orm,'METALLIC','B')
        if kind!='Glass':prop(orm,'AMBIENT_OCCLUSION','R')
        if kind in ('Shaft','Plinth','Bronze'):
            wet=node(u.MaterialExpressionCollectionParameter,-1125,552,collection=must('/Game/Weather/Materials/MPC_FPS_Weather'),parameter_name='WeatherWetness')
            prop(custom('return Tint*(1.-.19*saturate(Wet));',{'Tint':(albedo,'RGB'),'Wet':(wet,'')},-335),'BASE_COLOR')
            prop(custom('return clamp(Grain-.175*saturate(Wet),.18,.96);',{'Grain':(orm,'G'),'Wet':(wet,'')},160,1),'ROUGHNESS')
        else:
            prop(albedo,'BASE_COLOR','RGB');prop(orm,'ROUGHNESS','G')
        if kind=='Glass':
            glass=tex(sheet,'Transmission',-1140,1016)
            op=custom('return clamp(1.-Trans*.79+Depth*.107,.38,.94);',
                      {'Trans':(glass,'R'),'Depth':(tex(sheet,'Thickness',-1140,1352),'R')},913,1)
            prop(op,'OPACITY')
            prop(custom('return Glow*1.62;',{'Glow':(tex(sheet,'Emissive',-1140,668),'RGB')},570),'EMISSIVE_COLOR')
        if kind=='Silk':
            prop(tex(sheet,'Opacity',-1140,562),'OPACITY_MASK','R')
            ins={'Warp':(node(u.MaterialExpressionTextureCoordinate,-1170,945,coordinate_index=2),'')}
            for j in range(2):
                for i in range(2,16):
                    key='HC_Rail%d_%02d'%(j,i)
                    v=node(u.MaterialExpressionVectorParameter,-1660+j*501,1180+(i-2)*174,parameter_name=key,default_value=u.LinearColor(0.,0.,0.,1.))
                    ins[key]=(v,'')
            def line(j,i):
                if i==0:return 'float3(0.,0.,0.)'
                a,b=2*i,2*i+1
                return 'lerp(lerp(HC_Rail0_%02d.rgb,HC_Rail0_%02d.rgb,w),lerp(HC_Rail1_%02d.rgb,HC_Rail1_%02d.rgb,w),selectB)'%(a,b,a,b)
            code="""// Positions are physical displacements in world centimetres. First station is pinned.
float selectB=step(1.5,Warp.y);
float w=saturate(Warp.y-2.*selectB);
float s=saturate(Warp.x)*7.;
float3 rail[8]={"""+',\n'.join(line(0,i) for i in range(8))+"""};
int j=clamp((int)floor(s),0,6);
float f=s-float(j);
float3 a=rail[j],b=rail[j+1];
float3 m=(rail[j+1]-rail[max(j-1,0)])*.5;
float3 n=(rail[min(j+2,7)]-rail[j])*.5;
float ff=f*f;
return ((2.*f-3.)*ff+1.)*a+((f-2.)*f+1.)*f*m+(3.-2.*f)*ff*b+(f-1.)*ff*n;
"""
            (source/'SilkDisplacement.ush').write_text(code)
            prop(custom(code,ins,1130),'WORLD_POSITION_OFFSET')
    ed.recompile_material(m);save(m)
    return m
palette={'M_HC_'+k:material(k) for k in ['Shaft','Plinth','Bronze','Glass','Silk','Banner','Iron']}
palette['M_TB_AgedBronze']=must('/Game/Dungeons/HedgeMaze/ThornBellCourtR2/M_TB_AgedBronze')
palette['M_BW2_CourtStone']=must('/Game/Dungeons/HedgeMaze/BrokenWingCourtR2/M_BW2_CourtStone')
records={}
for key in ['Obelisk','Pendulum','Veil_L','Veil_R','Inlay','Threshold']+['West'+str(i) for i in range(5)]:
    sm=load(source/('SM_HC_'+key+'.fbx'))
    slots=[]
    for i,q in enumerate(sm.get_editor_property('static_materials')):
        name=str(q.get_editor_property('imported_material_slot_name'))
        sm.set_material(i,palette[name]);slots.append(name)
    if key in ('Obelisk','Pendulum'):
        sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.get_default_object(u.StaticMeshEditorSubsystem)
        build=sub.get_lod_build_settings(sm,0)
        build.set_editor_property('use_full_precision_u_vs',True)
        build.set_editor_property('use_high_precision_tangent_basis',True)
        if key=='Obelisk':
            build.set_editor_property('recompute_tangents',False)
            build.set_editor_property('use_mikk_t_space',False)
        sub.set_lod_build_settings(sm,0,build)
    nan=sm.get_editor_property('nanite_settings')
    nan.set_editor_property('enabled',key in ('Obelisk','Threshold'));sm.set_editor_property('nanite_settings',nan)
    save(sm)
    records[key]=dict(mesh=sm.get_path_name(),slots=slots,bounds=str(sm.get_bounding_box()))
    u.log('HC Saved '+key+' '+str(slots))
(stage/'saved.json').write_text(json.dumps(dict(dest=dest,meshes=records,assets=list(lib.list_assets(dest))),indent=2))
