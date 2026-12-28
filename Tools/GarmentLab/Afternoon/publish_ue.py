"""Kaitlin wardrobe assets for a stand-alone NPC. Does not register any player slots."""
from pathlib import Path
import json,os,hashlib
import unreal as u

P=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
wisp_batch=globals().get('wisp_batch',False)
carry_batch=globals().get('carry_batch',False)
lantern_batch=globals().get('lantern_batch',False) or wisp_batch
sky_batch=globals().get('sky_batch',False) or lantern_batch
head_batch=globals().get('head_batch',False) or sky_batch
fitted_batch=globals().get('fitted_batch',False)
atelier=globals().get('atelier',False)
bias_batch=globals().get('bias_batch',False)
stride_batch=globals().get('stride_batch',False) or bias_batch
tide_batch=globals().get('tide_batch',False) or stride_batch
contour_batch=globals().get('contour_batch',False) or tide_batch
nacre_batch=globals().get('nacre_batch',False) or contour_batch
shell_batch=globals().get('shell_batch',False) or nacre_batch
volume='Afternoon/Heads/R2' if head_batch else 'Afternoon/Garments/R4' if fitted_batch else 'Afternoon/Garments/R3'
if atelier:volume='Afternoon/Garments/R5'
if shell_batch:volume='Afternoon/Garments/R6'
if nacre_batch:volume='Afternoon/Garments/R7'
if contour_batch:volume='Afternoon/Garments/R8'
if tide_batch:volume='Afternoon/Garments/R9'
if stride_batch:volume='Afternoon/Garments/R10'
if bias_batch:volume='Afternoon/Garments/R11'
if sky_batch:volume='Afternoon/Heads/R12'
if lantern_batch:volume='Afternoon/Heads/R13'
if wisp_batch:volume='Afternoon/Heads/R14'
if carry_batch:volume='Afternoon/Garments/R15'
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
owner='Afternoon-Kaitlin-Head-R2' if head_batch else 'Afternoon-Kaitlin-R4' if fitted_batch else 'Afternoon-Kaitlin-R3'
if atelier:owner='Afternoon-Kaitlin-R5'
if shell_batch:owner='Afternoon-Kaitlin-R6'
if nacre_batch:owner='Afternoon-Kaitlin-R7'
if contour_batch:owner='Afternoon-Kaitlin-R8'
if tide_batch:owner='Afternoon-Kaitlin-R9'
if stride_batch:owner='Afternoon-Kaitlin-R10'
if bias_batch:owner='Afternoon-Kaitlin-R11'
if sky_batch:owner='Afternoon-Kaitlin-Sky-R12'
if lantern_batch:owner='Afternoon-Kaitlin-Lantern-R13'
if wisp_batch:owner='Afternoon-Kaitlin-Wisp-R14'
if carry_batch:owner='Afternoon-Kaitlin-Carry-R15'
rig=json.loads((src/'Author/rig.json').read_bytes())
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
def surface(label,inputs=out):
    folder=dest+'/Materials'
    if not E.does_directory_exist(folder):E.make_directory(folder)
    steps=['BaseColor','NormalDX','ORM']
    textures={}
    for i,role in enumerate(steps):
        f=inputs/(label+'_'+role+'.png')
        name='T_Aft_'+label+'_'+role;path=folder+'/'+name;stamp=sha(f)
        tex=prior(path,stamp)
        if not tex:
            job=u.AssetImportTask()
            job.filename=str(f);job.destination_path=folder;job.destination_name=name
            job.automated=True;job.save=False;job.replace_existing=False
            A.import_asset_tasks([job])
            tex=load(path)
            tex.set_editor_property('compression_settings',[u.TextureCompressionSettings.TC_DEFAULT,u.TextureCompressionSettings.TC_NORMALMAP,u.TextureCompressionSettings.TC_MASKS][i])
            for k,val in dict(srgb=i==0,compression_no_alpha=True,never_stream=False,flip_green_channel=False,
                               address_x=u.TextureAddress.TA_CLAMP,address_y=u.TextureAddress.TA_CLAMP).items():
                tex.set_editor_property(k,val)
            if nacre_batch and label in ('Hide','Calfskin'):
                for axis in ('address_x','address_y'):tex.set_editor_property(axis,u.TextureAddress.TA_WRAP)
            save(tex,stamp)
        textures[role]=tex
    name='M_Aft_'+label;stamp=sha(inputs/(label+'_BaseColor.png'))
    previous=prior(folder+'/'+name,stamp)
    if previous:return previous
    mat=A.create_asset(name,folder,u.Material,u.MaterialFactoryNew())
    for k,v in dict(used_with_skeletal_mesh=True,two_sided=True,use_material_attributes=True).items():mat.set_editor_property(k,v)
    textile=(shell_batch or lantern_batch) and label in ('Cloth','Trims','Hood')
    if textile:mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_CLOTH)
    attrs=L.create_material_expression(mat,u.MaterialExpressionMakeMaterialAttributes,0,0)
    L.connect_material_property(attrs,'',u.MaterialProperty.MP_MATERIAL_ATTRIBUTES)
    for i,role in enumerate(steps):
        tex=L.create_material_expression(mat,u.MaterialExpressionTextureSampleParameter2D,-500,340*i)
        if i==0:dye=tex
        tex.set_editor_property('texture',textures[role])
        tex.set_editor_property('parameter_name',role)
        tex.set_editor_property('sampler_type',getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+['COLOR','NORMAL','MASKS'][i]))
        pins=[[('RGB','BaseColor')],[('RGB','Normal')],[('R','AmbientOcclusion'),('G','Roughness'),('B','Metallic')]][i]
        for pin,target in pins:
            if nacre_batch and label=='Keratin' and target=='BaseColor':continue
            if not L.connect_material_expressions(tex,pin,attrs,target):raise RuntimeError(target)
    if shell_batch or lantern_batch:
        def param(key,value,y):
            scalar=L.create_material_expression(mat,u.MaterialExpressionScalarParameter,-710,y)
            scalar.set_editor_property('parameter_name',key)
            scalar.set_editor_property('default_value',value)
            return scalar
        def wire(src,pin,dst,target):
            if not L.connect_material_expressions(src,pin,dst,target):raise RuntimeError(label+' '+target)
        glint=.18 if textile else .27 if label=='Keratin' else .33
        if nacre_batch and label=='Keratin':
            # Pigmented dielectric. At grazing angles shift the albedo slightly toward blue pearl.
            glint=.438
            fresnel=L.create_material_expression(mat,u.MaterialExpressionFresnel,-1000,-740)
            tint=L.create_material_expression(mat,u.MaterialExpressionVectorParameter,-880,-540)
            tint.set_editor_property('parameter_name','PearlEdge')
            tint.set_editor_property('default_value',u.LinearColor(.91,1.016,1.13,1.))
            edge=L.create_material_expression(mat,u.MaterialExpressionMultiply,-550,-490)
            wire(dye,'RGB',edge,'A')
            wire(tint,'RGB',edge,'B')
            tone=L.create_material_expression(mat,u.MaterialExpressionLinearInterpolate,-250,-420)
            wire(dye,'RGB',tone,'A')
            wire(edge,'',tone,'B')
            wire(fresnel,'',tone,'Alpha')
            wire(tone,'',attrs,'BaseColor')
        wire(param('SurfaceSpecular',glint,-200),'',attrs,'Specular')
        if textile:
            tint=L.create_material_expression(mat,u.MaterialExpressionMultiply,-295,-440)
            wire(dye,'RGB',tint,'A')
            wire(param('NapTint',.185,-515),'',tint,'B')
            wire(tint,'',attrs,'SubsurfaceColor')
            wire(param('NapWeight',.115,-360),'',attrs,'ClearCoat')
        L.layout_material_expressions(mat)
    if L.recompile_material(mat):raise RuntimeError(name)
    return save(mat,stamp)
