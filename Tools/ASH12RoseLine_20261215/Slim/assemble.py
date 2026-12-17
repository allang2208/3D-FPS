from pathlib import Path
import hashlib,unreal as u,shutil,json,os
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
assert root==Path('F:/FPSGAMEData/ArtProduction/ASH12RoseLine_20261215/UE_R3/Host').resolve()
local=Path(__file__).resolve().parents[3]/'Work/ASH12RoseLine_Slim_20261217'
batch=root/'Work/ASH12RoseLine_Slim_20261217'
old=root/'Work/ASH12RoseLine_UE_20261215/RoseLineR3.bin'
dst='Weapons/ASH12/RoseLine_R3/SK_ASH12_RoseLine_Manny'
asset=root/('Content/'+dst+'.uasset')
assert asset.resolve().is_relative_to(root) and old.resolve().is_relative_to(root)
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
for p in [old,asset]:
 if not (batch/p.name).exists():shutil.copy2(p,batch/p.name)
digest=sha(local/'RoseLineR3.bin')
sk=u.load_asset('/Game/'+dst)
E=u.EditorAssetLibrary
S=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
if not sk or S.get_lod_count(sk)!=4:raise RuntimeError('Original model not ready')
original=[str(s.material_slot_name) for s in sk.materials]
shutil.copy2(local/'RoseLineR3.bin',old)
try:
 if not u.ASH12EclipseAssetTools.populate_eclipse_mesh(sk):raise RuntimeError('Mesh authoring failed')
 if S.get_lod_count(sk)!=4 or original!=[str(s.material_slot_name) for s in sk.materials]:raise RuntimeError('Changed material routes')
 E.set_metadata_tag(sk,'RoseLineR3',digest)
 E.set_metadata_tag(sk,'RoseLineHex',digest)
 E.set_metadata_tag(sk,'RoseLineWidth','Slim08')
 sk.modify()
 if not E.save_loaded_asset(sk,False):raise RuntimeError('Mesh not saved')
 (batch/'mesh.json').write_text(json.dumps(dict(path=sk.get_path_name(),sha=sha(asset),previous=sha(batch/asset.name),source=digest,slots=original,lods=S.get_lod_count(sk)),indent=2))
 u.log('ROSELINE_SLIM_SAVE '+digest)
finally:
 shutil.copy2(batch/old.name,old)
