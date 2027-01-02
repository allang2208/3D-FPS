"""Rebuild two complete pickup candidates on an empty host. No live package writes."""
from pathlib import Path
import hashlib
import json
import os
import runpy
import sys
import unreal as u

PROJECT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(PROJECT/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__,writes=True)
HOST=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
CONTENT=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve()
if (not HOST.is_relative_to(PROJECT/'Work') or HOST==PROJECT/'Work'
        or CONTENT!=HOST/'Content' or (PROJECT/'Content').resolve()==CONTENT
        or '-run=pythonscript' not in u.SystemLibrary.get_command_line().lower()):
    raise RuntimeError("Only a new isolated commandlet host under Work is supported")
SOURCE=PROJECT/'SourceAssets/EnhancementMaterials5080_20260911/UE'
INDEX=PROJECT/'Tools/AssetHygiene/SourceConsolidation/StoneDust/edition.json'
MARKER=HOST/'StoneDust.json'
TICKET=os.environ['FPSGAME_QUEUE_BATCH']
JOB=HOST/'Saved/StoneDust'/TICKET
ROOT='/Game/Items/EnhancementMaterials'
TARGET=CONTENT/'Items/EnhancementMaterials'
E=u.EditorAssetLibrary
L=u.MaterialEditingLibrary
A=u.AssetToolsHelpers.get_asset_tools()
pending={}


def require(condition, detail):
    if not condition:
        raise RuntimeError(str(detail))


def read(path):
    return json.loads(path.read_bytes())


def check_inputs():
    policy=read(INDEX)
    require(read(MARKER)=={'project':str(PROJECT),'digest':hashlib.sha256(INDEX.read_bytes()).hexdigest()},
            'Stale host marker')
    for member,expected in policy['files'].items():
        p=SOURCE/member
        require(p.parent==SOURCE and p.resolve()==p and hashlib.sha256(p.read_bytes()).hexdigest()==expected,p)
    manifest=read(SOURCE/'manifest.json')
    require(set(manifest)==set(policy['assets'])=={'enhancement_stone','magic_dust'},'Unexpected source set')
    for key,module in [('enhancement_stone','apply_amethyst_stone.py'),('magic_dust','apply_blue_magic_dust.py')]:
        settings=policy['assets'][key]
        variants=runpy.run_path(str(Path(__file__).with_name(module)))['recipe']()
        require(variants==settings['variants'],module)
        require(list(manifest[key]['materials'])==list(settings['slots']),key)
        for n,detail in manifest[key]['materials'].items():
            require(detail['maps']==settings['slots'][n]['maps'],n)
    return policy,manifest


def stage(obj,path,kind):
    require(path in targets and path not in pending,path)
    require(isinstance(obj,kind) and obj.get_path_name()==path+'.'+path.rsplit('/',1)[1],path)
    pending[path]=obj
    return obj


def ingest(file,path,kind,options=None):
    task=u.AssetImportTask()
    task.filename=str(file)
    task.destination_path,task.destination_name=path.rsplit('/',1)
    task.automated=True
    task.replace_existing=False
    task.save=False
    if options is not None:
        task.options=options
        task.factory=u.FbxFactory()
    A.import_asset_tasks([task])
    require([str(p).split('.')[0] for p in task.imported_object_paths]==[path],file)
    return stage(E.load_asset(path),path,kind)


def connect(src,pin,dst,slot):
    require(L.connect_material_expressions(src,pin,dst,slot),'Failed material link: '+slot)


def output(node,pin,prop):
    require(L.connect_material_property(node,pin,getattr(u.MaterialProperty,'MP_'+prop)),prop)


def vector(mat,rgb):
    node=L.create_material_expression(mat,u.MaterialExpressionConstant3Vector)
    node.constant=u.LinearColor(*rgb)
    return node


def constant(mat,value):
    node=L.create_material_expression(mat,u.MaterialExpressionConstant)
    node.r=float(value)
    return node


