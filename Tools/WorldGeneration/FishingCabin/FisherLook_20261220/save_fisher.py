# Run inside FishingCabin/FisherLook_20261220/Stage with UE 5.8 -run=pythonscript.
import unreal as u,math,os,json
from pathlib import Path
w=Path(__file__).resolve().parent
stage=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
assert stage.name=='Stage' and stage.parent.name=='FisherLook_20261220'
src=Path(os.getenv('FPSGAME_SOURCE_ASSETS','F:/FPSGAMEData/ArtProduction/SourceAssets'))/'WorldGeneration/FishingCabin'/stage.parent.name
d=json.loads((src/'tailoring.json').read_text())
dst='/Game/ForestPathStudy/VillageRegion/FishingCabin/Fisher'
assert (stage/'Content'/dst[6:]).resolve().is_relative_to((stage/'Content').resolve())
E=u.EditorAssetLibrary;A=u.AssetToolsHelpers.get_asset_tools();L=u.MaterialEditingLibrary
S=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
E.make_directory(dst)
def save(obj):
 assert obj and obj.get_path_name().startswith(dst+'/')
 if not E.save_loaded_asset(obj,False):raise RuntimeError('Cannot save '+str(obj))
 u.log('FISHLOOK saved '+obj.get_name())
def get(n):return u.load_asset(dst+'/'+n) if E.does_asset_exist(dst+'/'+n) else None
task=u.AssetImportTask();task.automated=True;task.replace_existing=True;task.save=False
task.filename=str(src/'T_FC_Tackle.png');task.destination_path=dst
A.import_asset_tasks([task])
kit=get('T_FC_Tackle');kit.set_editor_property('srgb',True);kit.set_editor_property('never_stream',False)
save(kit)
donor=u.load_asset('/Game/ForestPathStudy/VillageRegion/LumberMill/WorkersR2/SK_WF2_Smith')
B=u.GeometryScript_BoneWeights;G=u.GeometryScript_AssetUtils;Q=u.GeometryScript_MeshQueries
slots=d['slots']
mats=[x.material_interface for x in donor.materials]+[None]
def node(c,x,y,**kw):
 ex=L.create_material_expression(mat,c,x,y)
 for k,s in kw.items():ex.set_editor_property(k,s)
 return ex
def wire(a,b,k,output=''):
 if not L.connect_material_expressions(a,output,b,k):raise RuntimeError('wire '+k+' '+output)
def prop(a,k,output=''):
 if not L.connect_material_property(a,output,k):raise RuntimeError(str(k))