def contour_snapshot(name):
    path=dest+'/'+name
    restore=batch/('BeforeYokeBinding' if stride_batch else 'BeforeSleeveAndLOD')
    if bias_batch:restore=batch/'BeforeSleeveSupport'
    if carry_batch:restore=batch/'BeforeFit'
    receipt_before=json.loads((restore/'published.json').read_bytes())['assets'][path+'.'+name]
    if sha(restore/(name+'.uasset'))!=receipt_before['sha256'] or sha(disk(path))!=receipt_before['sha256']:
        raise RuntimeError('Garment package differs from snapshot '+name)
    if name.startswith('SK_') and sha(restore/('Traveler.json' if carry_batch else 'WhiteDragon.json'))!=receipt_before['source_sha']:
        raise RuntimeError('Incorrect garment source snapshot')
    return prior(path,receipt_before['source_sha'])
def settings():
    name='DA_Aft_HeadLevels' if head_batch else 'DA_Aft_ClothingLevels'
    prev=prior(dest+'/'+name,owner)
    if prev and not contour_batch:return prev
    if prev and contour_batch:
        if E.get_metadata_tag(prev,'AfternoonLevels')=='Authored-1':return prev
        if tide_batch:raise RuntimeError('Unrecognised R9 level setup')
        prev=contour_snapshot(name)
    factory=u.DataAssetFactory();factory.set_editor_property('data_asset_class',u.SkeletalMeshLODSettings)
    policy=prev or A.create_asset(name,dest,u.SkeletalMeshLODSettings,factory)
    levels=[]
    garment_lods=[(1.,1.),(.36,.35),(.135,.13)] if fitted_batch else [(1.,1.),(.49,.37),(.19,.155)]
    if atelier:garment_lods=[(1.,1.),(.31,.405),(.109,.145)]
    if shell_batch:garment_lods=[(1.,1.),(.30,.4),(.104,.14)]
    if nacre_batch:garment_lods=[(1.,1.),(.267,.40),(.09,.14)]
    if contour_batch:garment_lods=[(1.,1.),(1.,.44),(1.,.152)]
    head_lods=[(1.,1.),(1.,.30),(1.,.106)] if wisp_batch else [(1.,1.),(.52,.29),(.22,.095)]
    for i,(fraction,screen) in enumerate(head_lods if head_batch else garment_lods):
        group=u.SkeletalMeshLODGroupSettings()
        reduction=group.get_editor_property('reduction_settings')
        for k,val in dict(base_lod=i if (contour_batch or wisp_batch) else 0,num_of_triangles_percentage=fraction,num_of_vert_percentage=fraction,
            max_bones_per_vertex=8,enforce_bone_boundaries=True,merge_coincident_vert_bones=False,welding_threshold=0.,recalc_normals=False,lock_edges=True).items():
            reduction.set_editor_property(k,val)
        group.set_editor_property('screen_size',u.PerPlatformFloat(default=screen))
        group.set_editor_property('reduction_settings',reduction);levels.append(group)
    policy.set_editor_property('lod_groups',levels)
    if contour_batch:E.set_metadata_tag(policy,'AfternoonLevels','Authored-1')
    return save(policy,owner)
