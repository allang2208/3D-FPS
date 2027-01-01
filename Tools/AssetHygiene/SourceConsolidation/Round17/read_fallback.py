"""One distinct engine fallback used by LongGunAudio. Do not replace the identically named currently selected gunshot."""
from pathlib import Path
import sys,json,hashlib
import unreal as u
project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
sys.path.insert(0,str(project/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__,writes=False)
folder=project/'Work/RifleCloseout-20261231-2105/AKM/Capture'
path='/Game/Weapons/AKM/Audio/S_AKM_Fire'
obj=u.load_asset(path)
if not obj or obj.get_path_name().split('.')[0]!=path:raise RuntimeError(path)
p=folder/'S_AKM_Fire_Fallback.wav'
if p.exists():raise RuntimeError(p)
t=u.AssetExportTask()
t.exporter=u.SoundExporterWAV();t.automated=True;t.prompt=False;t.replace_identical=False;t.object=obj;t.filename=str(p)
if not u.Exporter.run_asset_export_task(t)or not p.is_file() or p.read_bytes()[:4]!=b'RIFF':raise RuntimeError(p)
def sha(q):return hashlib.sha256(q.read_bytes()).hexdigest()
item=dict(asset=path,file=p.name,sha=sha(p),package_sha=sha(project/'Content/Weapons/AKM/Audio/S_AKM_Fire.uasset'))
with (folder/'fallback.json').open('x',encoding='utf8')as f:json.dump({p.stem:item},f)
u.log('RIFLE_FALLBACK_SOURCE_OK')
