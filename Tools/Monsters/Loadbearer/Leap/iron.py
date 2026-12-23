"""Keep the welded Meshy pommel intact; apply only the two simulated pendant swings."""
from pathlib import Path
import os,json
import unreal as u
E=u.EditorAssetLibrary;L=u.MaterialEditingLibrary
root=Path(os.environ['LB_ART'])
source='/Game/Monsters/Loadbearer/AxeV2/M_LB_DoubleAxe'
dst='/Game/Monsters/Loadbearer/IronV15/M_LB_LooseIron'
if not E.does_directory_exist(dst.rsplit('/',1)[0]):E.make_directory(dst.rsplit('/',1)[0])
if E.does_asset_exist(dst):raise RuntimeError('Existing material: use a clean isolated host')
mat=E.duplicate_asset(source,dst)
if not mat:raise RuntimeError('Missing donor material')
def node(cls,x,y,**kw):
    n=L.create_material_expression(mat,cls,x,y)
    for k,v in kw.items():n.set_editor_property(k,v)
    return n
def wire(src,output,to,name):
    if not L.connect_material_expressions(src,output,to,name):raise RuntimeError(name)
p=node(u.MaterialExpressionLocalPosition,-1040,730,included_offsets=u.PositionIncludedOffsets.EXCLUDE_OFFSETS)
values=[]
for index,label in enumerate(['RingA','RingB']):
    values.append(node(u.MaterialExpressionVectorParameter,-1040,920+210*index,
        parameter_name=label,default_value=u.LinearColor(0.,0.,0.,1.),
        use_custom_primitive_data=True,primitive_data_index=4*index))
pins=[]
for label in ['Rest','JointA','JointB']:
    pin=u.CustomInput();pin.set_editor_property('input_name',label);pins.append(pin)
code="""
float radial = dot(Rest, float3(-0.23445602,0.81414138,0.53122894));
float along = -dot(Rest, float3(0.97207251,0.19057112,0.13695869));
float outer = smoothstep(8.5,11.5,radial)*smoothstep(55.5,62.5,along);
if (outer < 0.0001) return float3(0,0,0);
float distal = smoothstep(20.0,27.0,radial)*smoothstep(63.0,68.0,along);
float3 anchor = float3(-60.977765,3.451372,4.505573);
float3 hinge = float3(-71.999660,3.783011,1.956484);
float3 qa = JointA.xyz, qb = JointB.xyz;
float wa = sqrt(saturate(1.0-dot(qa,qa)));
float wb = sqrt(saturate(1.0-dot(qb,qb)));
float3 p = Rest-anchor;
float3 baseDelta = 2.0*cross(qa,cross(qa,p)+wa*p);
float3 mid = hinge-anchor;
float3 midDelta = 2.0*cross(qa,cross(qa,mid)+wa*mid);
float3 tip = Rest-hinge;
float3 endDelta = midDelta+2.0*cross(qb,cross(qb,tip)+wb*tip);
return outer*lerp(baseDelta,endDelta,distal);
"""
swing=node(u.MaterialExpressionCustom,-665,810,description='Loadbearer weighted pommel',code=code,
    inputs=pins,output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
wire(p,'',swing,'Rest')
for val,key in zip(values,['JointA','JointB']):wire(val,'RGB',swing,key)
world=node(u.MaterialExpressionTransform,-260,810,transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
        transform_type=u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
wire(swing,'',world,str(L.get_material_expression_input_names(world)[0]))
if not L.connect_material_property(world,'',u.MaterialProperty.MP_WORLD_POSITION_OFFSET):raise RuntimeError('WPO')
errors=L.recompile_material(mat)
if errors:raise RuntimeError(str(errors))
if not E.save_loaded_asset(mat,False):raise RuntimeError('save')
(root/'Receipts/iron.json').write_text(json.dumps([mat.get_path_name()]))
u.log_warning('LOADBEARER_COMPLETE_iron')
