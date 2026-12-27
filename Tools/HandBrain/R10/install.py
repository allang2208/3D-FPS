"""Build only the HandBrain ground seal. Save dependencies before switching the BP."""
from pathlib import Path
import json, hashlib
import unreal as u

root=Path(__file__).resolve().parents[3]
dest='/Game/Monsters/HandBrain/SigilR10'
batch=Path('F:/FPSGAMEData/ArtProduction/HandBrain/SigilR10_20261227')
texname='T_HB10_BloodSigil_2K'
matname='M_HB10_BloodSigil'
src=root/'SourceAssets/HandBrain20260910/SigilR10'/(texname+'.png')
lib=u.EditorAssetLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
ed=u.MaterialEditingLibrary
def load(path):
    a=u.load_asset(path)
    if not a:raise RuntimeError(path)
    return a
def setp(o,**kw):
    for key,val in kw.items():o.set_editor_property(key,val)
    return o
def save(a):
    if not lib.save_loaded_asset(a,False):raise RuntimeError(a.get_path_name())
    u.log('HB10 SAVED '+a.get_path_name())
def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()
bpfile=Path('Content/Monsters/HandBrain/BP_HandBrain.uasset')
bp=load('/Game/Monsters/HandBrain/BP_HandBrain')
cdo=u.get_default_object(bp.generated_class())
prior=sha(root/bpfile)
old=cdo.get_editor_property('palm_material').get_path_name().split('.')[0]
if old not in ('/Game/Monsters/HandBrain/CombatR3/M_HandBrain_Grasp_R3',dest+'/'+matname):
    raise RuntimeError('Different active warning '+old)
if prior!=sha(batch/'Before'/bpfile) and old!=dest+'/'+matname:
    raise RuntimeError('Concurrent blueprint edit')
lib.make_directory(dest)
if not lib.does_asset_exist(dest+'/'+texname):
    task=setp(u.AssetImportTask(),filename=str(src),destination_path=dest,destination_name=texname,
              automated=True,replace_existing=False,save=False)
    tools.import_asset_tasks([task])
tex=load(dest+'/'+texname)
setp(tex,srgb=False,compression_settings=u.TextureCompressionSettings.TC_BC7,
     address_x=u.TextureAddress.TA_CLAMP,address_y=u.TextureAddress.TA_CLAMP,
     lod_group=u.TextureGroup.TEXTUREGROUP_EFFECTS,filter=u.TextureFilter.TF_TRILINEAR,
     max_texture_size=2048,never_stream=False)
for name in ('TMGS_SHARPEN2','TMGS_SHARPEN_2'):
    if hasattr(u.TextureMipGenSettings,name):
        setp(tex,mip_gen_settings=getattr(u.TextureMipGenSettings,name))
        break
save(tex)
path=dest+'/'+matname
mat=load(path) if lib.does_asset_exist(path) else tools.create_asset(matname,dest,u.Material,u.MaterialFactoryNew())
ed.delete_all_material_expressions(mat)
setp(mat,blend_mode=u.BlendMode.BLEND_ADDITIVE,shading_model=u.MaterialShadingModel.MSM_UNLIT,
     two_sided=True,enable_responsive_aa=True,disable_depth_test=False)
def node(kind,x,y,**kw):
    return setp(ed.create_material_expression(mat,getattr(u,'MaterialExpression'+kind),x,y),**kw)
def link(a,output,b,slot):
    if not ed.connect_material_expressions(a,output,b,slot):raise RuntimeError('pin '+slot)
pins={'UV':node('TextureCoordinate',-900,-430),'Time':node('Time',-900,-320)}
for i,key in enumerate(('Progress','Fade','PulseFlash','RunePhase')):
    pins[key]=node('ScalarParameter',-900,-205+130*i,parameter_name=key,default_value=1. if key=='Fade' else 0.)
pins['EyeInv']=node('EyeAdaptationInverse',-900,335)
pins['ArcaneTex']=node('TextureObject',-900,460,texture=tex,sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
pins['GroundMask']=node('VertexColor',-900,680)
shader=Path(__file__).with_name('BloodSigil.ush')
code=node('Custom',-480,0,description='HB10 Blood Seal',inputs=[setp(u.CustomInput(),input_name=k) for k in pins],
          output_type=u.CustomMaterialOutputType.CMOT_FLOAT4,code=shader.read_text(encoding='utf8'))
for k,v in pins.items():link(v,'A' if k=='GroundMask' else '',code,k)
for alpha,prop in ((False,u.MaterialProperty.MP_EMISSIVE_COLOR),(True,u.MaterialProperty.MP_OPACITY)):
    split=node('ComponentMask',-130,140 if alpha else 0,r=not alpha,g=not alpha,b=not alpha,a=alpha)
    link(code,'',split,str(ed.get_material_expression_input_names(split)[0]))
    if not ed.connect_material_property(split,'',prop):raise RuntimeError(str(prop))
ed.recompile_material(mat)
save(mat)
if sha(root/bpfile)!=prior:raise RuntimeError('Blueprint changed before save')
if old!=path:
    setp(cdo,palm_material=mat)
    save(bp)
record=dict(material=path,previous=old,prior_sha256=prior,blueprint_sha256=sha(root/bpfile),
            texture=dest+'/'+texname,source_sha256=sha(src),shader_sha256=sha(shader),
            saved={key:sha(root/'Content/Monsters/HandBrain/SigilR10'/(key+'.uasset')) for key in (texname,matname)})
(batch/'install.json').write_text(json.dumps(record,indent=2),encoding='utf8')
u.log('HB10 INSTALLED '+path)
