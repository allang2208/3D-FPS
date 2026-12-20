# Load only the isolated copies; the tool refuses to run in the project.
from pathlib import Path
import unreal as u
import hashlib,json,os
batch=Path(os.environ['FRAME_BATCH'])
host=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
if host!=(batch/'Frame').resolve():raise RuntimeError('Unexpected production host')
jobs=json.loads((batch/'jobs.json').read_text())
records=json.loads((batch/'records.json').read_text())
E=u.EditorAssetLibrary
S=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
def frame(tag,inputfile):
    target=jobs[tag];p=batch/'Release'/(tag+'.json')
    sig=hashlib.sha256((host/inputfile).read_bytes()).hexdigest()
    if p.is_file() and json.loads(p.read_text())['source']==sig:return
    sk=u.load_asset(target);trim=u.load_asset(jobs['trim'])
    if not sk or not trim:raise RuntimeError('Source resolution '+tag)
    before=records[tag]
    if E.get_metadata_tag(sk,'M16DirectFrame'):raise RuntimeError('Use a fresh copy of '+tag)
    count=u.M16SeatTool.fit_frame(sk,trim)
    if count<=0:raise RuntimeError('Cannot transfer edits '+str(count))
    if tag=='SK2' and not S.regenerate_lod(sk,before['lods'],True,False):raise RuntimeError('Frame reductions')
    slots=[str(o.material_slot_name) for o in sk.materials]
    morphs=[o.get_name() for o in sk.get_editor_property('morph_targets')]
    if set(before['morphs'])!=set(morphs):raise RuntimeError('Preserve arm corrective shapes '+tag+' '+str(len(morphs)))
    if slots!=before['slots']+(['M_M16_Seat'] if tag=='SK0' else []):raise RuntimeError('Material remap')
    if sk.skeleton.get_path_name()!=before['skeleton'] or S.get_lod_count(sk)!=before['lods']:raise RuntimeError('Original skeletal setup required')
    E.set_metadata_tag(sk,'M16DirectFrame',sig)
    if not E.save_loaded_asset(sk,False):raise RuntimeError('Save '+tag)
    row=dict(package=target,source=sig,slots=slots,lods=S.get_lod_count(sk),skeleton=before['skeleton'],morphs=morphs,edited=count)
    p.write_text(json.dumps(row,indent=2))
    u.log('M16_FRAME_SAVED '+tag+' '+str(count)+' '+str(len(morphs)))
frame('SK2','lower.src')
frame('SK0','rail.src')