def publish(mode,materials,slots,inputs=out):
    f=inputs/(mode+'.json');stamp=sha(f)
    name='SK_Afternoon_'+mode+('_Fitted_Kaitlin' if fitted_batch else '_Kaitlin')
    if atelier:name='SK_Afternoon_'+mode+'_Atelier_Kaitlin'
    if shell_batch:name='SK_Afternoon_'+mode+'_Shell_Kaitlin'
    if nacre_batch:name='SK_Afternoon_'+mode+'_Nacre_Kaitlin'
    if contour_batch:name='SK_Afternoon_'+mode+'_Contour_Kaitlin'
    if tide_batch:name='SK_Afternoon_'+mode+'_Tide_Kaitlin'
    if stride_batch:name='SK_Afternoon_'+mode+'_Stride_Kaitlin'
    if bias_batch:name='SK_Afternoon_'+mode+'_Bias_Kaitlin'
    if sky_batch:name='SK_Afternoon_'+mode+'_Sky_Kaitlin'
    if lantern_batch:name='SK_Afternoon_'+mode+'_Lantern_Kaitlin'
    if wisp_batch:name='SK_Afternoon_'+mode+'_Wisp_Kaitlin'
    if carry_batch:name='SK_Afternoon_'+mode+'_Carry_Kaitlin'
    path=dest+'/'+name
    sk=None
    if ((contour_batch and not tide_batch) or stride_batch or carry_batch) and E.does_asset_exist(path) and path not in dirty:
        if E.get_metadata_tag(load(path),'AfternoonSource')!=stamp:sk=contour_snapshot(name)
    if fitted_batch and mode in ('Traveler','WhiteDragon') and E.does_asset_exist(path) and path not in dirty:
        # Narrow, one-way migration from the first R4 bake, only after saving the
        # two earlier meshes outside Content. Never take over a concurrent edit.
        old=batch/'BeforeFold'
        backup=old/(name+'.uasset')
        materialized=old/(mode+'.json')
        if backup.is_file() and materialized.is_file() and (old/'published.json').is_file():
            snap=json.loads((old/'published.json').read_bytes())['assets'][path+'.'+name]
            if sha(backup)==snap['sha256']==sha(disk(path)) and sha(materialized)==snap['source_sha'] and stamp!=snap['source_sha']:
                sk=prior(path,snap['source_sha'])
    if not sk and prior(path,stamp):return
    data=json.loads(f.read_bytes())
    if not sk:sk=A.duplicate_asset(name,dest,donor)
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
    if carry_batch:
        colors=[u.LinearColor(x/255.,0.,0.,1.) for x in data['motion']]
        u.GeometryScript_VertexColors.set_mesh_per_vertex_colors(dm,u.GeometryScript_List.convert_array_to_color_list(colors))
        for key in ['positive_bounds_extension','negative_bounds_extension']:
            sk.set_editor_property(key,u.Vector(7.,7.,7.))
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
    manual=contour_batch or (wisp_batch and mode=='Hood')
    if manual:
        import runpy
        runpy.run_path(str(P/'Tools/GarmentLab/Afternoon/Contour/distance_ue.py'),init_globals=dict(globals(),target_mesh=sk,options=opts,level_base=mode))
    sk.set_editor_property('lod_settings',policy)
    if not manual and not S.regenerate_lod(sk,3,True,False):raise RuntimeError('LOD '+mode)
    save(sk,stamp,source_triangles=len(data['triangles']),levels=S.get_lod_count(sk),binding=sk.skeleton.get_path_name())
