"""Commit just the edited Eclipse model. No reload clips, factory assets or shared materials are saved."""
from pathlib import Path
import os,shutil,hashlib,json,unreal as u
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
run=root/'Work/ASH12EclipseX_Fit_20261215'
sk_path='/Game/Weapons/ASH12/EclipseX_R3/SK_ASH12_EclipseX_Manny'
packet=run/'EclipseFit.bin'
digest=hashlib.sha256(packet.read_bytes()).hexdigest()
E=u.EditorAssetLibrary
def execute():
    if not os.environ.get('EX_FIT_COMMANDLET'):
        level=u.get_editor_subsystem(u.LevelEditorSubsystem)
        if level and level.is_in_play_in_editor():raise RuntimeError('PIE_ACTIVE_NO_WRITE')
    if any(p.get_path_name()==sk_path for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()):
        raise RuntimeError('Unsaved changes on Eclipse model')
    src=root/'Content'/(sk_path[6:]+'.uasset')
    backup=run/'Previous'/src.name
    backup.parent.mkdir(parents=True,exist_ok=True)
    if not backup.exists():shutil.copy2(src,backup)
    sk=u.load_asset(sk_path)
    if not sk:raise RuntimeError('Existing Eclipse mesh required')
    S=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
    # A session started before the module rebuild uses its old fixed intermediate.
    # Restore that exact input even if the editor returns a build error.
    motion=root/'Work/ASH12EclipseX_Motion_20261215/EclipseMotion.bin'
    stash=run/'Previous'/'MotionPacket.bin'
    compat=not os.environ.get('EX_FIT_COMMANDLET')
    if compat:
        import tempfile
        if not stash.exists():shutil.copy2(motion,stash)
        elif stash.read_bytes()!=motion.read_bytes():raise RuntimeError('Motion input changed during fit work')
        with tempfile.NamedTemporaryFile(dir=motion.parent,delete=False) as temp:
            temp.write(packet.read_bytes())
        os.replace(temp.name,motion)
    try:
        if not u.ASH12EclipseAssetTools.populate_eclipse_mesh(sk):raise RuntimeError('Could not apply the fit artwork')
    finally:
        if compat and motion.read_bytes()==packet.read_bytes():
            with tempfile.NamedTemporaryFile(dir=motion.parent,delete=False) as temp:
                temp.write(stash.read_bytes())
            os.replace(temp.name,motion)
    # The authoring tool commits the new source and builds the dependent LODs.
    # Keep the existing native groups, reduction settings and precision settings.
    if S.get_lod_count(sk)!=4:
        if not S.regenerate_lod(sk,4,True,False):raise RuntimeError('Could not build skeletal LODs')
    E.set_metadata_tag(sk,'EclipseFit',digest)
    sk.modify()
    if not E.save_loaded_asset(sk,False):raise RuntimeError('Mesh not saved')
    receipt=dict(path=sk.get_path_name(),skeleton=sk.skeleton.get_path_name(),binary=digest,lods=S.get_lod_count(sk),
        saved=True,slots=[str(m.material_slot_name) for m in sk.materials])
    (run/'mesh.json').write_text(json.dumps(receipt,indent=2))
    u.log('ECLIPSE_X_FIT_SAVED '+json.dumps(receipt))
if not (run/'mesh.json').exists() or json.loads((run/'mesh.json').read_text())['binary']!=digest:execute()
