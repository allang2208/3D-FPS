"""Publish a new grizzly set or a named, backed-up revision via Invoke-UEPython."""
from pathlib import Path
import json
import os
import sys
import unreal as u

PROJECT = Path(__file__).resolve().parents[3]
sys.path.insert(0,str(PROJECT/'Tools/Build'))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__)

SOURCE = Path(os.environ['FPS_BEAR_BATCH'])
POUNCE = SOURCE.parts[-3:]==('GrizzlyBear','R6','Pounce')
CLAWS = SOURCE.parts[-3:]==('GrizzlyBear','R6','Claws')
CLAW_PASS = os.environ.get('FPS_BEAR_CLAWS_EDIT','') if CLAWS else ''
UPDATE_CLAWS = CLAW_PASS in ('Impact','ClawDrive')
CLAW_RECEIPT = 'ue_'+CLAW_PASS.lower()+'_saved.json' if UPDATE_CLAWS else 'ue_saved.json'
if not (POUNCE or CLAWS) and (SOURCE.name not in {'R1','R2','R3','R4','R5'} or SOURCE.parent.name != 'GrizzlyBear'):
    raise ValueError('Expected a versioned GrizzlyBear production source')
DEST = '/Game/Monsters/Wildlife/GrizzlyBear/'+('R6/' if POUNCE or CLAWS else '')+SOURCE.name
R2 = '/Game/Monsters/Wildlife/GrizzlyBear/R2'
E = u.EditorAssetLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
M = u.MaterialEditingLibrary
COMP = u.TextureCompressionSettings
KIND = u.FBXImportType
SK = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
REPORT = {'queue': os.environ['FPSGAME_QUEUE_BATCH'], 'assets':[], 'runtime_tested':False,
          'source':'https://grab3d.com/models/animals/grizzly-bear/', 'placement':False}


def save(asset):
    if not asset or not E.save_loaded_asset(asset,False):
        raise RuntimeError(f'Could not write {asset}')
    REPORT['assets'].append(asset.get_path_name())
    (SOURCE/CLAW_RECEIPT).write_text(json.dumps(REPORT,indent=2),encoding='utf-8')
    u.log('GRIZZLY_SAVED '+asset.get_path_name())


def import_one(path,folder,name,opts=None,replace_claws=False):
    if replace_claws and not (UPDATE_CLAWS and folder==DEST+'/Animations' and name in {
            'A_WL_GrizzlyBear_AttackTripleClaw','A_WL_GrizzlyBear_AttackSingleSweep',
            'A_WL_GrizzlyBear_AttackSingleSweep_RM'}):
        raise RuntimeError('Unexpected reimport target '+name)
    task=u.AssetImportTask()
    task.filename=str(path)
    task.destination_path=folder
    task.destination_name=name
    task.automated=True
    task.replace_existing=replace_claws
    if replace_claws:
        task.replace_existing_settings=True
    task.save=False
    if opts:
        task.options=opts
    TOOLS.import_asset_tasks([task])
    if replace_claws and folder+'/'+name+'.'+name not in [str(x) for x in task.imported_object_paths]:
        raise RuntimeError('Importer did not return '+name)
    out=u.load_asset(folder+'/'+name)
    if not out:
        raise RuntimeError('Import failed '+str(path))
    return out


