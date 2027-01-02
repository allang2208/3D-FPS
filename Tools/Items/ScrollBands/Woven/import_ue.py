"""Queued reimport of the approved Woven releases. No access to the camp decoration."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import unreal as u

project=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(project/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__,writes=True)
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=project:
    raise RuntimeError("Wrong project for Woven")
if '-run=pythonscript' not in u.SystemLibrary.get_command_line().lower():
    raise RuntimeError("Use Tools/Items/ScrollBands/import.ps1 in a fresh queued process")
ticket=os.environ['FPSGAME_QUEUE_BATCH']
mode=globals().get('WOVEN_BRANCH','all')
if mode not in ('all','green','ivory'):
    raise ValueError(mode)
tools=project/'Tools/AssetHygiene/SourceConsolidation/WovenCloseout'
recipe_file=tools/'import_recipe.json'
recipe_bytes=recipe_file.read_bytes()
edition=json.loads(recipe_bytes)
sys.path.insert(0,str(tools))
from visuals import collect
art=Path('F:/FPSGAMEData/ArtProduction')
version='20261212-Woven'
source=art/'SourceAssets/Items/MagicScroll'/version
variants=edition['dyes']
batch=art/'MagicScroll'/version/'Imports'/ticket
receipt=batch/'saved.json'
content=(project/'Content').resolve()
new='/Game/Items/MagicScroll/Woven'
slot=new+'/SM_WovenScroll'
instances={n:new+'/MI_'+n for n in variants}
textures={n:new+'/T_WovenScroll_'+n for n in ('BC','N','ORM')}
parent=new+'/M_WovenScroll'
green_icon='/Game/ColdSteelData/Icons/WovenScroll/alchemy_blueprint_green'
expected={slot:u.StaticMesh,parent:u.Material,**{p:u.Texture2D for p in textures.values()},
          **{p:u.MaterialInstanceConstant for p in instances.values()},green_icon:u.Texture2D}
targets=set(expected) if mode=='all' else ({instances['AlchemyGreen'],green_icon} if mode=='green' else {instances['CraftIvory']})
watch=targets if mode=='all' else targets|{parent}
E=u.EditorAssetLibrary
A=u.AssetToolsHelpers.get_asset_tools()
L=u.MaterialEditingLibrary
u.load_module('StaticMeshEditor')
S=u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
pending={}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def inputs():
    if recipe_file.read_bytes()!=recipe_bytes:
        raise RuntimeError("Import recipe changed")
    collect(json.loads((content/'ColdSteelData/items.json').read_bytes()),edition)
    for rel,digest in edition['inputs'].items():
        p=source/rel
        if not p.resolve().is_relative_to(source) or p.resolve()!=p or sha(p)!=digest:
            raise ValueError('Unapproved Woven source: '+rel)
    for name,spec in variants.items():
        for p in [art/'SourceAssets/Items'/spec['source'],content/'ColdSteelData'/spec['runtime']]:
            if p.resolve()!=p or sha(p)!=spec['sha256']:
                raise ValueError('Check the approved icon first: '+name)
    return json.loads((source/'geometry.json').read_bytes())


def check_disk():
    state={}
    for pkg in sorted(watch):
        f=content/(pkg[6:]+'.uasset')
        if f.resolve()!=f or any(os.path.lexists(f.with_suffix(ext)) for ext in ('.uexp','.ubulk','.uptnl','.m.ubulk')):
            raise RuntimeError("Redirected or split package: "+pkg)
        if not os.path.lexists(f):
            state[pkg]=None
            continue
        st=f.stat()
        if st.st_nlink!=1 or st.st_file_attributes & stat.FILE_ATTRIBUTE_READONLY:
            raise RuntimeError("Protected package: "+pkg)
        state[pkg]=sha(f)
    return state


def tag(pkg):
    if pkg==instances['CraftIvory']:
        return 'CraftPlanVersion','20261212-Learning'
    if pkg in (instances['AlchemyGreen'],green_icon):
        return 'FPSAlchemyBlueprintBatch','20261221-AlchemyGreen'
    return 'FPSScrollBandBatch',version


def dirty():
    return {p.get_name() for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()} & watch


def protect():
    state=check_disk()
    for pkg,digest in state.items():
        if pkg in dirty() or E.does_asset_exist(pkg)!=(digest is not None):
            raise RuntimeError('Unsaved or unregistered: '+pkg)
        if digest is None:
            if pkg not in targets:
                raise RuntimeError('Missing parent, recover the full family first')
            continue
        asset=E.load_asset(pkg)
        name=pkg.rsplit('/',1)[1]
        if not isinstance(asset,expected[pkg]) or asset.get_path_name()!=pkg+'.'+name:
            raise RuntimeError('Foreign class or redirect: '+pkg)
        key,value=tag(pkg)
        owner=E.get_metadata_tag(asset,key)
        legacy=pkg in (instances['AlchemyGreen'],green_icon) and not owner and digest==edition['original'][name]
        if owner!=value and not legacy:
            raise RuntimeError('Unknown package edition: '+pkg)
    if batch.resolve()!=batch or os.path.lexists(batch) or dirty() or state!=check_disk():
        raise RuntimeError('Duplicate ticket or source drift')
    backup=batch/'Before'
    backup.mkdir(parents=True)
    for pkg,digest in state.items():
        if not digest:
            continue
        q=backup/(pkg[6:]+'.uasset')
        q.parent.mkdir(parents=True,exist_ok=True)
        with q.open('xb') as out:
            out.write((content/(pkg[6:]+'.uasset')).read_bytes())
        if sha(q)!=digest:
            raise RuntimeError('Backup readback mismatch: '+pkg)
    with (batch/'before.json').open('x',encoding='utf8') as f:
        json.dump(dict(ticket=ticket,targets=sorted(targets),previous=state),f,indent=2)
    if check_disk()!=state or dirty():
        raise RuntimeError("Concurrent edit during preflight")
    return state


def stage(obj):
    pkg=obj.get_path_name().split('.')[0]
    if pkg not in targets or pkg in pending or not isinstance(obj,expected[pkg]):
        raise RuntimeError('Unexpected or duplicate package: '+pkg)
    E.set_metadata_tag(obj,*tag(pkg))
    pending[pkg]=obj


def ingest(path,filename,opts=None):
    task=u.AssetImportTask()
    task.filename=str(filename)
    task.destination_path,task.destination_name=path.rsplit('/',1)
    task.automated=True
    task.save=False
    task.replace_existing=E.does_asset_exist(path)
    task.replace_existing_settings=True
    if opts is not None:
        task.factory=u.FbxFactory()
        task.options=opts
    A.import_asset_tasks([task])
    if [str(p).split(".")[0] for p in task.imported_object_paths]!=[path]:
        raise RuntimeError('Importer returned no object for '+str(filename))
    obj=E.load_asset(path)
    if not isinstance(obj,expected[path]):
        raise RuntimeError('Missing import target '+path)
    return obj

def load_maps():
    result={}
    for ch,path in textures.items():
        tex=ingest(path,source/'Textures'/(path.rsplit('/',1)[1]+'.png'))
        comp={'BC':'TC_DEFAULT','ORM':'TC_MASKS','N':'TC_NORMALMAP'}[ch]
        tex.set_editor_property('compression_settings',getattr(u.TextureCompressionSettings,comp))
        tex.set_editor_property('compression_no_alpha',ch=='N')
        tex.set_editor_property('srgb',ch=='BC')
        tex.set_editor_property('flip_green_channel',ch=='N')
        tex.set_editor_property('never_stream',False)
        tex.set_editor_property('max_texture_size',2048)
        stage(tex)
        result[ch]=tex
    return result

def make_parent(maps):
    mat=E.load_asset(parent) if E.does_asset_exist(parent) else A.create_asset(
        'M_WovenScroll',new,u.Material,u.MaterialFactoryNew())
    for expression in list(L.get_material_expressions(mat)):
        L.delete_material_expression(mat,expression)
    mat.set_editor_property('blend_mode',u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property('two_sided',False)
    mat.set_editor_property('used_with_instanced_static_meshes',True)
    def node(kind,x,y,**kw):
        expr=L.create_material_expression(mat,getattr(u,'MaterialExpression'+kind),x,y)
        for k,v in kw.items():
            expr.set_editor_property(k,v)
        return expr
    def bind(from_node,dest,pin):
        src,output=from_node if isinstance(from_node,tuple) else (from_node,'')
        if not L.connect_material_expressions(src,output,dest,pin):
            raise RuntimeError('Cannot connect '+output+' to '+pin)
    def prop(src,output,pin):
        if not L.connect_material_property(src,output,getattr(u.MaterialProperty,'MP_'+pin)):
            raise RuntimeError('Cannot bind '+pin)
    def op(kind,a,b,x,y,mask=None):
        n=node(kind,x,y)
        bind(a,n,'A')
        bind(b,n,'B')
        if mask is not None:
            bind(mask,n,'Alpha')
        return n
    def sample(ch,kind,x,y):
        return node('TextureSample',x,y,texture=maps[ch],sampler_type=getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+kind))
    base=sample('BC','COLOR',-1670,-580)
    orm=sample('ORM','MASKS',-1670,40)
    norm=sample('N','NORMAL',-460,250)
    # Unspecified materials fall back to the blue enchantment colour.
    dye=node('VectorParameter',-1250,-765,parameter_name='CordColor',default_value=u.LinearColor(*variants["EnchantBlue"]["color"],1))
    ink=node('Constant3Vector',-1140,-75,constant=u.LinearColor(.115,.087,.059,1))
    enabled=node('ScalarParameter',-1320,210,parameter_name='Drawing',default_value=0.)
    cord=op('Multiply',(base,'RGB'),dye,-965,-654)
    tinted=op('LinearInterpolate',(base,'RGB'),cord,-745,-470,(base,'A'))
    marking=op('Multiply',enabled,(orm,'A'),-912,111)
    engraved=op('Multiply',tinted,ink,-514,-185)
    complete=op('LinearInterpolate',tinted,engraved,-275,-438,marking)
    prop(complete,'','BASE_COLOR')
    prop(orm,'R','AMBIENT_OCCLUSION')
    prop(orm,'G','ROUGHNESS')
    prop(orm,'B','METALLIC')
    prop(norm,'RGB','NORMAL')
    L.recompile_material(mat)
    stage(mat)
    return mat

def create_item_mesh(mat):
    opts=u.FbxImportUI()
    opts.automated_import_should_detect_type=False
    opts.import_mesh=True
    opts.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_as_skeletal=False
    opts.import_animations=False
    opts.import_materials=False
    opts.import_textures=False
    data=opts.static_mesh_import_data
    data.combine_meshes=True
    data.auto_generate_collision=False
    data.generate_lightmap_u_vs=False
    data.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    lods=geometry['lods']
    mesh=ingest(slot,source/lods[0]['file'],opts)
    for idx,level in enumerate(lods[1:],1):
        if S.import_lod(mesh,idx,str(source/level['file']))!=idx:
            raise RuntimeError('Import failed for '+level['file'])
    ns=mesh.get_editor_property('nanite_settings').copy()
    ns.enabled=False
    mesh.set_editor_property('nanite_settings',ns)
    mesh.set_material(0,mat)
    S.remove_collisions(mesh)
    shape=getattr(u,'ScriptCollisionShapeType',None) or u.ScriptingCollisionShapeType
    if S.add_simple_collisions(mesh,shape.NDOP10_Z)<0:
        if S.add_simple_collisions(mesh,shape.BOX)<0:
            raise RuntimeError("Cannot create scroll collision")
    stage(mesh)
    return mesh


def configure_dye(name):
    path=instances[name]
    master=pending.get(parent) or E.load_asset(parent)
    if not isinstance(master,u.Material):
        raise RuntimeError('Missing Woven parent')
    mi=E.load_asset(path) if E.does_asset_exist(path) else A.create_asset(
        'MI_'+name,new,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
    spec=variants[name]
    L.set_material_instance_parent(mi,master)
    L.set_material_instance_vector_parameter_value(mi,'CordColor',u.LinearColor(*spec['color'],1))
    L.set_material_instance_scalar_parameter_value(mi,'Drawing',float(spec['ink']))
    L.update_material_instance(mi)
    color=L.get_material_instance_vector_parameter_value(mi,'CordColor')
    ink=L.get_material_instance_scalar_parameter_value(mi,'Drawing')
    if (mi.get_editor_property('parent')!=master or abs(ink-spec['ink'])>1e-5
        or any(abs(got-want)>1e-5 for got,want in zip((color.r,color.g,color.b),spec['color']))):
        raise RuntimeError('Material readback mismatch: '+name)
    stage(mi)


def run():
    if not hasattr(E,'save_loaded_assets') or not S or not all(hasattr(S,k) for k in
            ('get_lod_count','import_lod','remove_collisions','add_simple_collisions')):
        raise RuntimeError('Missing required UE batch or mesh API')
    before=protect()
    for folder in sorted({p.rsplit('/',1)[0] for p in targets}):
        if not E.does_directory_exist(folder) and not E.make_directory(folder):
            raise RuntimeError('Cannot prepare '+folder)
    if mode=='all':
        u.SystemLibrary.execute_console_command(None,"Interchange.FeatureFlags.Import.FBX 0")
        make_parent(load_maps())
    for name,pkg in instances.items():
        if pkg in targets:
            configure_dye(name)
    if slot in targets:
        mesh=create_item_mesh(pending[instances['EnchantBlue']])
        if ([int(mesh.get_num_triangles(i)) for i in range(S.get_lod_count(mesh))]!=[23984,7928,3030]
            or mesh.get_editor_property('nanite_settings').enabled or len(mesh.static_materials)!=1
            or mesh.get_material(0)!=pending[instances['EnchantBlue']]):
            raise RuntimeError('Unexpected cloth mesh, LOD or default dye')
    if green_icon in targets:
        tex=ingest(green_icon,content/'ColdSteelData'/variants['AlchemyGreen']['runtime'])
        tex.set_editor_property('srgb',True)
        tex.set_editor_property('never_stream',False)
        tex.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_DEFAULT)
        tex.set_editor_property('lod_group',u.TextureGroup.TEXTUREGROUP_WORLD)
        if (tex.blueprint_get_size_x(),tex.blueprint_get_size_y())!=(512,1024):
            raise RuntimeError('Unexpected alchemy icon size')
        stage(tex)
    if (set(pending)!=targets or inputs()!=geometry or before!=check_disk() or receipt.exists()
            or any(E.get_metadata_tag(obj,tag(pkg)[0])!=tag(pkg)[1] for pkg,obj in pending.items())):
        raise RuntimeError('Incomplete import or concurrent change; no package save requested')
    require_ue_ticket(__file__,writes=True)
    if not E.save_loaded_assets(list(pending.values()),False):
        raise RuntimeError('Save interrupted. Inspect the ticket and Before directory. Never auto-replay.')
    after=check_disk()
    if not all(after.values()) or dirty():
        raise RuntimeError('Incomplete disk state. Inspect the ticket.')
    with receipt.open('x',encoding='utf8') as out:
        json.dump(dict(ticket=ticket,mode=mode,inputs=edition['inputs'],previous=before,
                       saved=sorted(pending),after=after,complete=True,runtime_tested=False),out,indent=2)
    u.log('WOVEN_BATCH_COMPLETE '+str(receipt))


geometry=inputs()
run()
