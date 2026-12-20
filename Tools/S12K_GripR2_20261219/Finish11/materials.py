"""Build the S12K receiver finish in a private UE host."""
import unreal as u,os,json,math,gc
from pathlib import Path
from array import array
O=Path(os.environ['S12K_WORK']);A=Path(os.environ['S12K_ART']);B=Path(os.environ['S12K_BATCH'])
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=(B/'Native').resolve():raise RuntimeError('Use the private game package host')
E=u.EditorAssetLibrary;AT=u.AssetToolsHelpers.get_asset_tools();L=u.MaterialEditingLibrary;G=u.GeometryScript_AssetUtils;Q=u.GeometryScript_MeshQueries;LS=u.GeometryScript_List;ED=u.GeometryScript_MeshEdits;BW=u.GeometryScript_BoneWeights;MT=u.GeometryScript_Materials
read=lambda f:json.loads(f.read_text('utf8'))
folder='/Game/Weapons/Saiga12K/Finish11'
receipt={}
def load(p):
 a=u.load_asset(p)
 if not a:raise RuntimeError('Missing '+p)
 return a
def save(a):
 if not E.save_loaded_asset(a,False):raise RuntimeError(a.get_path_name())
 receipt[a.get_path_name()]=True
 (O/'surface_saved.json').write_text(json.dumps(receipt,indent=1),'utf8')
 print('F11_SAVED',a.get_name(),flush=True)
def node(m,cls,**kw):
 n=L.create_material_expression(m,cls)
 for k,v in kw.items():n.set_editor_property(k,v)
 return n
def custom(m,label,code,pins,size):
 n=node(m,u.MaterialExpressionCustom,description=label,code=code,output_type=getattr(u.CustomMaterialOutputType,'CMOT_FLOAT'+str(size)))
 ins=[]
 for key in pins:
  x=u.CustomInput();x.set_editor_property('input_name',key);ins.append(x)
 n.set_editor_property('inputs',ins)
 for k,v in pins.items():
  if not L.connect_material_expressions(v,'',n,k):raise RuntimeError(k)
 return n