if sha(disk(rig['source']['ref']))!=rig['source']['sha256']:raise RuntimeError('Body changed during authoring')
donor=load(rig['source']['ref'])
native,_=G.copy_mesh_from_skeletal_mesh(donor,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False,request_tangents=False),u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL,lod_index=0))
info=B.get_all_bones_info(native)
byname={str(b.name):int(getattr(b,'index',i)) for i,b in enumerate(info[1] if isinstance(info,tuple) else info)}
policy=load('/Game/Characters/Afternoon/Garments/R6/DA_Aft_ClothingLevels') if carry_batch else settings()
if carry_batch:
    import runpy
    runpy.run_path(str(P/'Tools/GarmentLab/Afternoon/Carry/material.py'),init_globals=dict(globals()))
elif sky_batch:
    import runpy
    runpy.run_path(str(P/'Tools/GarmentLab/Afternoon/Sky/materials.py'),init_globals=dict(globals()))
    if lantern_batch:
        day='/Game/Characters/Afternoon/Garments/R6'
        policy=load(day+'/DA_Aft_ClothingLevels')
        publish('Traveler',[load(day+'/Materials/M_Aft_'+k) for k in ('Cloth','Findings','Trims')],
                ['Woven','Findings','BiasAndTurnbacks'])
elif head_batch:
    import runpy
    runpy.run_path(str(P/'Tools/GarmentLab/Afternoon/Heads/optics.py'),init_globals=dict(globals()))
else:
    materials=[surface('Cloth'),surface('Findings')]
    slots=['Woven','Findings']
    if atelier or shell_batch:
        materials.append(surface('Trims'))
        slots.append('BiasAndTurnbacks')
    if not nacre_batch:publish('Traveler',materials,slots)
    if shell_batch:
        materials.append(surface('Keratin'))
        slots.append('IvoryScales')
    if nacre_batch:
        materials.append(surface('Hide'))
        slots.append('TannedHide')
    if contour_batch:
        materials.append(surface('Calfskin'))
        slots.append('BootCalfskin')
    publish('WhiteDragon',materials,slots)
    if contour_batch:
        import runpy
        runpy.run_path(str(P/'Tools/GarmentLab/Afternoon/Contour/lods.py'),init_globals=dict(globals()))
    if fitted_batch or (shell_batch and not nacre_batch):
        hood=src/'Hood/Game'
        glass=[load('/Game/Characters/Afternoon/Heads/R2/Materials/M_Aft_'+label) for label in
               ('ChasedBrass','Sea','FoldedPaper','PolishedGlass')]
        publish('Hood',[surface('Hood',hood),*glass],['Indigo','Brass','Sea','Paper','Glass'],hood)
u.log('AFTERNOON_COMPLETE '+str(receipt))