def paint(slot,source,tint,rough):
 global mat
 name='M_FC_'+slot
 mat=get(name) or A.create_asset(name,dst,u.Material,u.MaterialFactoryNew())
 L.delete_all_material_expressions(mat)
 mat.set_editor_property('two_sided',True)
 mat.set_editor_property('used_with_skeletal_mesh',True)
 if source:
    root='/Game/Characters/VillageBlacksmithNPC20261118/BodyOutfit/Textures/T_Smith_'+source
    tex=u.load_asset(root+'_BC');nt=u.load_asset(root+'_N');mask=u.load_asset(root+'_ORM')
 else:tex=kit
 albedo=node(u.MaterialExpressionTextureSample,-850,-350,texture=tex,sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
 if source:
    # Retain the worker cloth grain and abrasion from the source PBR surfaces.
    grade=node(u.MaterialExpressionMultiply,-325,-250)
    dye=node(u.MaterialExpressionVectorParameter,-672,-90,parameter_name='Dye',default_value=u.LinearColor(*tint,1.))
    contrast=node(u.MaterialExpressionMultiply,-644,-430,const_b=.48)
    wire(albedo,contrast,'A','R' if source=='Apron' else 'G')
    bias=node(u.MaterialExpressionAdd,-497,-428,const_b=.048 if source=='Apron' else .022)
    wire(contrast,bias,'A')
    wire(bias,grade,'A')
    wire(dye,grade,'B')
    prop(grade,u.MaterialProperty.MP_BASE_COLOR)
    normal=node(u.MaterialExpressionTextureSample,-810,482,texture=nt,sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    prop(normal,u.MaterialProperty.MP_NORMAL,'RGB')
    sm=node(u.MaterialExpressionTextureSample,-840,159,texture=mask,sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    prop(sm,u.MaterialProperty.MP_AMBIENT_OCCLUSION,'R')
    mul=node(u.MaterialExpressionMultiply,-465,180,const_b=.26)
    wire(sm,mul,'A','G')
    add=node(u.MaterialExpressionAdd,-282,157,const_b=rough-.175);wire(mul,add,'A')
    prop(add,u.MaterialProperty.MP_ROUGHNESS)
 else:
    prop(albedo,u.MaterialProperty.MP_BASE_COLOR,'RGB')
    prop(node(u.MaterialExpressionConstant,-364,116,r=rough),u.MaterialProperty.MP_ROUGHNESS)
 prop(node(u.MaterialExpressionConstant,-276,347,r=.28),u.MaterialProperty.MP_SPECULAR)
 L.recompile_material(mat);save(mat)
 mats[slots.index(slot)]=mat
paint('Linen','Linen',(6.15,4.93,3.39),.83)
paint('Apron','Apron',(.117,.344,.45),.61)
paint('Saddle','Saddle',(1.77,.72,.38),.65)
paint('Twill','Twill',(.49,.55,.61),.84)
paint('Tackle',None,None,.70)
name='SK_FC_Fisher'
out=get(name) or A.duplicate_asset(name,dst,donor)
if not out or out==donor:raise RuntimeError('Private copy required')
if S.get_lod_count(out)>1:S.remove_lods(out,list(range(S.get_lod_count(out)-1,0,-1)))
dm,ok=G.copy_mesh_from_skeletal_mesh(donor,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(),u.GeometryScriptMeshReadLOD())
assert ok==u.GeometryScriptOutcomePins.SUCCESS
base=dm.get_vertex_count();nf=dm.get_triangle_count()
if base!=len(d['positions']):raise RuntimeError('Pattern no longer matches workwear')
u.GeometryScript_MeshEdits.set_all_mesh_vertex_positions(dm,u.GeometryScript_List.convert_array_to_vector_list([u.Vector(*p) for p in d['positions']]))
buf=u.GeometryScriptSimpleMeshBuffers(vertices=[u.Vector(*p) for p in d['vertices']],normals=[u.Vector(*n) for n in d['normals']],uv0=[u.Vector2D(*x) for x in d['uv0']],triangles=[u.IntVector(*t) for t in d['faces']])
u.GeometryScript_MeshEdits.append_buffers_to_mesh(dm,buf,8,True)
if dm.get_vertex_count()!=base+len(d['vertices']):raise RuntimeError('Noncompact geometry')
for j,weights in enumerate(d['weights']):
 B.set_vertex_bone_weights(dm,base+j,[u.GeometryScriptBoneWeight(bone_index=idx,weight=float(val)) for idx,val in weights])
for j in range(nf,dm.get_triangle_count()):u.GeometryScript_Materials.set_triangle_material_id(dm,j,8,True)
opts=u.GeometryScriptCopyMeshToAssetOptions(replace_materials=True,new_materials=mats,new_material_slot_names=slots,
 enable_recompute_normals=False,enable_recompute_tangents=True,bone_hierarchy_mismatch_handling=u.GeometryScriptBoneHierarchyMismatchHandling.REMAP_GEOMETRY_TO_REFERENCE_SKELETON)
_,ok=G.copy_mesh_to_skeletal_mesh(dm,out,opts,u.GeometryScriptMeshWriteLOD(lod_index=0))
if ok!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('Skeletal write')
if not S.regenerate_lod(out,3,True,False):raise RuntimeError('Could not generate LODs')
save(out)
(w/'wardrobe.json').write_text(json.dumps(dict(mesh=out.get_path_name(),source=donor.get_path_name(),lods=S.get_lod_count(out),materials=[x.get_path_name() for x in mats],pattern=base,tackle=len(d['vertices'])),indent=2))
