"""V11 | Synchronous longitudinal travel for the existing Heavy Hydraulic game mesh.

Run in Blender 5.1 with --background --factory-startup --python step14_v11_axial.py.
The UE shader already provides part ratios and two vector inputs. The component
now feeds both inputs from a single stroke. Do not reimport V10's pre-skin FBX.
"""
import bpy
import json
from pathlib import Path
from mathutils import Matrix, Vector

ROOT=Path(__file__).resolve().parents[2]
BASE=Path("F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214")
SOURCE=BASE/"V10_Molten_20261215/Blend/HK416_HeavyHydraulic_V10_Editable.blend"
DEST=BASE/"V11_Axial_20261215"
EDIT=DEST/"Blend/HK416_HeavyHydraulic_V11_Axial.blend"
EDIT.parent.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
bpy.context.preferences.filepaths.save_version=0
scene=bpy.context.scene

# Only the direction vector is needed here. Do not inherit translation or scale.
authoring=json.loads((ROOT/"SourceAssets/HK416Reworked20260930/authoring.json").read_text(encoding="utf-8"))
axis=(Matrix(authoring["root_matrix"]).to_3x3() @ Vector((0,1,0))).normalized()
scene["HH_IdlePeriod"]=1.
scene["HH_Idle"]=1.
scene["HH_Stacks"]=0
scene["HH_StrokeMS"]=1000.
scene["HH_Heavy"]=0
for key in ("HH_FireUpper","HH_FireLower"):
    if key in scene:
        scene.driver_remove('["'+key+'"]')
        del scene[key]

def control(key, default, lo, hi, description):
    scene[key]=default
    scene.id_properties_ui(key).update(min=lo,max=hi,description=description)
control("HH_ADS",0.,0.,1.,"Sight blend; only attenuates standby motion")
control("HH_Start",0.,0.,1.,"Last normalized slide position before a keyframed impulse")

# Keep the derived channels off the scene whose render FPS drives the phase.
clock=bpy.data.objects.new("HH Axial Driver",None)
clock.hide_render=True
clock.empty_display_size=.01
scene.collection.objects.link(clock)

def bind(owner, field, expression, paths):
    d=owner.driver_add(field).driver
    d.type="SCRIPTED"
    for name,source in paths.items():
        v=d.variables.new()
        v.name=name
        v.type="SINGLE_PROP"
        derived=source in clock.keys()
        v.targets[0].id_type="OBJECT" if derived else "SCENE"
        v.targets[0].id=clock if derived else scene
        v.targets[0].data_path=source if source.startswith("render.") else '["'+source+'"]'
    d.expression=expression

def scalar(key,expr,**kw):
    clock[key]=0.
    bind(clock,'["'+key+'"]',expr,kw)

# One clock, one displacement. Retraction, short dwell, extension, front dwell.
scalar("HH_Phase","((frame-1)*base*(1+.19*s+.25*h)/(fps*period))%1.0",
       base="render.fps_base",fps="render.fps",period="HH_IdlePeriod",s="HH_Stacks",h="HH_Heavy")
scalar("HH_DriveMS","42-14*s/6 if h else 28-10*s/6",s="HH_Stacks",h="HH_Heavy")
scalar("HH_HoldMS","33-9*s/6 if h else 14-5*s/6",s="HH_Stacks",h="HH_Heavy")
scalar("HH_EndMS","182-50*s/6 if h else 96-34*s/6",s="HH_Stacks",h="HH_Heavy")
scalar("HH_Impulse","start*(1-smoothstep(0,d,t))+smoothstep(0,d,t)*(4.2*h+(27.3+11*s/6 if h else 24+2.5*s)*(1-smoothstep(d+hold,stop,t)))/42.5",
       start="HH_Start",d="HH_DriveMS",hold="HH_HoldMS",stop="HH_EndMS",t="HH_StrokeMS",s="HH_Stacks",h="HH_Heavy")
scalar("HH_Travel","min(1.,kick+a*smoothstep(max(160,stop+10),max(160,stop+10)+330,t)*(17.5+2.75*s)*(1-.14*ads)*smoothstep(0,.42,p)*(1-smoothstep(.47,.97,p))/42.5)",
       kick="HH_Impulse",a="HH_Idle",stop="HH_EndMS",t="HH_StrokeMS",s="HH_Stacks",ads="HH_ADS",p="HH_Phase")

# Merge both authored displacement maps and project onto the longitudinal
# direction. Preserve the signed short travel of each sleeve and fixed anchor.
for name in ("HH_HydraulicHousing","HH_HydraulicPistons"):
    obj=bpy.data.objects[name]
    keys=obj.data.shape_keys
    basis=keys.reference_key
    upper=keys.key_blocks["HH Upper"+(" sleeves" if name.endswith("Housing") else "")]
    lower=keys.key_blocks["HH Lower"+(" sleeves" if name.endswith("Housing") else "")]
    distances=[axis.dot((upper.data[i].co-v.co)+(lower.data[i].co-v.co)) for i,v in enumerate(basis.data)]
    for old in (upper,lower): old.driver_remove("value")
    obj.shape_key_remove(lower)
    obj.shape_key_remove(upper)
    key=obj.shape_key_add(name="HH Fore-Aft",from_mix=False)
    for i,v in enumerate(basis.data):
        key.data[i].co=v.co+axis*distances[i]
    bind(key,"value","stroke",{"stroke":"HH_Travel"})
    obj["UE_Motion"]="V11: one fore/aft stroke, both UE vector inputs locked together; keep V10 motion masks."

# The frame range loops one full zero-stack cycle. Neither the rig's FPS nor
# any other action curves are changed.
scene.frame_start=1
scene.frame_end=max(2,round(scene.render.fps/scene.render.fps_base))
scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(EDIT),relative_remap=True)
(DEST/"authoring_receipt.json").write_text(json.dumps({"source":str(SOURCE),"blend":str(EDIT),
    "driver":"HH_Travel","shape":"HH Fore-Aft","axis":"longitudinal",
    "ue_geometry":"V10","timing":[.42,.47,.97,1.]},indent=2),encoding="utf-8")
print("HH11_SAVED",EDIT,flush=True)