def material(folder,name,source,overlay=None):
    path=folder+'/'+name
    mat=stage(A.create_asset(name,folder,u.Material,u.MaterialFactoryNew()),path,u.Material)
    mat.set_editor_property('blend_mode',u.BlendMode.BLEND_OPAQUE)
    samples={}
    if 'Base Color' not in source['maps']:
        output(vector(mat,source['Base Color']),'','BASE_COLOR')
    for field,prop in [('Base Color','BASE_COLOR'),('Metallic','METALLIC'),('Roughness','ROUGHNESS'),('Normal','NORMAL')]:
        spec=source['maps'].get(field)
        if not spec:
            if field in ('Metallic','Roughness'):
                output(constant(mat,source[field]),'',prop)
            continue
        file=SOURCE/spec['file']
        target=folder+'/T_'+file.stem
        if target not in pending:
            tex=ingest(file,target,u.Texture2D)
            tex.set_editor_property('srgb',field=='Base Color')
            if field=='Normal':
                tex.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_NORMALMAP)
                tex.set_editor_property('flip_green_channel',True)
            elif field!='Base Color':
                tex.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_MASKS)
        sample=L.create_material_expression(mat,u.MaterialExpressionTextureSample)
        sample.texture=pending[target]
        sampler='NORMAL' if field=='Normal' else 'COLOR' if field=='Base Color' else 'MASKS'
        sample.set_editor_property('sampler_type',getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+sampler))
        samples[field]=sample
        node=sample
        channel=spec['channel']
        if spec.get('factor',1)!=1:
            node=L.create_material_expression(mat,u.MaterialExpressionMultiply)
            connect(sample,channel,node,'A')
            connect(constant(mat,spec['factor']),'',node,'B')
            channel=''
        output(node,channel,prop)
    if source['Transmission Weight']==1.0:
        mat.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT)
        mat.set_editor_property('translucency_lighting_mode',u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
        mat.set_editor_property('two_sided',True)
        mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_THIN_TRANSLUCENT)
        thin=L.create_material_expression(mat,u.MaterialExpressionThinTranslucentMaterialOutput)
        pin=str(L.get_material_expression_input_names(thin)[0])
        connect(vector(mat,(.96,.985,.99,1)),'',thin,pin)
        output(constant(mat,0),'','OPACITY')
    if overlay:
        for prop,(label,code) in overlay['custom'].items():
            node=L.create_material_expression(mat,u.MaterialExpressionCustom)
            node.set_editor_property('desc',label)
            node.set_editor_property('code',code)
            node.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT3)
            arg=u.CustomInput()
            arg.set_editor_property('input_name','C')
            node.set_editor_property('inputs',[arg])
            connect(samples['Base Color'],'RGB',node,'C')
            output(node,'',prop)
        for prop,(label,color) in overlay['constants'].items():
            node=vector(mat,[*color,1])
            node.set_editor_property('desc',label)
            output(node,'',prop)
    L.recompile_material(mat)
    return mat


def build(key,settings,materials):
    folder=ROOT+'/'+key
    opts=u.FbxImportUI()
    opts.import_mesh=True
    opts.import_materials=False
    opts.import_textures=False
    opts.import_as_skeletal=False
    opts.import_animations=False
    opts.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
    opts.automated_import_should_detect_type=False
    opts.static_mesh_import_data.combine_meshes=True
    opts.static_mesh_import_data.generate_lightmap_u_vs=True
    opts.static_mesh_import_data.auto_generate_collision=False
    mesh=ingest(SOURCE/(key+'.fbx'),folder+'/'+settings['mesh'],u.StaticMesh,opts)
    expected={}
    for label,spec in settings['slots'].items():
        base=material(folder,spec['source'],materials[label])
        variant=settings['variants'].get(label)
        final=material(folder,spec['material'],materials[label],variant) if variant else base
        expected[spec['slot']]=final
    slots=[str(s.material_slot_name) for s in mesh.static_materials]
    require(len(slots)==len(expected) and set(slots)==set(expected),slots)
    for i,slot in enumerate(slots):
        mesh.set_material(i,expected[slot])
        require(mesh.get_material(i)==expected[slot],slot)
    ns=mesh.get_editor_property('nanite_settings').copy()
    ns.enabled=False
    mesh.set_editor_property('nanite_settings',ns)
    require(not mesh.get_editor_property('nanite_settings').enabled,key)
    return {s:expected[s].get_path_name() for s in slots}


policy,manifest=check_inputs()
targets={ROOT+'/'+k+'/'+name for k,v in policy['assets'].items() for name in v['packages']}
require(len(targets)==22 and hasattr(E,'save_loaded_assets'),'Unexpected targets or batch API unavailable')
require(not os.path.lexists(TARGET) and TARGET.resolve()==TARGET,'Use an empty destination')
require(not os.path.lexists(JOB) and JOB.resolve()==JOB,'Fresh ticket required')
require(not any(E.does_asset_exist(p) for p in targets),'Directory already in use')
JOB.mkdir(parents=True)
with (JOB/'prepared.json').open('x',encoding='utf-8') as out:
    json.dump({'ticket':TICKET,'expected':sorted(targets)},out,indent=2)
u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
slots={k:build(k,v,manifest[k]['materials']) for k,v in policy['assets'].items()}
require(set(pending)==targets and check_inputs()==(policy,manifest),'Incomplete set or source drift')
require(not any(TARGET.rglob('*.uasset')),'Host changed during assembly')
require_ue_ticket(__file__,writes=True)
require(E.save_loaded_assets(list(pending.values()),False),'Incomplete host save. Preserve for review without replay.')
require(not targets.intersection(p.get_name() for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()),'Unsaved packages')
saved={p:CONTENT/(p[6:]+'.uasset') for p in targets}
require(set(saved.values())==set(TARGET.rglob('*.uasset')),'Host package set mismatch')
digests={k:hashlib.sha256(p.read_bytes()).hexdigest() for k,p in saved.items()}
with (JOB/'saved.json').open('x',encoding='utf-8') as out:
    json.dump(dict(ticket=TICKET,slots=slots,saved=digests,livePublished=False),out,indent=2)
u.log('STONE_DUST_CANDIDATE '+str(JOB))
