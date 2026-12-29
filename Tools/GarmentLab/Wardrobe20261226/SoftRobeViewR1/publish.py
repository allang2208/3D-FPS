"""Publish six sleeve materials and a local-view derivative of the blue robe skirt."""
import json
from pathlib import Path
import runpy
import sys

HERE=Path(__file__).resolve().parent
P=HERE.parents[3]
sys.path.insert(0,str(P/'Tools/Build'))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__)
import unreal as u
common=runpy.run_path(str(HERE.parent/'BlueMageCuffR1/publish.py'),run_name='robe_surface_library')
E,L,A=common['E'],common['L'],common['A']
wire=common['wire']
BATCH='SoftRobeViewR1'
DEST=common['WARD']+'Wardrobe20261226/'+BATCH
EM='/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Mage/Textures/T_EM_'
OS=common['WARD']+'ObservatoryScholarSet20261208/Textures/T_OS_'
ROLES=('Fabric','Cuff','Lining')

def surface(tag,role):
    # Match the originals' UV densities, colour grading, metallic masks
    # and specular response. Motion is the same across the stitched seams.
    index=ROLES.index(role)
    if tag=='AM':
        grade=[
            (.58,'float3(.66,.63,.66)','float3(.016,.014,.018)','SurfaceRough*1.16+0.06',0.,.18,1.45),
            (.54,'float3(.64,.60,.56)','float3(.014,.013,.012)','SurfaceRough*1.18+0.08',.65,.24,1.),
            (.62,'float3(.42,.39,.45)','float3(.008,.007,.009)','0.94',0.,.12,1.20)]
        grey,tint,lift,rough,metal,spec,tile=grade[index]
        dye=f'clamp(lerp(Dye,dot(Dye,float3(.30,.59,.11)).xxx,{grey})*{tint}+{lift},0.0,0.82)'
        tex=EM+('Fabric','Embroidery','Lining')[index]
        threads=((110.,110.),(218.,58.),(112.,112.))[index]
    else:
        tile=(1.8,1.,1.4)[index]
        dye=('Dye','Dye','Dye*float3(.30,.32,.36)')[index]
        tex=OS+('IndigoWool','Embroidery','IndigoWool')[index]
        spec=(.16,.26,.12)[index]
        rough='0.95' if index==2 else 'SurfaceRough'
        metal=0. if index==2 else 1.
        threads=((85.,85.),(186.,50.),(92.,92.))[index]
    return dict(batch=BATCH,prefix='SoftRobe_'+tag,cloth=tag=='AM',texture=tex,tiles=(tile,tile),
                spec=spec,dye=dye,rough=rough,metal=metal,fuzz=.18 if index==0 else .14,threads=threads)

