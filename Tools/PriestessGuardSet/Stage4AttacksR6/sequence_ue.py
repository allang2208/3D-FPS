"""Assemble a standalone, spawnable Sequencer take in the isolated asset batch."""
import json,unreal as u

def finish_take(take):
    # A copied animation can still be awaiting compression when a commandlet
    # exits. The project authoring helper drains both pending and new requests.
    finish=u.WeaponAnimationAuthoring.finalize_authored_animation
    if not take or not finish(take):raise RuntimeError('take compression')
    if take.get_editor_property('enable_root_motion'):
        take.set_editor_property('enable_root_motion',False)
    if take.get_editor_property('force_root_lock'):
        take.set_editor_property('force_root_lock',False)
    if not finish(take) or not u.EditorAssetLibrary.save_loaded_asset(take,False):
        raise RuntimeError('take root')
    print('PG_HB Saved animated take root',take.get_path_name(),flush=True)

def author(receipt,base):
    file=receipt/'import.json'
    record=json.loads(file.read_bytes())
    E=u.EditorAssetLibrary
    name='LS_PG_Whirlwind'
    dest=base+'/Guard/FX'
    if E.does_asset_exist(dest+'/'+name):
        if record['whirlwind_fx'].get('take_animation'):
            finish_take(E.load_asset(record['whirlwind_fx']['take_animation']))
        seq=E.load_asset(dest+'/'+name)
        if record['whirlwind_fx'].get('sequence')!=seq.get_path_name():
            raise RuntimeError('Existing take preserved')
        mt=next(t for t in seq.get_tracks() if isinstance(t,u.MovieSceneMaterialParameterCollectionTrack))
        return animate_clock(seq,mt.get_sections()[0],file,record)
    seq=u.AssetToolsHelpers.get_asset_tools().create_asset(name,dest,u.LevelSequence,u.LevelSequenceFactoryNew())
    seq.set_display_rate(u.FrameRate(60,1))
    seq.set_playback_start(0)
    seq.set_playback_end(142)
    def spawn(cls,label):
        binding=seq.add_spawnable_from_class(cls.static_class())
        obj=binding.get_object_template()
        if not obj:raise RuntimeError('No spawn template '+label)
        binding.set_display_name(label)
        track=binding.add_track(u.MovieSceneSpawnTrack)
        if track:
            section=track.add_section()
            section.set_range(0,142)
            for channel in section.get_all_channels():
                if hasattr(channel,'set_default'):channel.set_default(True)
        return binding,obj
    sk=E.load_asset(record['guard']['asset'])
    action=E.load_asset(record['animations']['Whirlwind']['asset'])
    if record['whirlwind_fx'].get('translation_baked'):
        # The autonomous cinematic has no movement component to consume root motion.
        # Keep the game action extractable; retain displacement on the take's root.
        take_path=dest+'/A_PG_Whirlwind_Take'
        take=E.load_asset(take_path) if E.does_asset_exist(take_path) else E.duplicate_asset(action.get_path_name(),take_path)
        finish_take(take)
        action=take
        record['whirlwind_fx']['take_animation']=action.get_path_name()
    fx=E.load_asset(record['whirlwind_fx']['mesh'])
    actor,model=spawn(u.SkeletalMeshActor,'Priestess Guard')
    skeletal=model.get_editor_property('skeletal_mesh_component')
    skeletal.set_skeletal_mesh_asset(sk)
    tr=actor.add_track(u.MovieSceneSkeletalAnimationTrack)
    part=tr.add_section();part.set_range(0,142)
    prm=part.get_editor_property('params')
    prm.set_editor_property('animation',action)
    part.set_editor_property('params',prm)
    wave,holder=spawn(u.StaticMeshActor,'Blade Wake')
    comp=holder.get_editor_property('static_mesh_component')
    comp.set_mobility(u.ComponentMobility.MOVABLE)
    comp.set_static_mesh(fx)
    comp.set_cast_shadow(False)
    comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    # Use a private clock for the standalone review only. A placed guard's
    # material has no collection dependency and uses per-instance time.
    from wake_ue import save_fx
    path=dest+'/MPC_PG_WhirlwindTake'
    if E.does_asset_exist(path):
        clock=E.load_asset(path)
    else:
        clock=u.AssetToolsHelpers.get_asset_tools().create_asset('MPC_PG_WhirlwindTake',dest,u.MaterialParameterCollection,u.MaterialParameterCollectionFactoryNew())
        param=u.CollectionScalarParameter()
        param.set_editor_property('parameter_name','PG_WindFrame')
        param.set_editor_property('default_value',0.)
        clock.set_editor_property('scalar_parameters',[param])
        if not E.save_loaded_asset(clock,False):raise RuntimeError(path)
    folder=receipt.parents[1]/'SourceAssets'/'Characters'/receipt.parent.name/receipt.name
    mat=save_fx(folder,base,record,clock)
    comp.set_material(0,mat)
    mt=seq.add_track(u.MovieSceneMaterialParameterCollectionTrack)
    mt.set_editor_property('mpc',clock)
    section=mt.add_section();section.set_range(0,142)
    animate_clock(seq,section,file,record)

def animate_clock(seq,section,file,record):
    E=u.EditorAssetLibrary
    seq.modify()
    section.modify()
    rate=seq.get_tick_resolution()
    # Key the baked clock exactly at the action samples, never ease absolute time.
    for f in range(142):
        tick=round(f*rate.numerator/(60*rate.denominator))
        section.add_scalar_parameter_key('PG_WindFrame',u.FrameNumber(tick),float(f))
    windows=record['attacks']['Whirlwind']['windows']
    E.set_metadata_tag(seq,'BladeWindow',','.join(str(a['start'])+'-'+str(a['end']) for a in windows)+' | 60 Hz | motion and FX only')
    if not E.save_loaded_asset(seq,False):raise RuntimeError('Saving Whirlwind take')
    record['whirlwind_fx']['sequence']=seq.get_path_name()
    record['whirlwind_fx']['take_clock_samples']=142
    file.write_text(json.dumps(record,indent=2),encoding='utf8')
    print('PG_HB Saved take',seq.get_path_name(),flush=True)
