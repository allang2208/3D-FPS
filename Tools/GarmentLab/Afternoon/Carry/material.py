"""Use the project's packed backpack displacement convention on the moving findings only."""
from pathlib import Path
day='/Game/Characters/Afternoon/Garments/R6/Materials/'
folder=dest+'/Materials'
if not E.does_directory_exist(folder):E.make_directory(folder)
def motion():
    key='M_Aft_TensionedSling'
    stamp=sha(Path(__file__))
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
    def field(args):
        return custom('Two leather anchors','float3 q=Position-Pivot;return saturate(Mask)*(float3(dot(RowX,q),dot(RowY,q),dot(RowZ,q))+Shift);',
                      [('Position',pos,''),*args,('Mask',mask,'R')])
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
loadout=[load(day+'M_Aft_'+k) for k in ('Cloth','Findings','Trims')]
publish('Traveler',loadout+[motion()],['Woven','Findings','BiasAndTurnbacks','Suspension'])