def material(info):
    folder=DEST+'/Textures'
    E.make_directory(folder)
    mat=TOOLS.create_asset('M_GrizzlyBear',DEST,u.Material,u.MaterialFactoryNew())
    mat.set_editor_property('used_with_skeletal_mesh',True)
    mat.set_editor_property('two_sided',False)
    mat.set_editor_property('blend_mode',u.BlendMode.BLEND_OPAQUE)
    for i,(role,props) in enumerate(info['textures'].items()):
        src=SOURCE/'Textures'/props['file']
        tex=import_one(src,folder,src.stem)
        tex.set_editor_property('srgb',role=='BC')
        tex.set_editor_property('never_stream',False)
        tex.set_editor_property('max_texture_size',4096)
        group=u.TextureGroup.TEXTUREGROUP_CHARACTER
        sample=u.MaterialSamplerType.SAMPLERTYPE_COLOR
        if role=='N':
            tex.set_editor_property('compression_settings',COMP.TC_NORMALMAP)
            tex.set_editor_property('flip_green_channel',True)
            group=u.TextureGroup.TEXTUREGROUP_CHARACTER_NORMAL_MAP
            sample=u.MaterialSamplerType.SAMPLERTYPE_NORMAL
        elif role=='BC':
            tex.set_editor_property('compression_settings',COMP.TC_DEFAULT)
        else:
            tex.set_editor_property('compression_settings',COMP.TC_MASKS)
            sample=u.MaterialSamplerType.SAMPLERTYPE_MASKS
        tex.set_editor_property('lod_group',group)
        save(tex)
        n=M.create_material_expression(mat,u.MaterialExpressionTextureSample,-680,-285+265*i)
        n.texture=tex
        n.sampler_type=sample
        if role=='BC':
            M.connect_material_property(n,'RGB',u.MaterialProperty.MP_BASE_COLOR)
        elif role=='N':
            M.connect_material_property(n,'RGB',u.MaterialProperty.MP_NORMAL)
        else:
            # Preserve source roughness, avoiding glossy metal-like fur.
            clamp=M.create_material_expression(mat,u.MaterialExpressionClamp,-300,-230+265*i)
            clamp.set_editor_property('min_default',.34)
            clamp.set_editor_property('max_default',.97)
            M.connect_material_expressions(n,'G' if role=='MR' else 'R',clamp,'')
            M.connect_material_property(clamp,'',u.MaterialProperty.MP_ROUGHNESS)
    if not {'R','MR'}.intersection(info['textures']):
        rough=M.create_material_expression(mat,u.MaterialExpressionConstant,-270,250)
        rough.set_editor_property('r',.76)
        M.connect_material_property(rough,'',u.MaterialProperty.MP_ROUGHNESS)
    M.recompile_material(mat)
    save(mat)
    return mat