def matgraph():
 name='M_S12K_Finish11'
 if E.does_asset_exist(folder+'/'+name):return load(folder+'/'+name)
 m=AT.create_asset(name,folder,u.Material,u.MaterialFactoryNew())
 m.set_editor_property('two_sided',True)
 m.set_editor_property('used_with_skeletal_mesh',True)
 m.set_editor_property('used_with_morph_targets',True) if hasattr(m,'used_with_morph_targets') else None
 coords=[node(m,u.MaterialExpressionTextureCoordinate,coordinate_index=i) for i in range(3)]
 tex=node(m,u.MaterialExpressionTextureObjectParameter,parameter_name='SurfaceGrain',texture=load('/Game/Weapons/WeaponSurface/Textures/T_WS_Grain'),sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
 def val(key,f):return node(m,u.MaterialExpressionScalarParameter,parameter_name=key,default_value=f)
 clr=node(m,u.MaterialExpressionVectorParameter,parameter_name='FinishColor',default_value=u.LinearColor(.031,.036,.041,1.))
 wet=val('WeaponWetness',0.);metal=val('Metallic',.71);rough=val('Roughness',.42)
 grain=custom(m,'Fine grain and isolated scuffs',"""
float2 uvFine = U * .176;
float4 f = Texture2DSample(T,TSampler,uvFine);
float4 g = Texture2DSample(T,TSampler,float2(-U.y,U.x)*.413+float2(.19,.43));
float4 wearMap = Texture2DSample(T,TSampler,U*.985);
return float4(f.r,g.r,wearMap.b,g.a);
""",dict(T=tex,U=coords[0]),4)
 spec=val('Specular',.30)
 strength=val('FineNormalGain',.109)
 wear=custom(m,'Thin selector travel on the lacquer only',"""
float t=(YZ.y-1.173)/3.156;
float arcDistance=abs(YZ.x-8.036-.003*t+.256*(1.-t)*(1.-t)+(Gr.r-.5)*.009);
float gap=.020+(Gr.g-.5)*.014;
float aa=max(fwidth(arcDistance)*.74,.004);
return saturate(Flag.y)*saturate(t*44)*saturate((1.-t)*30)*(1.-smoothstep(gap-aa,gap+aa,arcDistance))*(.25+Gr.r*.73);
""",dict(YZ=coords[2],Flag=coords[1],Gr=grain),1)
 dx=custom(m,'Tangent grain without broad mottling',"""
float2 uvFine = U * .176;
float2 uvStep = float2(.0009765625,0.);
float2 nb = float2(Texture2DSample(T,TSampler,uvFine+uvStep.xy).r, Texture2DSample(T,TSampler,uvFine+uvStep.yx).r);
return normalize(float3((Gr.rr-nb)*Strength,1));
""",dict(U=coords[0],Gr=grain,T=tex,Strength=strength),3)
 props={'BASE_COLOR':custom(m,'Stable blueing and local wear',"""
float microGrain = (Gr.r-.5)*.24 + (Gr.g-.5)*.116 + (Gr.a-.414)*.063;
float seat = saturate(-Data.y);
float3 tint=C.rgb*max(Data.x,.055)*(1.+microGrain);
float polish=saturate(Gr.b*(.027+.096*Met)+W);
return lerp(tint,float3(.129,.128,.121),polish)*(1.-.16*saturate(Wet))*(1.-.665*seat);
""",dict(C=clr,Data=coords[1],Gr=grain,W=wear,Wet=wet,Met=metal),3),
 'NORMAL':dx,'SPECULAR':spec,
 'ROUGHNESS':custom(m,'Blasted finish with satin edges',"""
float fineVariance=(Gr.r-.5)*.15+(Gr.a-.415)*.052+(Gr.g-.5)*.098;
float localWear=saturate((Data.x-1.26)*.48);
return clamp(Rgh+fineVariance+.068*saturate(-Data.y)-.044*W-.023*Gr.b-.026*localWear-.127*saturate(Wet),.365,.79);
""",dict(Gr=grain,Rgh=rough,W=wear,Wet=wet,Data=coords[1]),1),'METALLIC':metal}
 for k,n in props.items():
  if not L.connect_material_property(n,'',getattr(u.MaterialProperty,'MP_'+k)):raise RuntimeError(k)
 L.layout_material_expressions(m)
 errors=L.recompile_material(m)
 if errors:raise RuntimeError(str(errors))
 save(m);return m
master=matgraph()
L.get_statistics(master)
profiles={
# Base Color (linear), effective coating metallic, roughness, specular, micro normal gain
'Body':((.035,.0375,.041),.399,.519,.307,.214),
'ReceiverCover':((.026,.031,.0375),.484,.504,.265,.204),
'Barrel':((.023,.027,.033),.491,.511,.277,.189),
'GasTube':((.024,.0285,.0345),.475,.524,.272,.208),
'Bolt':((.040,.045,.052),.545,.463,.32,.090),
'ReceiverInterior':((.012,.014,.016),.24,.61,.235,.117),
'Safety':((.034,.039,.045),.468,.521,.32,.105),
'Fasteners':((.026,.029,.033),.52,.461,.305,.118),
'LaserMark':((.023,.026,.03),.28,.539,.236,.058),
'Stock':((.0165,.0175,.0185),.006,.58,.25,.278),
'StockPad':((.011,.012,.013),0.,.72,.189,.233),
'Handguard':((.017,.018,.020),.012,.564,.25,.274),
'RearGrip':((.016,.017,.018),.006,.588,.244,.27),
'Magazine':((.0162,.0175,.019),.012,.553,.244,.24)}
output={}
for part,(tint,met,rough,spec,gain) in profiles.items():
 name='MI_Saiga12K_'+part
 path=folder+'/'+name
 mi=load(path) if E.does_asset_exist(path) else AT.create_asset(name,folder,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
 L.set_material_instance_parent(mi,master)
 L.set_material_instance_vector_parameter_value(mi,'FinishColor',u.LinearColor(*tint,1.))
 params={'Metallic':met,'Roughness':rough,'Specular':spec,'FineNormalGain':gain}
 for field,value in params.items():L.set_material_instance_scalar_parameter_value(mi,field,value)
 L.update_material_instance(mi);L.get_statistics(mi);save(mi)
 output[part]=dict(path=path,color=tint,parameters=params,parent=master.get_path_name())
(O/'materials.json').write_text(json.dumps(output,indent=1),'utf8')
print('F11_COMPILED',len(output),'instances',flush=True)
