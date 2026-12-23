"""Isolated UE 5.8 authoring only. Keep the original host package name required by the Chaos builder."""
import os, sys, gc, gzip, hashlib, json
from pathlib import Path
import unreal as u

P=Path(os.environ['PG_PROJECT'])
key='PriestessGuardSet20261222'
batch='Stage2R9'
prod=Path(os.environ['FPS_ART_PRODUCTION'])
receipt=prod/key/batch
host=(receipt/'Host').resolve()
base=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
out=host/'Content/Characters/ModularOutfit20260924'/key
if base!=host or base!=Path(os.environ['PG_ISOLATED']).resolve() or not out.resolve().is_relative_to(host):
    raise RuntimeError('Only the private R9 author host may receive these packages')
sys.path.insert(0,str(P/'Tools/ModernTacticalSet'))
SRC_ROOT=prod/'SourceAssets/Characters'/key/batch
BASE_GAME='/Game/Characters/ModularOutfit20260924/'+key
DONOR_GAME='/Game/Characters/ModularOutfit20260924/ModernTacticalSet20261113'
POLICY_PATH=BASE_GAME+'/DA_PG_Armor_LOD'
REV_TAG=key+'_'+batch
E=u.EditorAssetLibrary
A=u.AssetToolsHelpers.get_asset_tools()
L=u.MaterialEditingLibrary
S=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
SM=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
def sha_file(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def path_for(name):return BASE_GAME+'/Materials/M_PG_'+name
def read_mesh(path,dest):
    d=json.loads(gzip.decompress(path.read_bytes()))
    d['materials']=[path_for(k if k!='Proxy' else 'Cloth') for k in d['keys']]
    if 'Pickup' in dest or '_owner' in dest:
        # Owner keeps the complete skirt and simulation proxy, but arms belong to the 1P family.
        keep=[True]*len(d['positions'])
        if '_owner' in dest:
            for n,first,count in d['regions']:
                if n.startswith(('Arm_','Elbow','Vambrace','Pauldron')):
                    keep[first:first+count]=[False]*count
        slots=d['material_slots']
        visible=[idx for idx,(face,sid) in enumerate(zip(d['triangles'],d['triangle_materials']))
                 if keep[face[0]] and not ('Pickup' in dest and slots[sid]=='RobeSimulationProxy')]
        for k in ('triangles','uv','normals','triangle_materials'):
            d[k]=[d[k][i] for i in visible]
        ids=sorted(set(d['triangle_materials']))
        for k in ('material_slots','materials'):d[k]=[d[k][i] for i in ids]
        d['triangle_materials']=[ids.index(i) for i in d['triangle_materials']]
        if 'Pickup' in dest:
            p=d['positions']
            used={v for tri in d['triangles'] for v in tri}
            lo=[min(p[v][i] for v in used) for i in range(3)]
            hi=[max(p[v][i] for v in used) for i in range(3)]
            offset=[(lo[0]+hi[0])*.5,(lo[1]+hi[1])*.5,lo[2]]
            for xyz in p:
                if 'Gauntlets' in dest:xyz[0]+= -36 if xyz[0]>0 else 36
                if 'Boots' in dest:xyz[0]+= -6 if xyz[0]>0 else 6
                for i in range(3):xyz[i]-=offset[i]
    return d,sha_file(path)

# Adapted from the prior authoring tool. Deliberately no preview or gameplay paths.
def ensure_lod_policy():
    if E.does_asset_exist(POLICY_PATH):
        return u.load_asset(POLICY_PATH)
    factory = u.DataAssetFactory()
    factory.set_editor_property("data_asset_class", u.SkeletalMeshLODSettings)
    pol = A.create_asset("DA_PG_Armor_LOD", BASE_GAME, u.SkeletalMeshLODSettings, factory)
    groups = []
    for level,screen in enumerate((1.0,.30,.11)):
        g = u.SkeletalMeshLODGroupSettings()
        red = g.get_editor_property("reduction_settings")
        for k, v in dict(
            base_lod=level,
            num_of_triangles_percentage=1.0,
            num_of_vert_percentage=1.0,
            max_bones_per_vertex=8,
            enforce_bone_boundaries=True,
            merge_coincident_vert_bones=False,
            welding_threshold=0.0,
            recalc_normals=False,
            lock_edges=True,
        ).items():
            red.set_editor_property(k, v)
        g.set_editor_property("screen_size", u.PerPlatformFloat(default=screen))
        g.set_editor_property("reduction_settings", red)
        groups.append(g)
    pol.set_editor_property("lod_groups", groups)
    E.set_metadata_tag(pol, "PGRevision", REV_TAG)
    if not E.save_loaded_asset(pol, False):
        raise RuntimeError(f"Failed saving LOD policy {POLICY_PATH}")
    print("PG_R9 SAVED_LOD_POLICY", POLICY_PATH, flush=True)
    return pol


def import_tex(file_path: Path, dest_folder: str, dest_name: str, channel: str, clamp: bool = False):
    digest = sha_file(file_path) + ("_clamp" if clamp else "_wrap")
    asset_path = f"{dest_folder}/{dest_name}"
    tex = E.load_asset(asset_path) if E.does_asset_exist(asset_path) else None
    if tex is not None and E.get_metadata_tag(tex, "PGSourceSHA") == digest:
        return tex
    task = u.AssetImportTask()
    task.filename = str(file_path)
    task.destination_path = dest_folder
    task.destination_name = dest_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    A.import_asset_tasks([task])
    tex = E.load_asset(asset_path)
    if not tex:
        raise RuntimeError(f"Texture import failed: {file_path}")
    addr = u.TextureAddress.TA_CLAMP if clamp else u.TextureAddress.TA_WRAP
    is_srgb = channel in ("BaseColor", "Emissive")
    comp = {
        "BaseColor": u.TextureCompressionSettings.TC_DEFAULT,
        "Emissive": u.TextureCompressionSettings.TC_DEFAULT,
        "NormalDX": u.TextureCompressionSettings.TC_NORMALMAP,
        "ORM": u.TextureCompressionSettings.TC_MASKS,
        "WeatherMask": u.TextureCompressionSettings.TC_MASKS,
    }[channel]
    for k, v in {
        "srgb": is_srgb,
        "flip_green_channel": False,  # NormalDX already authored in DX (-Y) space!
        "compression_no_alpha": channel != "WeatherMask",
        "never_stream": False,
        "address_x": addr,
        "address_y": addr,
        "compression_settings": comp,
    }.items():
        tex.set_editor_property(k, v)
    E.set_metadata_tag(tex, "PGSourceSHA", digest)
    if not E.save_loaded_asset(tex, False):
        raise RuntimeError(f"Failed saving texture {asset_path}")
    print(f"PG_R9 SAVED_TEX {asset_path} ({channel}, clamp={clamp})", flush=True)
    return tex


def separate_static_sheets(data):
    from collections import Counter
    wedges = {}
    incidence = Counter()
    seen = set()
    for index, face in enumerate(data["triangles"]):
        keys = [
            (v, *[round(x, 7) for x in (*data["normals"][index][c], *data["uv"][index][c])])
            for c, v in enumerate(face)
        ]
        corners = [wedges.setdefault(key, len(wedges)) for key in keys]
        edges = [tuple(sorted((v, corners[i - 1]))) for i, v in enumerate(corners)]
        triangle = tuple(sorted(corners))
        if triangle in seen or any(incidence[edge] >= 2 for edge in edges):
            new = []
            for source in face:
                new.append(len(data["positions"]))
                data["positions"].append(data["positions"][source])
            data["triangles"][index] = new
        else:
            seen.add(triangle)
            incidence.update(edges)


def save_skeletal_mesh(source_path: Path, donor_asset_path: str, dest_folder: str, dest_name: str, policy):
    import field_pants_wear_save as native
    from coyote_glove_wear_bind import bones, extract
    from coyote_glove_wear_save import io, remap_weights

    data, fp = read_mesh(source_path, dest_name)
    dest_path = f"{dest_folder}/{dest_name}"
    existing = u.load_asset(dest_path) if E.does_asset_exist(dest_path) else None

    donor = u.load_asset(donor_asset_path)
    if not donor:
        raise RuntimeError(f"Missing donor SkeletalMesh: {donor_asset_path}")
    mesh = extract(donor)
    remap_weights(data, dict(bones=bones(mesh), skeleton=donor.skeleton.get_path_name()))
    materials = [u.load_asset(ref) for ref in data["materials"]]
    if not all(materials):
        missing = [r for r, m in zip(data["materials"], materials) if not m]
        raise RuntimeError(f"Missing materials for {dest_path}: {missing}")
    native.separate_sewn_sheets(data)
    dyn = io.dynamic(data, mesh)

    if existing is not None and list(existing.get_editor_property("mesh_clothing_assets")):
        existing.set_editor_property("mesh_clothing_assets", [])
    asset = existing if existing is not None else A.duplicate_asset(dest_name, dest_folder, donor)
    asset.set_editor_property("physics_asset", None)
    asset.set_editor_property("lod_settings", None)
    count = S.get_lod_count(asset)
    if count > 1:
        S.remove_lods(asset, list(range(count - 1, 0, -1)))
    build = S.get_lod_build_settings(asset, 0)
    build.set_editor_property("use_full_precision_u_vs", True)
    build.set_editor_property("recompute_normals", False)
    S.set_lod_build_settings(asset, 0, build)

    opts = u.GeometryScriptCopyMeshToAssetOptions(
        replace_materials=True,
        new_materials=materials,
        new_material_slot_names=data["material_slots"],
        enable_recompute_normals=False,
        enable_recompute_tangents=True,
        bone_hierarchy_mismatch_handling=u.GeometryScriptBoneHierarchyMismatchHandling.REMAP_GEOMETRY_TO_REFERENCE_SKELETON,
    )
    _, status = u.GeometryScript_AssetUtils.copy_mesh_to_skeletal_mesh(dyn, asset, opts, u.GeometryScriptMeshWriteLOD(lod_index=0))
    if status != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError(f"copy_mesh_to_skeletal_mesh failed for {dest_path}")
    # All three LODs are authored meshes, including the two torso routes.
    inputs=[len(data['triangles'])]
    for level in (1,2):
        lfile=source_path.with_name(source_path.name.replace('.json.gz',f'_LOD{level}.json.gz'))
        lower,_=read_mesh(lfile,dest_name)
        inputs.append(len(lower['triangles']))
        remap_weights(lower,dict(bones=bones(mesh),skeleton=donor.skeleton.get_path_name()))
        # Preserve native slot identity even when the far mesh has fewer visible regions.
        mapping=[data['material_slots'].index(key) for key in lower['material_slots']]
        lower['triangle_materials']=[mapping[x] for x in lower['triangle_materials']]
        native.separate_sewn_sheets(lower)
        sub=io.dynamic(lower,mesh)
        _,st=u.GeometryScript_AssetUtils.copy_mesh_to_skeletal_mesh(sub,asset,opts,u.GeometryScriptMeshWriteLOD(lod_index=level))
        if st!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('Writing authored LOD '+str(level))
        build=S.get_lod_build_settings(asset,level)
        build.set_editor_property('use_full_precision_u_vs',True)
        build.set_editor_property('recompute_normals',False)
        S.set_lod_build_settings(asset,level,build)
        del sub,lower
    asset.set_editor_property('lod_settings',policy)
    E.set_metadata_tag(asset, "PGRevision", REV_TAG)
    E.set_metadata_tag(asset, "PGSourceSHA", fp)
    if not E.save_loaded_asset(asset, False):
        raise RuntimeError(f"Failed saving {dest_path}")

    res = dict(asset=asset.get_path_name(), source_sha256=fp, triangles_lod0=len(data["triangles"]), authored_triangles=inputs, lods=S.get_lod_count(asset), slots=data["material_slots"])
    print(f"PG_R9 SAVED_SK {dest_path}: tris={res['triangles_lod0']} lods={res['lods']} slots={res['slots']}", flush=True)
    del asset, donor, mesh, data, dyn
    gc.collect()
    return res


def save_static_mesh(source_path: Path, dest_folder: str, dest_name: str, item_tag: str):
    from ridge_boots_art_save import dynamic, supply_tangent_frames

    geom, fp = read_mesh(source_path, dest_name)
    dest_path = f"{dest_folder}/{dest_name}"
    existing = E.load_asset(dest_path) if E.does_asset_exist(dest_path) else None
    slots = geom["material_slots"]
    mat_objs = [u.load_asset(ref) for ref in geom["materials"]]
    if not all(mat_objs):
        raise RuntimeError(f"Missing StaticMesh materials for {dest_path}")

    separate_static_sheets(geom)
    dm = dynamic(geom)
    supply_tangent_frames(dm)
    if existing:
        asset = existing
        opts = u.GeometryScriptCopyMeshToAssetOptions(
            replace_materials=True, new_materials=mat_objs, new_material_slot_names=slots,
            enable_recompute_normals=False, enable_recompute_tangents=False,
        )
        _, outcome = u.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(dm, asset, opts, u.GeometryScriptMeshWriteLOD())
    else:
        opts = u.GeometryScriptCreateNewStaticMeshAssetOptions(
            enable_recompute_normals=False, enable_recompute_tangents=False, enable_collision=False
        )
        asset, outcome = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(dm, dest_path, opts)
    if outcome != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError(f"Failed creating StaticMesh {dest_path}")

    asset.set_editor_property("static_materials", [u.StaticMaterial(material_interface=m, material_slot_name=s) for s, m in zip(slots, mat_objs)])
    if item_tag=='ue_priestess_guard_helmet' and dest_name=='SM_PG_Helmet_Jason':
        for level in (1,2):
            local=source_path.with_name(source_path.name.replace('.json.gz',f'_LOD{level}.json.gz'))
            lower,_=read_mesh(local,dest_name)
            separate_static_sheets(lower)
            sub=dynamic(lower)
            supply_tangent_frames(sub)
            opts=u.GeometryScriptCopyMeshToAssetOptions(replace_materials=True,new_materials=mat_objs,
                new_material_slot_names=slots,enable_recompute_normals=False,enable_recompute_tangents=False)
            _,st=u.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(sub,asset,opts,u.GeometryScriptMeshWriteLOD(lod_index=level))
            if st!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('Socket LOD '+str(level))
            del lower,sub
        SM.set_lod_screen_sizes(asset,[1.,.30,.11])
    else:
        red = u.StaticMeshReductionOptions()
        red.auto_compute_lod_screen_size = False
        red.reduction_settings = [u.StaticMeshReductionSettings(percent_triangles=frac, screen_size=sz) for frac, sz in ((1.0, 1.0), (0.38, 0.25), (0.14, 0.08))]
        if SM.set_lods(asset, red) != 3:
            raise RuntimeError(f"Could not generate 3 LODs for {dest_path}")
    for lod in range(3):
        b = SM.get_lod_build_settings(asset, lod)
        b.set_editor_property("use_full_precision_u_vs", True)
        b.set_editor_property("use_high_precision_tangent_basis", True)
        b.set_editor_property("recompute_tangents", False)
        SM.set_lod_build_settings(asset, lod, b)
    if 'Pickup' in dest_name and item_tag in ('ue_priestess_guard_gauntlets','ue_priestess_guard_helmet'):
        SM.remove_collisions(asset)
        SM.add_simple_collisions(asset,u.ScriptingCollisionShapeType.BOX)
    E.set_metadata_tag(asset, "EquipmentDefinition", item_tag)
    E.set_metadata_tag(asset, "PGRevision", REV_TAG)
    E.set_metadata_tag(asset, "PGSourceSHA", fp)
    if not E.save_loaded_asset(asset, False):
        raise RuntimeError(f"Failed saving {dest_path}")
    res = dict(asset=asset.get_path_name(), source_sha256=fp, triangles_lod0=len(geom["triangles"]), lods=SM.get_lod_count(asset))
    print(f"PG_R9 SAVED_SM {dest_path}: tris={res['triangles_lod0']} lods={res['lods']}", flush=True)
    del dm, geom, asset
    gc.collect()
    return res




def surface(name):
    path=path_for(name)
    mat=E.load_asset(path) if E.does_asset_exist(path) else A.create_asset('M_PG_'+name,BASE_GAME+'/Materials',u.Material,u.MaterialFactoryNew())
    cloth=name in ('Wool','Cloth')
    mat.set_editor_property('used_with_skeletal_mesh',True)
    if name=='Wool':mat.set_editor_property('used_with_clothing',True)
    mat.set_editor_property('two_sided',name in ['Mail','Wool','HelmPlume','HelmMail','Iron','Interior'])
    mat.set_editor_property('use_material_attributes',True)
    mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_CLOTH if cloth else u.MaterialShadingModel.MSM_DEFAULT_LIT)
    L.delete_all_material_expressions(mat)
    attrs=L.create_material_expression(mat,u.MaterialExpressionMakeMaterialAttributes,420,10)
    L.connect_material_property(attrs,'',u.MaterialProperty.MP_MATERIAL_ATTRIBUTES)
    def assign(channel,value,y):
        if type(value)==tuple:
            n=L.create_material_expression(mat,u.MaterialExpressionConstant3Vector,20,y)
            n.set_editor_property('constant',u.LinearColor(*value,1.))
        else:
            n=L.create_material_expression(mat,u.MaterialExpressionConstant,20,y)
            n.set_editor_property('r',float(value))
        L.connect_material_expressions(n,'',attrs,channel)
    if name in ('Iron','Interior','Core','Glass'):
        color={'Iron':(.021,.026,.035),'Interior':(.003,.003,.004),'Core':(.135,.92,.69),'Glass':(.024,.195,.164)}[name]
        assign('BaseColor',color,-150)
        assign('Roughness',.16 if name=='Glass' else .565,0)
        assign('Metallic',.88 if name=='Iron' else .0,120)
        if name in ('Core','Glass'):
            assign('EmissiveColor',(.36,3.94,2.78) if name=='Core' else (.005,.08,.079),240)
        if name=='Glass':
            mat.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT)
            assign('Opacity',.53,360)
    else:
        if name=='Wool':
            mask=import_tex(SRC_ROOT.parent/'Stage2R7'/'Maps/Wool_Weather.png',BASE_GAME+'/Textures','T_PG_Wool_Weather','WeatherMask',True)
            rain=L.create_material_expression(mat,u.MaterialExpressionTextureSampleParameter2D,-1090,615)
            rain.set_editor_property('parameter_name','WeatherMask')
            rain.set_editor_property('texture',mask)
            rain.set_editor_property('sampler_type',u.MaterialSamplerType.SAMPLERTYPE_MASKS)
            wet=L.create_material_expression(mat,u.MaterialExpressionScalarParameter,-1090,860)
            wet.set_editor_property('parameter_name','Wetness')
            wet.set_editor_property('default_value',.0)
            amount=L.create_material_expression(mat,u.MaterialExpressionMultiply,-670,665)
            L.connect_material_expressions(wet,'',amount,'A')
            L.connect_material_expressions(rain,'R',amount,'B')
        for i,(ch,typ,ports) in enumerate([
            ('BaseColor','COLOR',dict(RGB='BaseColor')),
            ('NormalDX','NORMAL',dict(RGB='Normal')),
            ('ORM','MASKS',dict(R='AmbientOcclusion',G='Roughness',B='Metallic'))]):
            maps=SRC_ROOT.parent/('Stage2R8' if name.startswith('Helm') else 'Stage2R7')
            if ch=='NormalDX' and name in ('Plate','HelmPlate','Mail','HelmMail'):maps=SRC_ROOT
            tex=import_tex(maps/'Maps'/(name+'_'+ch+'.png'),BASE_GAME+'/Textures','T_PG_'+name+'_'+ch,ch,name in ('Wool','Plate','Mail','HelmPlume','HelmMail','HelmPlate'))
            nd=L.create_material_expression(mat,u.MaterialExpressionTextureSampleParameter2D,-340,-230+i*256)
            nd.set_editor_property('parameter_name',ch)
            nd.set_editor_property('texture',tex)
            nd.set_editor_property('sampler_type',getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+typ))
            for pin,port in ports.items():
                if name=='Wool' and port in ('BaseColor','Roughness'):
                    y=-320 if port=='BaseColor' else 290
                    darker=L.create_material_expression(mat,u.MaterialExpressionMultiply,-30,y)
                    darker.set_editor_property('const_b',.55 if port=='BaseColor' else .69)
                    L.connect_material_expressions(nd,pin,darker,'A')
                    mix=L.create_material_expression(mat,u.MaterialExpressionLinearInterpolate,180,y)
                    L.connect_material_expressions(nd,pin,mix,'A')
                    L.connect_material_expressions(darker,'',mix,'B')
                    L.connect_material_expressions(amount,'',mix,'Alpha')
                    L.connect_material_expressions(mix,'',attrs,port)
                else:L.connect_material_expressions(nd,pin,attrs,port)
        if cloth:
            assign('ClearCoat',.23,500)
            assign('SubsurfaceColor',(.052,.054,.065),640)
    if L.recompile_material(mat):raise RuntimeError('Material generation failed '+name)
    E.set_metadata_tag(mat,'PGRevision',REV_TAG)
    if not E.save_loaded_asset(mat,False):raise RuntimeError('Could not save '+name)
    print('PG_R9 Material',path,flush=True)
    return mat.get_path_name()

