"""Build the two original RoseLine materials and the cupped, asymmetric petal in an isolated UE host."""
from pathlib import Path
import json, math, os
import unreal as u

if '-run=pythonscript' not in u.SystemLibrary.get_command_line().lower():
    raise RuntimeError('This job runs only in a background commandlet')
host = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
if host != Path(os.environ['ROSE_FX_HOST']).resolve():
    raise RuntimeError('Unexpected project')
root = Path(__file__).resolve().parents[3]
src = root / 'SourceAssets/ASH12RoseLine_20261215/RoseFX'
work = root / 'Work/ASH12RoseLine_RoseFX_20261216'
dest = '/Game/Weapons/ASH12/RoseLineFX_20261216'
A=u.EditorAssetLibrary
L=u.MaterialEditingLibrary
T=u.AssetToolsHelpers.get_asset_tools()
tag='FPSGAME.RoseLineFX'
version='Bloom01'
written=[]

def get(name):
    if not A.does_asset_exist(dest+'/'+name):return None
    asset=u.load_asset(dest+'/'+name)
    if not asset or A.get_metadata_tag(asset,tag)!=version: raise RuntimeError('Foreign asset '+name)
    return asset

def save(asset):
    A.set_metadata_tag(asset,tag,version)
    if not A.save_loaded_asset(asset,False): raise RuntimeError('Cannot save '+asset.get_path_name())
    written.append(asset.get_path_name())
    u.log('ROSE_FX_SAVED '+written[-1])

def node(mat,cls,**values):
    n=L.create_material_expression(mat,cls)
    for key,val in values.items():n.set_editor_property(key,val)
    return n

def wire(src,dst,pin=0):
    if isinstance(pin,int):pin=str(L.get_material_expression_input_names(dst)[pin])
    if not L.connect_material_expressions(src,'',dst,pin):raise RuntimeError('Connection '+pin)

def material(name,petal):
    m=get(name) or T.create_asset(name,dest,u.Material,u.MaterialFactoryNew())
    if not m:raise RuntimeError('Material creation '+name)
    for n in list(L.get_material_expressions(m)):L.delete_material_expression(m,n)
    m.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT if petal else u.BlendMode.BLEND_ADDITIVE)
    m.set_editor_property('two_sided',True)
    m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_UNLIT)
    L.set_base_material_usage(m,u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES,True)
    def interp(source):
        n=node(m,u.MaterialExpressionVertexInterpolator)
        wire(source,n)
        return n
    inputs={'Eye':node(m,u.MaterialExpressionEyeAdaptation),'Viewport':node(m,u.MaterialExpressionScreenPosition)}
    for i,(param,default) in enumerate([('Strength',.8),('Phase',.27),('Variety',.46)]):
        inputs[param]=interp(node(m,u.MaterialExpressionPerInstanceCustomData,data_index=i,const_default_value=default))
    if petal:
        inputs.update(PetalUV=node(m,u.MaterialExpressionTextureCoordinate),
                      SurfaceN=node(m,u.MaterialExpressionPixelNormalWS),ViewDir=node(m,u.MaterialExpressionCameraVectorWS))
    else:inputs['LocalPos']=interp(node(m,u.MaterialExpressionPreSkinnedPosition))
    shader='Petal.hlsl' if petal else 'Filament.hlsl'
    shape=node(m,u.MaterialExpressionCustom,description='RoseLine / '+shader,code=(src/shader).read_text(encoding='utf-8'),
               output_type=u.CustomMaterialOutputType.CMOT_FLOAT4)
    pins=[]
    for k in inputs:
        p=u.CustomInput()
        p.set_editor_property('input_name',k)
        pins.append(p)
    shape.set_editor_property('inputs',pins)
    for k,value in inputs.items():wire(value,shape,k)
    rgb=node(m,u.MaterialExpressionComponentMask,r=True,g=True,b=True,a=False)
    alpha=node(m,u.MaterialExpressionComponentMask,r=False,g=False,b=False,a=True)
    wire(shape,rgb);wire(shape,alpha)
    depth=node(m,u.MaterialExpressionDepthFade,fade_distance_default=.85 if petal else 1.45)
    wire(alpha,depth)
    if not L.connect_material_property(rgb,'',u.MaterialProperty.MP_EMISSIVE_COLOR):raise RuntimeError('Emissive')
    if not L.connect_material_property(depth,'',u.MaterialProperty.MP_OPACITY):raise RuntimeError('Opacity')
    responsive=node(m,u.MaterialExpressionTemporalResponsivenessOutput)
    wire(node(m,u.MaterialExpressionConstant,r=.72 if petal else .94),responsive)
    L.layout_material_expressions(m)
    errors=L.recompile_material(m)
    if errors:raise RuntimeError('Material compile '+name+' '+str(errors))
    L.get_statistics(m)
    save(m)
    return m

def petal_mesh(mat):
    name='SM_RoseLinePetal'
    mesh=get(name)
    # A narrow heel and two slightly unequal lobes. The rim rolls back from the folded centre.
    cols,rows=10,10
    lines=['o '+name]
    verts=[];uvs=[];faces=[]
    for j in range(rows+1):
        t=j/rows
        for i in range(cols+1):
            s=2*i/cols-1.
            width=(.055+.397*math.sin(math.pi*t*.89)**.81)*(.77+.31*t)
            x=width*s+.042*math.sin(t*math.pi)+.022*t*t
            y=t-.50+t**4*(.106*math.sin(math.pi*abs(s))-.148*s*s+.018*s)-.037*(1.-t)**3*(1.-s*s)
            z=.122*math.sin(t*math.pi)+.114*s*s*(.28+.72*t)-.105*t**5+.054*s*t+.018*math.cos(7*s)*t*t
            verts.append((x*100,y*100,z*100))
            uvs.append((i/cols,1.-t))
            if i<cols and j<rows:
                n=j*(cols+1)+i
                faces.extend([(n,n+1,n+cols+2),(n,n+cols+2,n+cols+1)])
    lines.extend('v %.6f %.6f %.6f'%v for v in verts)
    lines.extend('vt %.6f %.6f'%uv for uv in uvs)
    lines.append('s 1')
    for face in faces:lines.append('f '+' '.join('%d/%d'%(n+1,n+1) for n in face))
    obj=src/(name+'.obj')
    obj.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    if not mesh:
        opts=u.FbxImportUI()
        opts.automated_import_should_detect_type=False
        opts.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
        opts.import_as_skeletal=False
        opts.import_materials=False
        opts.import_textures=False
        opts.static_mesh_import_data.combine_meshes=True
        opts.static_mesh_import_data.auto_generate_collision=False
        opts.static_mesh_import_data.generate_lightmap_u_vs=False
        task=u.AssetImportTask()
        task.filename=str(obj);task.destination_path=dest;task.destination_name=name
        task.automated=True;task.options=opts;task.save=False;task.replace_existing=False
        T.import_asset_tasks([task])
        mesh=u.load_asset(dest+'/'+name)
        if not isinstance(mesh,u.StaticMesh):raise RuntimeError('Petal not imported '+str(task.imported_object_paths))
    mesh.set_material(0,mat)
    save(mesh)

material('M_RoseLineFilament',False)
petal_mesh(material('M_RoseLinePetal',True))
(work/'assets.json').write_text(json.dumps(dict(packs=written),indent=2))
u.log('ROSE_FX_AUTHOR_COMPLETE')