def skirt():
    robe=runpy.run_path(str(P/'Tools/BlueMageRobe/materials.py'),run_name='blue_skirt_library')
    name='M_SoftRobe_Blue_OwnerSkirt'
    path=DEST+'/'+name
    if E.does_asset_exist(path):
        material=u.load_asset(path)
        if E.get_metadata_tag(material,'OwnerSkirtRecipe')!=BATCH:raise RuntimeError('Unowned '+path)
        material.modify()
    else:
        material=A.create_asset(name,DEST,u.Material,u.MaterialFactoryNew())
    if not material:raise RuntimeError(path)
    E.set_metadata_tag(material,'OwnerSkirtRecipe',BATCH)
    tex={}
    for family in ('BlueMageFabric','BlueMageEmbroidery'):
        for kind in ('BaseColor','Normal','ORM'):
            key=family+'_'+kind
            tex[key]=robe['load'](robe['DEST']+'/Textures/T_'+key)
    # Both live owner meshes intentionally reference M_BlueMage_Skirt_Jason.
    # This length is the embroidery mapping of the saved material, not limb length.
    base,uv=robe['build_surface'](material,tex,'skirt',90.604564)
    material.set_editor_property('max_world_position_offset_displacement',0.68)
    def node(kind,x,y,**kw):
        n=L.create_material_expression(material,getattr(u,'MaterialExpression'+kind),x,y)
        for k,v in kw.items():n.set_editor_property(k,v)
        return n
    def shader(name,code,inputs,x,y,size=3):
        expr=node('Custom',x,y,description=name,code=code,
            output_type=getattr(u.CustomMaterialOutputType,'CMOT_FLOAT'+str(size)))
        args=[]
        for key in inputs:
            i=u.CustomInput()
            i.set_editor_property('input_name',key)
            args.append(i)
        expr.set_editor_property('inputs',args)
        for key,value in inputs.items():wire(value,expr,key)
        return expr
    def prop(src,key):
        if not L.connect_material_property(src,'',getattr(u.MaterialProperty,'MP_'+key)):
            raise RuntimeError(key)

    normal=node('VertexNormalWS',-1800,1000)
    previous=node('PreviousFrameSwitch',-66,1300)
    for frame in range(2):
        y=980+frame*760
        inputs=dict(ClothUV=uv,SurfaceNormal=normal)
        for j,key in enumerate(('Pose','Load','Forward')):
            label='OwnerSkirt'+('Previous' if frame else '')+key
            param=node('VectorParameter',-1490,y+190*j,parameter_name=label,default_value=u.LinearColor(0,0,0,0))
            channels=node('AppendVector',-1170,y+190*j)
            wire(param,channels,'A','RGB')
            wire(param,channels,'B','A')
            inputs[key]=channels
        motion=shader('Owner skirt '+str(frame),(HERE/'owner_skirt.hlsl').read_text(encoding='utf8'),inputs,-830,y,4)
        shift=node('ComponentMask',-372,y,r=True,g=True,b=True,a=False)
        wire(motion,shift,'')
        wire(shift,previous,'Previous Frame' if frame else 'Current Frame')
        if not frame:
            shift_interp=node('VertexInterpolator',-71,y)
            wire(shift,shift_interp,'')
            shade=node('ComponentMask',-372,721,r=False,g=False,b=False,a=True)
            wire(motion,shade,'')
            ao_interp=node('VertexInterpolator',-71,721)
            wire(shade,ao_interp,'')
    prop(previous,'WORLD_POSITION_OFFSET')
    world=node('WorldPosition',-908,515,world_position_shader_offset=u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    rel=node('Subtract',-538,530)
    wire(world,rel,'A')
    wire(node('ActorPositionWS',-908,640),rel,'B')
    delta=shader('Skirt fold slope',(HERE.parent/'BlueMageCuffR1/fold_normal.hlsl').read_text(encoding='utf8'),
                 dict(LocalPos=rel,Shift=shift_interp),220,611)
    tangent=node('Transform',496,610,transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD,
                 transform_type=u.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
    wire(delta,tangent,'')
    prop(shader('Deformed skirt normal','return normalize(Original+DeltaN);',
        dict(Original=(base,'OutNormal'),DeltaN=tangent),766,540),'NORMAL')
    prop(shader('Crease shading','return Original*(1.0-Depth);',
        dict(Original=base,Depth=ao_interp),580,57),'BASE_COLOR')
    prop(shader('Crease cavity','return Original*(1.0-0.65*saturate(Depth));',
        dict(Original=(base,'OutAO'),Depth=ao_interp),580,335,1),'AMBIENT_OCCLUSION')
    errors=L.recompile_material(material)
    if errors:raise RuntimeError(str(errors))
    return material

saved=[]
def store_asset(obj):
    if not obj.get_path_name().startswith(DEST+'/'):raise ValueError(obj.get_path_name())
    if not E.save_loaded_asset(obj,False):raise RuntimeError(obj.get_path_name())
    saved.append(obj.get_path_name())
    u.log('SOFT_ROBE_SAVED '+saved[-1])
for code in ('AM','OS'):
    for part in ROLES:
        store_asset(common['build'](part,3,surface(code,part)))
store_asset(skirt())
out=P/'Saved'/BATCH
out.mkdir(exist_ok=True,parents=True)
(out/'materials.json').write_text(json.dumps(saved,indent=2),encoding='utf8')