def main():
    record=dict(isolated_host=str(host),published=False,materials={},skeletal={},static={})
    if (receipt/'import.json').is_file() and os.getenv('PG_CONTINUE')=='1':
        record=json.loads((receipt/'import.json').read_bytes())
    def persist():
        (receipt/'import.json').write_text(json.dumps(record,indent=2),encoding='utf8')
    for name in ('Iron','Interior','Core','Glass','Plate','Mail','Bronze','Leather','HelmPlate','HelmMail','HelmPlume','Wool','Cloth'):
        if name not in record['materials'] or (name=='Wool' and not record.get('hem_wetness')):
            record['materials'][name]=surface(name)
            if name=='Wool':record['hem_wetness']='Weather.R * Wetness (default 0)'
    persist()
    lod=ensure_lod_policy()
    geo=SRC_ROOT/'Authored'
    for part,mode,donor in [
        ('Cuirass','_world','PatrolShirtR2/Wear/Jason/SK_TS01_Patrol_Jason_dbf2c4b95dbdf45a'),
        ('Cuirass','_owner','PatrolShirtR2/Wear/Jason/SK_TS01_Patrol_Jason_9a416a8e7c17d254'),
        ('Helmet','','PatrolShirtR2/Wear/Jason/SK_TS01_Patrol_Jason_dbf2c4b95dbdf45a'),
        ('Legs','_boot','FieldTrousersR2/Wear/Jason/SK_TS01_FieldTrousers_boot_Jason'),
        ('Legs','','FieldTrousersR2/Wear/Jason/SK_TS01_FieldTrousers_Jason'),
        ('Gauntlets','','CoyoteGlovesR2/Wear/Jason/SK_TS01_CoyoteGloves_Jason'),
        ('Boots','','RidgeBootsR2/Wear/Jason/SK_TS01_RidgeBoots_Jason')]:
        name='SK_PG_'+part+'_Jason'+mode
        if name in record['skeletal']:continue
        source='LegsStandard' if part=='Legs' and not mode else part
        row=save_skeletal_mesh(geo/(source+'.json.gz'),DONOR_GAME+'/'+donor,BASE_GAME+'/'+part+'/Wear/Jason',name,lod)
        if part=='Cuirass':
            asset=E.load_asset(row['asset'])
            recipe=str(SRC_ROOT/'Drape/pg_robe_collision_jason.json')
            if not u.FPSModularOutfitComponent.build_mage_robe_drape_for_body(asset,recipe):raise RuntimeError('Binding failed '+name)
            if not E.save_loaded_asset(asset,False):raise RuntimeError('Cannot save binding '+name)
            row['chaos_bound']=True
            print('PG_R9 Chaos',name,flush=True)
        record['skeletal'][name]=row
        persist()
    for part in ['Helmet_Socket','Helmet','Cuirass','Legs','Gauntlets','Boots']:
        attach=part.endswith('_Socket')
        name='SM_PG_Helmet_Jason' if attach else 'SM_PG_'+part+'_Pickup'
        if name in record['static']:continue
        source=part if attach else part+'_LOD1'
        record['static'][name]=save_static_mesh(geo/(source+'.json.gz'),BASE_GAME+('/Helmet/Wear' if attach else '/Pickups'),name,'ue_priestess_guard_'+part.split('_')[0].lower())
        persist()
    print('PG_R9 Host packages saved',flush=True)
main()
