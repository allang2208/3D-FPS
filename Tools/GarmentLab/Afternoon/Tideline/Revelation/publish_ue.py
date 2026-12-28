"""Kaitlin wardrobe assets for a stand-alone NPC. Does not register any player slots."""
from pathlib import Path
import json,os,hashlib
import unreal as u

P=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
HERE=P/'Tools/GarmentLab/Afternoon/Tideline/Revelation'
volume='Afternoon/Tideline/R3'
src=P/'SourceAssets'/volume
out=src/'Game'
dest='/Game/Characters/'+volume
batch=Path(os.environ.get('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))/volume
batch.mkdir(exist_ok=True,parents=True)
if '-run=pythonscript' not in u.SystemLibrary.get_command_line().lower():
    if u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world():raise RuntimeError('PIE active')
E=u.EditorAssetLibrary;A=u.AssetToolsHelpers.get_asset_tools();L=u.MaterialEditingLibrary
G=u.GeometryScript_AssetUtils;B=u.GeometryScript_BoneWeights
S=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
owner="Afternoon-Revelation-R3"
rig=json.loads((P/'SourceAssets/Afternoon/Garments/R15/Author/rig.json').read_bytes())
if not E.does_directory_exist(dest):E.make_directory(dest)
receipt=batch/'published.json'
assets=json.loads(receipt.read_bytes())['assets'] if receipt.is_file() else {}
def disk(ref):return P/'Content'/(ref.split('.')[0][6:]+'.uasset')
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def load(path):
    obj=E.load_asset(path)
    if not obj:raise RuntimeError('Missing '+path)
    return obj
dirty={p.get_name() for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
def prior(path,stamp):
    if path in dirty:raise RuntimeError('Dirty '+path)
    if not E.does_asset_exist(path):return None
    old=load(path)
    if E.get_metadata_tag(old,'AfternoonAuthor')!=owner:raise RuntimeError('Existing unrelated asset '+path)
    if E.get_metadata_tag(old,'AfternoonSource')!=stamp:raise RuntimeError('Publish a separate garment revision for '+path)
    return old
def save(obj,stamp,**facts):
    ref=obj.get_path_name()
    if not ref.startswith(dest+'/'):raise RuntimeError(ref)
    E.set_metadata_tag(obj,'AfternoonAuthor',owner)
    E.set_metadata_tag(obj,'AfternoonSource',stamp)
    if not E.save_loaded_asset(obj,False):raise RuntimeError(ref)
    assets[ref]=dict(sha256=sha(disk(ref)),source_sha=stamp,**facts)
    receipt.write_text(json.dumps(dict(assets=assets,driver=rig['driver'],skeleton=rig['source']['skeleton'],
                                       in_game=False,runtime_tested=False),indent=2),'utf8')
    u.log('AFTERNOON_SAVED '+ref)
    return obj
def armor(materials):
    mode='TideArmor'
    slots=['Woven','Findings','BiasAndTurnbacks','IvoryScales','TannedHide','BootCalfskin']
    f=out/'TideArmor.json'
    name='SK_Aft_TideArmor'
    stamp=sha(f)
    if prior(dest+'/'+name,stamp):return
    data=json.loads(f.read_bytes())
    sk=A.duplicate_asset(name,dest,donor)
    if not sk:raise RuntimeError(name)
    sk.set_editor_property('physics_asset',None);sk.set_editor_property('lod_settings',None)
    sk.set_editor_property('post_process_anim_blueprint',None)
    lods=S.get_lod_count(sk)
    if lods>1:S.remove_lods(sk,list(range(lods-1,0,-1)))
    opts=u.GeometryScriptCopyMeshToAssetOptions(replace_materials=True,new_materials=materials,
        new_material_slot_names=slots,enable_recompute_normals=False,enable_recompute_tangents=True,
        bone_hierarchy_mismatch_handling=u.GeometryScriptBoneHierarchyMismatchHandling.REMAP_GEOMETRY_TO_REFERENCE_SKELETON)
    buf=u.GeometryScriptSimpleMeshBuffers(vertices=[u.Vector(*x)for x in data['positions']],
        normals=[u.Vector(*x)for x in data['normals']],uv0=[u.Vector2D(*x)for x in data['uv']],triangles=[u.IntVector(*x)for x in data['triangles']])
    dm=u.DynamicMesh();u.GeometryScript_MeshEdits.append_buffers_to_mesh(dm,buf,0,True)
    if dm.get_triangle_count()!=len(data['triangles']):raise RuntimeError('Section transfer '+mode+' '+str(dm.get_triangle_count())+' of '+str(len(data['triangles'])))
    B.copy_bones_from_mesh(native,dm);B.mesh_create_bone_weights(dm)
    ids=[byname[k] for k in data['bones']]
    for i,bind in enumerate(data['weights']):
        B.set_vertex_bone_weights(dm,i,[u.GeometryScriptBoneWeight(bone_index=ids[k],weight=val) for k,val in bind])
    for i,slot in enumerate(data['slots']):
        if slot:u.GeometryScript_Materials.set_triangle_material_id(dm,i,slot,True)
    _,status=G.copy_mesh_to_skeletal_mesh(dm,sk,opts,u.GeometryScriptMeshWriteLOD(lod_index=0))
    if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('Geometry commit '+mode)
    build=S.get_lod_build_settings(sk,0)
    build.set_editor_property('use_full_precision_u_vs',True)
    build.set_editor_property('recompute_normals',False)
    S.set_lod_build_settings(sk,0,build)
    sk.set_editor_property('lod_settings',policy)
    if not S.regenerate_lod(sk,3,True,False):raise RuntimeError('LOD '+mode)
    save(sk,stamp,source_triangles=len(data['triangles']),levels=S.get_lod_count(sk),binding=sk.skeleton.get_path_name())
if sha(disk(rig['source']['ref']))!=rig['source']['sha256']:raise RuntimeError('Body changed during authoring')
donor=load(rig['source']['ref'])
native,_=G.copy_mesh_from_skeletal_mesh(donor,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False,request_tangents=False),u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL,lod_index=0))
info=B.get_all_bones_info(native)
byname={str(b.name):int(getattr(b,'index',i)) for i,b in enumerate(info[1] if isinstance(info,tuple) else info)}
policy=load('/Game/Characters/Afternoon/Garments/R6/DA_Aft_ClothingLevels')
r11='/Game/Characters/Afternoon/Garments/R11/Materials/'
armor([load(r11+'M_Aft_'+m)for m in ['Cloth','Findings','Trims','Keratin','Hide','Calfskin']])
"""Use the project's packed backpack displacement convention on the moving findings only."""
from pathlib import Path
day='/Game/Characters/Afternoon/Garments/R6/Materials/'
folder=dest+'/Materials'
if not E.does_directory_exist(folder):E.make_directory(folder)
def motion():
    key='M_Tide_3'
    stamp='Sling3'
    old=prior(folder+'/'+key,stamp)
    if old:return old
    mat=A.create_asset(key,folder,u.Material,u.MaterialFactoryNew())
    mat.set_editor_property('two_sided',True)
    L.set_material_usage(mat,u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    def node(name,**props):
        q=L.create_material_expression(mat,getattr(u,'MaterialExpression'+name))
        for k,v in props.items():q.set_editor_property(k,v)
        return q
    def wire(a,b,pin,channel=''):
        if not L.connect_material_expressions(a,channel,b,pin):raise RuntimeError(pin)
    def plug(q,name,channel=''):
        if not L.connect_material_property(q,channel,getattr(u.MaterialProperty,'MP_'+name)):raise RuntimeError(name)
    def custom(label,body,sources):
        inputs=[]
        for name,_,_ in sources:
            pin=u.CustomInput();pin.set_editor_property('input_name',name);inputs.append(pin)
        q=node('Custom',description=label,code=body,inputs=inputs,output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
        for name,v,c in sources:wire(v,q,name,c)
        return q
    def tex(k,mode):
        return node('TextureSample',texture=load(day+'T_Aft_Findings_'+k),sampler_type=getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+mode))
    plug(tex('BaseColor','COLOR'),'BASE_COLOR','RGB')
    aux=tex('ORM','MASKS')
    for label,channel in [('AMBIENT_OCCLUSION','R'),('ROUGHNESS','G'),('METALLIC','B')]:plug(aux,label,channel)
    plug(node('Constant',r=.33),'SPECULAR')
    mask=node('VertexColor')
    pos=node('WorldPosition',world_position_shader_offset=u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    def params(start):
        return [(k,node('VectorParameter',parameter_name='Pack'+('Previous' if start else '')+k,use_custom_primitive_data=True,
                    primitive_data_index=start+i*3,default_value=u.LinearColor(0,0,0,0)),'RGB')
                for i,k in enumerate(('Pivot','RowX','RowY','RowZ','Shift'))]
    now=params(0)
    p=node('PreSkinnedPosition')
    time=node('ScalarParameter',parameter_name='TideFrame',default_value=0.)
    widen=custom('Armor clearance','return smoothstep(49.,76.,F)*smoothstep(95.,114.,P.z)*(1.-smoothstep(131.,145.,P.z))*float3(.18*sign(P.x),P.y>0.?3.45:-1.3,.35);',[('P',p,''),('F',time,'')])
    correction=node('Transform',transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,transform_type=u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    wire(widen,correction,str(L.get_material_expression_input_names(correction)[0]))
    def field(args):
        return custom('Two leather anchors','float3 q=Position-Pivot;return Extra+saturate(Mask)*(float3(dot(RowX,q),dot(RowY,q),dot(RowZ,q))+Shift);',
                      [('Position',pos,''),('Extra',correction,''),*args,('Mask',mask,'R')])
    change=node('PreviousFrameSwitch')
    wire(field(now),change,'Current Frame');wire(field(params(15)),change,'Previous Frame')
    plug(change,'WORLD_POSITION_OFFSET')
    mat.set_editor_property('max_world_position_offset_displacement',7.)
    def rotate(expr,source,target,channel=''):
        q=node('Transform',transform_source_type=source,transform_type=target)
        wire(expr,q,str(L.get_material_expression_input_names(q)[0]),channel)
        return q
    N=rotate(tex('NormalDX','NORMAL'),u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_TANGENT,u.MaterialVectorCoordTransform.TRANSFORM_WORLD,'RGB')
    rotated=custom('Rigid findings normals','return normalize(N+saturate(Mask)*float3(dot(RowX,N),dot(RowY,N),dot(RowZ,N)));',
                   [('N',N,''),*now[1:4],('Mask',mask,'R')])
    plug(rotate(rotated,u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD,u.MaterialVectorCoordTransform.TRANSFORM_TANGENT),'NORMAL')
    L.layout_material_expressions(mat)
    if L.recompile_material(mat):raise RuntimeError('Sling graph')
    return save(mat,stamp)

motion()
phase=(HERE/'phase.glsl').read_text(encoding='utf8').split('{',1)[1].rsplit('}',1)[0].replace('vec2','float2').replace('mix(','lerp(')
r2='/Game/Characters/Afternoon/Heads/R2/Materials/'
r14='/Game/Characters/Afternoon/Heads/R14/Materials/'
def material(m):
    key='M_Tide_'+str(m)
    stamp='Tide3-'+sha(HERE/'phase.glsl')
    path=folder+'/'+key
    if E.does_asset_exist(path):
        # R3-only refinement of the arrival curve. Preserve the first bake and
        # refuse an unrelated package, dirty material, or subsequent hand edit.
        mat=load(path)
        if E.get_metadata_tag(mat,'AfternoonSource')==stamp:
            prior(path,stamp);return
        if path in dirty or E.get_metadata_tag(mat,'AfternoonAuthor')!=owner:raise RuntimeError(path)
        if assets.get(mat.get_path_name(),{}).get('sha256')!=sha(disk(path)):raise RuntimeError(path)
        import shutil
        old=batch/'BeforeHem'
        old.mkdir(exist_ok=True)
        if not (old/'first.json').exists():shutil.copy2(receipt,old/'first.json')
        if not (old/disk(path).name).exists():shutil.copy2(disk(path),old/disk(path).name)
        L.delete_all_material_expressions(mat)
    else:mat=A.create_asset(key,folder,u.Material,u.MaterialFactoryNew())
    mat.set_editor_property('two_sided',True)
    def node(name,**props):
        v=L.create_material_expression(mat,getattr(u,'MaterialExpression'+name))
        for k,x in props.items():v.set_editor_property(k,x)
        return v
    def wire(v,q,pin,channel=''):
        if not L.connect_material_expressions(v,channel,q,pin):raise RuntimeError(str(pin))
    def put(v,prop,channel=''):
        if not L.connect_material_property(v,channel,getattr(u.MaterialProperty,'MP_'+prop)):raise RuntimeError(prop)
    def op(code,inputs,vector=True):
        pins=[]
        for name,v in inputs:
            pin=u.CustomInput();pin.set_editor_property('input_name',name);pins.append(pin)
        t=u.CustomMaterialOutputType
        q=node('Custom',description=key,code=code,inputs=pins,output_type=t.CMOT_FLOAT3 if vector else t.CMOT_FLOAT1)
        for k,v in inputs:wire(v,q,k)
        return q
    def tex(path,kind='COLOR'):
        return node('TextureSample',texture=load(path),sampler_type=getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+kind))
    def tint(rgb):return node('Constant3Vector',constant=u.LinearColor(*rgb,1.))
    if m=='Water':
        mat.set_editor_property('blend_mode',u.BlendMode.BLEND_ADDITIVE)
        mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_UNLIT)
        color=node('VertexColor')
        put(op('return ColorIn*4.3;',[('ColorIn',color)]),'EMISSIVE_COLOR')
        put(color,'OPACITY','A')
    else:
        mat.set_editor_property('blend_mode',u.BlendMode.BLEND_MASKED)
        L.set_material_usage(mat,u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
        time=node('ScalarParameter',parameter_name='TideFrame',default_value=0.)
        p=node('PreSkinnedPosition')
        interp=node('VertexInterpolator')
        wire(p,interp,str(L.get_material_expression_input_names(interp)[0]))
        head=m in (4,5,6,7,8,16)
        target=op('float part='+('1.;' if head else '0.;')+phase,[('p',interp)],False)
        logic=[('LocalP',interp),('AgeF',time),('Cue',target)]
        mask='return step(Cue-1.3,AgeF);' if m==16 else 'return step(Cue-lerp(2.25,1.,smoothstep(57.,98.,LocalP.z)),AgeF);' if m>=10 else 'return step(AgeF,Cue+.22);'
        if m==7:mask='return step(AgeF,20.99);'
        if m==8:mask='return 0.;'
        put(op(mask,logic,False),'OPACITY_MASK')
        glow="""float d=abs(Cue-AgeF);
float pinDist=length(LocalP-float3(-5.8,16.7,131.));
float pulse=exp(-pow(abs(AgeF-48.)/5.,2.))+.5*exp(-pow(abs(AgeF-149.)/7.,2.));
float3 light=float3(1.,.49,.12)*7.*pulse*exp(-.048*pinDist*pinDist);
float ripple=sin(.55*LocalP.x+.3*AgeF)+sin(.46*LocalP.z+.29*LocalP.y);
light+=float3(.19,.68,1.)*(1.6*exp(-d*d*.055)+4.2*exp(-d*d*.66)+1.25*pow(saturate(1.-abs(ripple)*.68),5.)*exp(-d*d*.013));"""
        if m==16:
            glow+="""light*=.44;float2 a=(float2(abs(LocalP.x),LocalP.z)-float2(3.15,156.46))*float2(.83,1.93);
light+=float3(.13,.59,1.)*exp(-dot(a,a))*smoothstep(8.7,10.,LocalP.y)*(1.+3.*exp(-.082*(119.-AgeF)*(119.-AgeF)));"""
            put(tex(r2+'T_Aft_DragonAlbedo'),'BASE_COLOR','RGB')
            put(tex(r2+'T_Aft_DragonNormal','NORMAL'),'NORMAL','RGB')
            put(tex(r2+'T_Aft_DragonMR','MASKS'),'ROUGHNESS','G')
        elif m==6:
            sea=tex(r14+'T_Aft_SkySea')
            logic.append(('Sea',sea))
            glow+="""float settle=smoothstep(1.,39.,AgeF);
float d0=LocalP.z-152.-4.46*settle;
light+=lerp(Sea.rgb,float3(.02,.32,.74)*exp(-.32*abs(d0)),settle*.89)*.8;
light+=float3(.34,.83,1.)*settle*4.*exp(-8.*d0*d0);"""
            put(tint([.001,.014,.028]),'BASE_COLOR')
        elif m in (5,7,8):
            put(tint([.73,.41,.1] if m==5 else [.8,.87,.95]),'BASE_COLOR')
            put(node('Constant',r=.84 if m==5 else 0.),'METALLIC')
            put(node('Constant',r=.26),'ROUGHNESS')
        else:
            root=day if m<3 else r14 if m==4 else r11
            label='Hood' if m==4 else ['Cloth','Findings','Trims','Keratin','Hide','Calfskin'][m%10]
            path=root+'T_Aft_'+label+'_'
            put(tex(path+'BaseColor'),'BASE_COLOR','RGB')
            put(tex(path+'NormalDX','NORMAL'),'NORMAL','RGB')
            aux=tex(path+'ORM','MASKS')
            for k,c in zip(['AMBIENT_OCCLUSION','ROUGHNESS','METALLIC'],'RGB'):put(aux,k,c)
        put(op(glow+'return light;',logic),'EMISSIVE_COLOR')
    L.layout_material_expressions(mat)
    if L.recompile_material(mat):raise RuntimeError(key)
    save(mat,stamp)
for m in [0,1,2,4,5,6,7,8,10,11,12,13,14,15,16,'Water']:material(m)
print('AFTERNOON_TIDE_SAVED',len(assets),flush=True)
