"""Independent source capture for the new game assets. Keep full native hand morph channels."""
import os,sys,json
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path[:0]=[str(here),str(here.parents[2]/'Build')]
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__,writes=False)
from paths import out
import unreal as u
dest=out('LiveHands')
base='/Game/Weapons/G18/X13_R2_20261218/'
refs={s:base+s+'/SK_G18_Manny' for s in ('Single','Left')}
for side in ('r','l'):
    refs['Dual_'+side]=base+'Dual/'+side+'/SK_Dual_G18_'+side
    refs['MW19_'+side]='/Game/Weapons/DualAkimboMW19_20261220/G18/'+side+'/SK_Dual_G18_'+side
receipt={}
for key,p in refs.items():
    asset=u.load_asset(p)
    if not asset:raise RuntimeError(p)
    dst=dest/(key+'.fbx')
    if dst.exists():raise FileExistsError(dst)
    export=u.AssetExportTask()
    opts=u.FbxExportOption()
    opts.ascii=False;opts.collision=False;opts.export_morph_targets=True;opts.level_of_detail=False
    export.object=asset;export.filename=str(dst);export.options=opts
    export.automated=True;export.prompt=False;export.replace_identical=False
    receipt[key]=dict(pkg=p,slots=[str(m.material_slot_name) for m in asset.materials],
        skeleton=asset.get_editor_property('skeleton').get_path_name(),
        ticket=os.environ['FPSGAME_QUEUE_BATCH'],morphs=len(asset.get_all_morph_target_names()))
    if not u.Exporter.run_asset_export_task(export):raise RuntimeError('No export '+p)
    (dest/'donors.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
