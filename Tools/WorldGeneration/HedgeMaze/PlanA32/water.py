from pathlib import Path
import unreal as u
exec((Path(__file__).parent/"common.py").read_text(encoding="utf8"))
exec((recipe.parent/"PlanA20/lib.py").read_text(encoding="utf8"))
folder=out+"/Meshes"
materials=out+"/Materials"
textures=out+"/Textures"
for d in [materials,textures,folder]:lib.make_directory(d)
sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
def clone(source,target):
    clean(target)
    obj=must(target) if lib.does_asset_exist(target) else lib.duplicate_asset(source,target)
    if not obj:raise RuntimeError("Cannot duplicate "+source)
    obj.modify()
    return obj
def package(obj):
    return obj.get_path_name().split('.')[0]

# Keep the native SingleLayerWater graph. The parent and roman fountain instance are inputs only.
donor="/Game/Props/RomanFountain20260917/Materials/MIC_FountainWaveWater"
ref=must(donor)
base=ref.get_base_material()
if base.get_name()!="M_FountainWaveWaterV3" or base.get_editor_property("shading_model")!=u.MaterialShadingModel.MSM_SINGLE_LAYER_WATER:
    raise RuntimeError("Not the approved Clearwater fountain parent: "+package(base))
water=clone(donor,materials+"/MI_HM_A32_ClearwaterFont")
parent=base
if not base.get_editor_property("used_with_instanced_static_meshes"):
    parent=clone(package(base),materials+"/M_HM_A32_ClearwaterFont")
    parent.set_editor_property("used_with_instanced_static_meshes",True)
    ed.recompile_material(parent)
    save(parent)
    ed.set_material_instance_parent(water,parent)
# Sub-centimetre movement on the eight-sided disc. The parent also supplies
# world-space spectral normals and view-dependent refraction over the real stone bottom.
settings=dict(WaveHeight=.23,NormalSlope=1.04,FountainScale=1.,Wave1Length=44.,Wave1Amp=.43,Wave1Speed=1.04,
    Wave2Length=23.,Wave2Amp=.23,Wave2Speed=1.38,NoiseStrength=.135,NoiseScale=34.,NoiseSpeed=.074,
    RippleStrength=0.,NativeWaveScale=.145,NativeCausticPatchCm=84.,NativeCausticStrength=.24)
params=set(map(str,ed.get_scalar_parameter_names(base)))
if not {'NativeWaveScale','WaveHeight'}.issubset(params):raise RuntimeError(str(params))
for key,val in settings.items():
    if key in params:ed.set_material_instance_scalar_parameter_value(water,key,val)
# Account for the shallow optical path through ~5 cm of water.
ed.set_material_instance_vector_parameter_value(water,'NativeAbsorptionPerCm',u.LinearColor(.019,.0056,.0078,0))
ed.set_material_instance_vector_parameter_value(water,'NativeScatteringPerCm',u.LinearColor(.00085,.0018,.00215,0))
ed.update_material_instance(water)
save(water)
path=hm+"/MeshesV12/SM_HM_V12_GothicCloisterFont"
font=clone(path,folder+"/SM_HM_A32_CloisterFont")
slots=must(path).get_editor_property('static_materials')
idx,=[i for i,m in enumerate(slots) if m.material_interface and m.material_interface.get_name()=="M_HM_V12_StillDarkWater"]
font.set_material(idx,water)
save(font)
receipt("water",dict(font=package(font),source=path,slot=idx,water=package(water),parent=package(parent),origin=package(base),settings={k:v for k,v in settings.items() if k in params}))
print("HM32 Saved",package(font),idx,package(parent))