def fbx(skeleton=None):
    opt=u.FbxImportUI()
    opt.automated_import_should_detect_type=False
    opt.mesh_type_to_import=KIND.FBXIT_ANIMATION if skeleton else KIND.FBXIT_SKELETAL_MESH
    opt.import_as_skeletal=not bool(skeleton)
    opt.import_mesh=not bool(skeleton)
    opt.import_animations=bool(skeleton)
    opt.import_materials=False
    opt.import_textures=False
    opt.create_physics_asset=False
    if skeleton:
        opt.skeleton=skeleton
        data=opt.anim_sequence_import_data
        data.set_editor_property('animation_length',u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
        data.set_editor_property('use_default_sample_rate',False)
        data.set_editor_property('custom_sample_rate',60)
        data.set_editor_property('import_bone_tracks',True)
        data.set_editor_property('remove_redundant_keys',False)
    else:
        data=opt.skeletal_mesh_import_data
        data.set_editor_property('use_t0_as_ref_pose',False)
        data.set_editor_property('normal_import_method',u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
    data.set_editor_property('convert_scene',True)
    data.set_editor_property('convert_scene_unit',True)
    data.set_editor_property('import_uniform_scale',1.)
    return opt


def create_mesh(info):
    mat=material(info)
    mesh=import_one(SOURCE/'Exports/SK_GrizzlyBear_LOD0.fbx',DEST,'SK_WL_GrizzlyBear',fbx())
    u.SystemLibrary.execute_console_command(None,'Editor.AsyncAssetCompilationFinishAll')
    skeleton=mesh.get_editor_property('skeleton')
    for i in (1,2):
        path=SOURCE/f'Exports/SK_GrizzlyBear_LOD{i}.fbx'
        if SK.import_lod(mesh,i,str(path))<0:
            raise RuntimeError('Could not add '+str(path))
    u.SystemLibrary.execute_console_command(None,'Editor.AsyncAssetCompilationFinishAll')
    for level in range(3):
        build=SK.get_lod_build_settings(mesh,level)
        build.set_editor_property('recompute_tangents',True)
        build.set_editor_property('use_mikk_t_space',True)
        build.set_editor_property('use_full_precision_u_vs',True)
        SK.set_lod_build_settings(mesh,level,build)
    slots=list(mesh.get_editor_property('materials'))
    for slot in slots:
        slot.set_editor_property('material_interface',mat)
    mesh.set_editor_property('materials',slots)
    mesh.set_editor_property('enable_per_poly_collision',False)
    save(skeleton)
    save(mesh)
    return mesh


def publish_pounce():
    info=json.loads((SOURCE/'authoring.json').read_text(encoding='utf-8'))
    if info['version']!='R6-Pounce' or (E.does_directory_exist(DEST) and E.list_assets(DEST,True,False)):
        raise RuntimeError('Pounce needs the dedicated take and an empty destination')
    base='/Game/Monsters/Wildlife/GrizzlyBear/R5/DA_WL_GrizzlyBear_AnimationSet'
    original=u.load_asset(base)
    mesh=original.get_editor_property('reference_mesh')
    skeleton=mesh.get_editor_property('skeleton')
    REPORT.update(inherits=base,take=info['take'],capture=info['process'],distance_m=info['forward_m'],
                  contact_seconds=info['contact_seconds'],template_role=info['in_place'])
    folder=DEST+'/Animations'
    E.make_directory(folder)
    u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
    for role in (info['in_place'],info['root_motion']):
        rm=role==info['root_motion']
        name='A_WL_GrizzlyBear_'+role
        seq=import_one(SOURCE/'Exports'/(name+'.fbx'),folder,name,fbx(skeleton))
        seq.set_editor_property('enable_root_motion',rm)
        seq.set_editor_property('force_root_lock',not rm)
        seq.set_editor_property('root_motion_root_lock',u.RootMotionRootLock.ANIM_FIRST_FRAME)
        seq.set_editor_property('rate_scale',1.)
        if hasattr(seq,'set_preview_mesh'):
            seq.set_preview_mesh(mesh)
        save(seq)
        if not rm:
            inplace=seq
    # This template samples poses. Travel belongs to the caller. The alternate
    # RM sequence is for players which actually consume animation root motion.
    action=u.QuadrupedTemplateAction()
    for key,value in dict(sequence=inplace,loop=False,hold_last_pose=False,terminal=False,
                          next_action='',blend_seconds=.1,play_rate=1.,
                          contact_start_seconds=info['contact_seconds'][0],
                          contact_end_seconds=info['contact_seconds'][1]).items():
        action.set_editor_property(key,value)
    aset=E.duplicate_asset(base,DEST+'/DA_WL_GrizzlyBear_AnimationSet')
    actions={key:val for key,val in original.get_editor_property('actions').items()}
    actions[info['in_place']]=action
    aset.set_editor_property('actions',actions)
    save(aset)
    create_template(mesh,aset)


def publish():
    info=json.loads((SOURCE/'authoring.json').read_text(encoding='utf-8'))
    if 'BC' not in info['textures']:
        raise RuntimeError('No base texture supplied')
    if E.does_directory_exist(DEST) and E.list_assets(DEST,True,False):
        raise RuntimeError('Refusing to replace a previous release '+DEST)
    inherited={}
    polished = SOURCE.name=='R5'
    with_reactions = SOURCE.name in ('R4','R5')
    data_type = u.GrizzlyReactionSet if polished else u.QuadrupedAnimationSet
    if SOURCE.name=='R3' or with_reactions:
        mesh=u.load_asset(R2+'/SK_WL_GrizzlyBear')
        for role in ('Idle','Walk'):
            inherited[role]=u.load_asset(R2+'/Animations/A_WL_GrizzlyBear_'+role)
        if not mesh or not all(inherited.values()):
            raise RuntimeError('Missing R2 bear, idle or walk')
        REPORT['uses_R2']=[asset.get_path_name() for asset in (mesh,*inherited.values())]
        if with_reactions:
            inherited['Run']=u.load_asset('/Game/Monsters/Wildlife/GrizzlyBear/R3/Animations/A_WL_GrizzlyBear_Run')
            if not inherited['Run']:
                raise RuntimeError('Missing R3 run')
            REPORT.update(uses_R3=inherited['Run'].get_path_name(),trial=not polished,
                          capture=info.get('process','MoCapAnything V2 + contact correction'))
    E.make_directory(DEST)
    u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
    if not inherited:
        mesh=create_mesh(info)
    skeleton=mesh.get_editor_property('skeleton')

    folder=DEST+'/Animations'
    E.make_directory(folder)
    actions={}
    reactions=list(info['reaction_clips']) if with_reactions else []
    blend_times={'HitLight':.067,'HitMedium':.075,'HitHeavy':.083,
                 'StunEnter':.13,'StunLoop':.05,'StunExit':.23,
                 'Knockdown':.11,'KnockdownIdle':.04,'GetUp':.15,
                 'Death':.16,'HitDowned':.10,'DeathDowned':.15,'FatalFall':.033}
    for role in ['Idle','Walk','Run']+reactions:
        name='A_WL_GrizzlyBear_'+role
        seq=inherited.get(role)
        if seq is None:
            seq=import_one(SOURCE/'Exports'/(name+'.fbx'),folder,name,fbx(skeleton))
            seq.set_editor_property('enable_root_motion',False)
            seq.set_editor_property('force_root_lock',True)
            seq.set_editor_property('root_motion_root_lock',u.RootMotionRootLock.ANIM_FIRST_FRAME)
            seq.set_editor_property('rate_scale',1.)
            if hasattr(seq,'set_preview_mesh'):
                seq.set_preview_mesh(mesh)
            save(seq)
        action=u.QuadrupedTemplateAction()
        loops=role in ('Idle','Walk','Run','KnockdownIdle','StunLoop')
        follow={'Knockdown':'KnockdownIdle','StunEnter':'StunLoop','HitDowned':'KnockdownIdle'}.get(role,'')
        terminal=role in ('Death','DeathDowned','FatalFall')
        seconds=blend_times.get(role,.15) if polished else (.06 if role in reactions else .15)
        for key,val in dict(sequence=seq,loop=loops,hold_last_pose=terminal,terminal=terminal,
                            next_action=follow,blend_seconds=seconds,
                            play_rate=1.,contact_start_seconds=-1.,
                            contact_end_seconds=-1.).items():
            action.set_editor_property(key,val)
        actions[role]=action
    df=u.DataAssetFactory()
    df.set_editor_property('data_asset_class',data_type)
    aset=TOOLS.create_asset('DA_WL_GrizzlyBear_AnimationSet',DEST,data_type,df)
    for prop,val in dict(reference_mesh=mesh,actions=actions,walk_speed=120.,run_speed=386./.6,
                         run_phase_offset=.883).items():
        aset.set_editor_property(prop,val)
    save(aset)
    create_template(mesh,aset)


def create_template(mesh,aset):
    bf=u.BlueprintFactory()
    bf.set_editor_property('parent_class',u.QuadrupedAnimationTemplate)
    bp=TOOLS.create_asset('BP_QP_GrizzlyBear',DEST,u.Blueprint,bf)
    u.BlueprintEditorLibrary.compile_blueprint(bp)
    defaults=u.get_default_object(bp.generated_class())
    defaults.set_editor_property('animation_set',aset)
    defaults.set_editor_property('use_owner_velocity',False)
    defaults.set_editor_property('manual_speed',0.)
    defaults.get_editor_property('mesh').set_skeletal_mesh_asset(mesh)
    save(bp)
    u.log('GRIZZLY_WRITTEN '+DEST)


def apply_landing_fix():
    """Replace only the two existing R6 sequences, retaining every reference."""
    import hashlib
    prior=SOURCE/'BeforeLandingLock'
    backup=json.loads((prior/'sha256.json').read_text(encoding='utf-8-sig'))
    meta=json.loads((SOURCE/'authoring.json').read_text(encoding='utf-8'))
    report_path=SOURCE/'ue_landing_saved.json'
    if not POUNCE or meta.get('revision')!='LandingLock' or report_path.exists():
        raise RuntimeError('Requires an unpublished, backed up R6 landing revision')
    folder=DEST+'/Animations'
    roles=['A_WL_GrizzlyBear_AttackPounce','A_WL_GrizzlyBear_AttackPounce_RM']
    mesh=u.load_asset(R2+'/SK_WL_GrizzlyBear')
    skeleton=mesh.get_editor_property('skeleton')
    for name in roles:
        fn=name+'.uasset'
        live=PROJECT/'Content'/folder[len('/Game/'):]/fn
        for item in (live,prior/'Animations'/fn):
            if hashlib.sha256(item.read_bytes()).hexdigest().upper()!=backup['Animations/'+fn]:
                raise RuntimeError('Animation has changed since backup '+str(item))
        if not (SOURCE/'Exports'/(name+'.fbx')).is_file():
            raise FileNotFoundError(name)

    u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
    clips=[]
    for name in roles:
        job=u.AssetImportTask()
        job.filename=str(SOURCE/'Exports'/(name+'.fbx'))
        job.destination_path=folder
        job.destination_name=name
        job.automated=True
        job.replace_existing=True
        job.replace_existing_settings=True
        job.save=False
        job.options=fbx(skeleton)
        TOOLS.import_asset_tasks([job])
        path=folder+'/'+name+'.'+name
        if path not in [str(v) for v in job.imported_object_paths]:
            raise RuntimeError('Importer did not return '+path+' '+str(job.imported_object_paths))
        seq=u.load_asset(path)
        if seq.get_editor_property('skeleton')!=skeleton or abs(seq.get_play_length()-206/60.)>.001:
            raise RuntimeError('Unexpected rig or action duration '+name)
        rm=name.endswith('_RM')
        seq.set_editor_property('enable_root_motion',rm)
        seq.set_editor_property('force_root_lock',not rm)
        seq.set_editor_property('root_motion_root_lock',u.RootMotionRootLock.ANIM_FIRST_FRAME)
        seq.set_editor_property('rate_scale',1.)
        if hasattr(seq,'set_preview_mesh'):
            seq.set_preview_mesh(mesh)
        clips.append(seq)
    REPORT.update(revision=meta['revision'],prior=str(prior),compressed_contacts={})
    for clip in clips:
        if not E.save_loaded_asset(clip,False):
            raise RuntimeError('Save failed '+clip.get_path_name())
        REPORT['assets'].append(clip.get_path_name())
        report_path.write_text(json.dumps(REPORT,indent=2),encoding='utf-8')
    u.SystemLibrary.execute_console_command(None,'Editor.AsyncAssetCompilationFinishAll')
    # Requested landing check: compare world-space wrist and toe heights
    # against the idle endpoint after each paw has made contact.
    opt=u.AnimPoseEvaluationOptions()
    opt.evaluation_type=u.AnimDataEvalType.COMPRESSED
    opt.optional_skeletal_mesh=mesh
    pose_api=u.AnimPoseExtensions
    for seq in clips:
        tracks={}
        for frame in range(137,207):
            pose=pose_api.get_anim_pose_at_time(seq,min(frame/60.,seq.get_play_length()),opt)
            if frame==137:
                tracks={str(b):[] for b in pose_api.get_bone_names(pose)
                        if str(b).lower().startswith(('fronthorselink','frontfoot','fronttoe'))}
            for name,z in tracks.items():
                if frame>=(140 if name.lower().endswith('l') else 137):
                    z.append(pose_api.get_bone_pose(pose,name,u.AnimPoseSpaces.WORLD).translation.z*10.)
        REPORT['compressed_contacts'][seq.get_name()]={k:dict(samples=len(z),
            rise_over_idle_mm=round(max(z)-z[-1],4),range_mm=round(max(z)-min(z),4))
            for k,z in tracks.items()}
    report_path.write_text(json.dumps(REPORT,indent=2),encoding='utf-8')
    u.log('GRIZZLY_LANDING_SAVED '+str(REPORT['assets']))


def require_claw_backup(info):
    import hashlib
    backup=SOURCE/('Before'+CLAW_PASS)
    manifest=json.loads((backup/'sha256.json').read_text(encoding='utf-8-sig'))
    if info.get('revision')!=CLAW_PASS or (SOURCE/CLAW_RECEIPT).exists():
        raise RuntimeError('Requires matching unpublished claw exports')
    if CLAW_PASS=='ClawDrive':
        previous=json.loads((backup/'authoring.json').read_text(encoding='utf-8'))
        for role,action in info['actions'].items():
            if any(action[k]!=previous['actions'][role][k] for k in ('contacts','frames','forward_m')):
                raise RuntimeError('ClawDrive must preserve existing action timing and travel')
    files=['Animations/A_WL_GrizzlyBear_'+key+'.uasset' for key in
           ('AttackTripleClaw','AttackSingleSweep','AttackSingleSweep_RM')]
    files.append('DA_WL_GrizzlyBear_AnimationSet.uasset')
    for fn in files:
        for path in (PROJECT/'Content'/DEST[len('/Game/'):]/fn,backup/'UE'/fn):
            if hashlib.sha256(path.read_bytes()).hexdigest().upper()!=manifest['UE/'+fn]:
                raise RuntimeError('Changed since backup '+str(path))
    REPORT.update(revision=info['revision'],backup=str(backup))


def publish_claws():
    info=json.loads((SOURCE/'authoring.json').read_text(encoding='utf-8'))
    if UPDATE_CLAWS:
        require_claw_backup(info)
    elif info['version']!='R6-Claws' or (E.does_directory_exist(DEST) and E.list_assets(DEST,True,False)):
        raise RuntimeError('Claw attacks require a new R6/Claws destination')
    prior='/Game/Monsters/Wildlife/GrizzlyBear/R6/Pounce/DA_WL_GrizzlyBear_AnimationSet'
    source_set=u.load_asset(DEST+'/DA_WL_GrizzlyBear_AnimationSet' if UPDATE_CLAWS else prior)
    mesh=source_set.get_editor_property('reference_mesh')
    skeleton=mesh.get_editor_property('skeleton')
    actions={k:v for k,v in source_set.get_editor_property('actions').items()}
    REPORT.update(inherits=prior,attack_contacts={},capture=info['process'])
    folder=DEST+'/Animations'
    E.make_directory(folder)
    u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
    changed=[]
    for role,record in info['actions'].items():
        hits=record['contacts']
        REPORT['attack_contacts'][role]=hits
        for variant in (role,record['root_variant']):
            if not variant:
                continue
            rm=variant!=role
            name='A_WL_GrizzlyBear_'+variant
            seq=import_one(SOURCE/'Exports'/(name+'.fbx'),folder,name,fbx(skeleton),replace_claws=UPDATE_CLAWS)
            if seq.get_editor_property('skeleton')!=skeleton or abs(seq.get_play_length()-record['seconds'])>.001:
                raise RuntimeError('Unexpected skeleton or duration '+name)
            seq.set_editor_property('enable_root_motion',rm)
            seq.set_editor_property('force_root_lock',not rm)
            seq.set_editor_property('root_motion_root_lock',u.RootMotionRootLock.ANIM_FIRST_FRAME)
            seq.set_editor_property('rate_scale',1.)
            if hasattr(seq,'set_preview_mesh'):
                seq.set_preview_mesh(mesh)
            if not u.AnimationLibrary.is_valid_anim_notify_track_name(seq,'ClawTiming'):
                u.AnimationLibrary.add_animation_notify_track(seq,'ClawTiming')
            names={str(m.get_editor_property('marker_name')) for m in u.AnimationLibrary.get_animation_sync_markers(seq)}
            for idx,hit in enumerate(hits,1):
                for tag,frame in zip(('Begin','Impact','Release'),hit['frames']):
                    marker=f"Claw{idx}_{hit['paw']}_{tag}"
                    if UPDATE_CLAWS and marker in names:
                        u.AnimationLibrary.remove_animation_sync_markers_by_name(seq,marker)
                    u.AnimationLibrary.add_animation_sync_marker(seq,marker,float(frame)/60.,'ClawTiming')
            changed.append(seq)
            REPORT.setdefault('timing_frames',{})[variant]={
                str(m.get_editor_property('marker_name')):round(m.get_editor_property('time')*60.)
                for m in u.AnimationLibrary.get_animation_sync_markers(seq)}
            if rm or CLAW_PASS=='ClawDrive':
                continue
            # The template supports one window. Preserve separate combo beats
            # on the sequence rather than creating a continuous damage span.
            if UPDATE_CLAWS:
                action=next(value for key,value in actions.items() if str(key)==role)
                action.set_editor_property('sequence',seq)
                if len(hits)==1:
                    action.set_editor_property('contact_start_seconds',hits[0]['seconds'][0])
                    action.set_editor_property('contact_end_seconds',hits[0]['seconds'][2])
                continue
            action=u.QuadrupedTemplateAction()
            for key,value in dict(sequence=seq,loop=False,hold_last_pose=False,terminal=False,
                    next_action='',blend_seconds=.095,play_rate=1.,
                    contact_start_seconds=hits[0]['seconds'][0] if len(hits)==1 else -1.,
                    contact_end_seconds=hits[0]['seconds'][2] if len(hits)==1 else -1.).items():
                action.set_editor_property(key,value)
            actions[role]=action
    for seq in changed:
        save(seq)
    if CLAW_PASS=='ClawDrive':
        return
    aset=source_set if UPDATE_CLAWS else E.duplicate_asset(prior,DEST+'/DA_WL_GrizzlyBear_AnimationSet')
    aset.set_editor_property('actions',actions)
    save(aset)
    if not UPDATE_CLAWS:
        create_template(mesh,aset)


if CLAWS:
    publish_claws()
elif POUNCE and os.environ.get('FPS_BEAR_LANDING')=='LandingLock':
    apply_landing_fix()
elif POUNCE:
    publish_pounce()
else:
    publish()
