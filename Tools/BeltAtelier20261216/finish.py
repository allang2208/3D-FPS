"""Build tintable mill finishes in a new package tree. No changes to earlier outfits."""
import ast, json, sys
from pathlib import Path
import unreal as u
P=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
R=Path("F:/FPSGAMEData/ArtProduction/BeltAtelier20261216")
DEST='/Game/Characters/ModularOutfit20260924/BeltAtelier20261216'
E,A,L=u.EditorAssetLibrary,u.AssetToolsHelpers.get_asset_tools(),u.MaterialEditingLibrary
sys.path.insert(0,str(P/'Tools/LeatherQuiverBelt'))
from motion_material import add_motion
src=(P/'Tools/CombatBeltsIntegration/save_assets.py').read_text(encoding='utf-8-sig')
for f in ast.parse(src).body:
    if isinstance(f,ast.FunctionDef) and f.name in ('load','save','import_texture'):
        exec(compile(ast.get_source_segment(src,f),'belt texture importer','exec'))

def create(folder,name,cls,factory):
    path=folder+'/'+name
    if E.does_asset_exist(path):return load(path)
    E.make_directory(folder)
    return A.create_asset(name,folder,cls,factory)

def master(name,cloth,swing):
    m=create(DEST+'/Materials','M_Loom_'+name,u.Material,u.MaterialFactoryNew())
    L.delete_all_material_expressions(m)
    m.set_editor_property('use_material_attributes',True)
    m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_CLOTH if cloth else u.MaterialShadingModel.MSM_DEFAULT_LIT)
    L.set_material_usage(m,u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    def node(k,**kw):
        n=L.create_material_expression(m,getattr(u,'MaterialExpression'+k))
        for key,val in kw.items():n.set_editor_property(key,val)
        return n
    def wire(a,b,pin):
        a,ch=a if isinstance(a,tuple) else (a,'')
        if not L.connect_material_expressions(a,ch,b,pin):raise RuntimeError(name+' '+pin)
    def val(x):return node('Constant',r=x)
    def param(k,x):return node('ScalarParameter',parameter_name=k,default_value=x)
    def calc(op,a,b):
        n=node(op)
        wire(a,n,'A');wire(b,n,'B')
        return n
    def mul(a,b):return calc('Multiply',a,b)
    def plus(a,b):return calc('Add',a,b)
    tx=[]
    for role,samp in [('BaseColor','COLOR'),('Normal','NORMAL'),('ORM','MASKS')]:
        tx.append(node('TextureSampleParameter2D',parameter_name=role,texture=tiles['Twill'][role],
                       sampler_type=getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+samp)))
    bc,nrm,orm=tx
    color=node('VectorParameter',parameter_name='Dye',default_value=u.LinearColor(1,1,1,1))
    vc=node('VertexColor')
    attrs=node('MakeMaterialAttributes')
    # R remains the continuous suspension field. G stores concave occlusion, B polished relief.
    tone=mul((bc,'RGB'),(color,'RGB'))
    polish=mul((vc,'B'),param('Edge',.4))
    face=mul(mul(tone,plus(val(1.),polish)),(vc,'G'))
    wire(face,attrs,'BaseColor')
    wire((nrm,'RGB'),attrs,'Normal')
    wire(mul((vc,'G'),(orm,'R')),attrs,'AmbientOcclusion')
    wire((orm,'B'),attrs,'Metallic')
    rough=plus((orm,'G'),plus(param('RoughShift',0.),mul(polish,val(-.095))))
    clamp=node('Clamp',min_default=.105,max_default=.98)
    wire(rough,clamp,'');wire(clamp,attrs,'Roughness')
    wire(mul(tone,param('Radiance',0.)),attrs,'EmissiveColor')
    wire(val(.32 if cloth else .45),attrs,'Specular')
    if cloth:
        wire(mul(tone,val(.26)),attrs,'SubsurfaceColor')
        wire(val(.17),attrs,'ClearCoat')
    if swing:add_motion(m)
    if not L.connect_material_property(attrs,'',u.MaterialProperty.MP_MATERIAL_ATTRIBUTES):raise RuntimeError(name)
    L.layout_material_expressions(m)
    if L.recompile_material(m):raise RuntimeError(name+' shader')
    save(m)
    return m
recipe=json.loads((R/'mill.json').read_text())
tiles={}
for kind,n in recipe['tiles'].items():
    tiles[kind]={}
    for role in ['BaseColor','Normal','ORM']:
        key='T_'+kind+'_'+role
        path=DEST+'/Textures/'+key
        file=R/'Surfaces'/(key+'.png')
        package=P/'Content'/(path[6:]+'.uasset')
        tiles[kind][role]=load(path) if package.exists() and package.stat().st_mtime>=file.stat().st_mtime else import_texture(file,key,DEST+'/Textures',role,n)
parents={}
done={}
for key,q in recipe['styles'].items():
    cloth=q['tile'] in ('Nap','Cord','Twill','Air','Rib')
    swing=key.startswith(('Leather_','Metal_','Flax_'))
    parent=('Fabric' if cloth else 'Surface')+('Motion' if swing else '')
    if parent not in parents:parents[parent]=master(parent,cloth,swing)
    mi=create(DEST+'/Materials','MI_'+key,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
    L.set_material_instance_parent(mi,parents[parent])
    for role,tex in tiles[q['tile']].items():L.set_material_instance_texture_parameter_value(mi,role,tex)
    L.set_material_instance_vector_parameter_value(mi,'Dye',u.LinearColor(*q['rgb'],1))
    for param_name,field in [('Edge','edge'),('RoughShift','rough'),('Radiance','light')]:
        L.set_material_instance_scalar_parameter_value(mi,param_name,q[field])
    L.update_material_instance(mi)
    save(mi)
    done[key]=mi.get_path_name()
(R/'finishes.json').write_text(json.dumps(done,indent=2))
u.log('ATELIER FINISHES '+str(len(done)))
