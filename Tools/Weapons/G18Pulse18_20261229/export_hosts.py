"""Read-only production donors. Run exclusively through Invoke-UEPython.ps1."""
from pathlib import Path
import sys, json, os
here=Path(__file__).resolve().parent
sys.path[:0]=[str(here),str(here.parents[1]/'Build')]
from paths import out
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__,writes=False)
import unreal as u
folder=out('Reference/MW19')
routes={f'MW19_{s}':f'/Game/Weapons/DualAkimboMW19_20261220/G18/{s}/SK_Dual_G18_{s}' for s in ('r','l')}
record={}
for key,asset in routes.items():
    if (folder/(key+'.fbx')).exists():raise FileExistsError(key)
    obj=u.load_asset(asset)
    task=u.AssetExportTask()
    settings=u.FbxExportOption()
    settings.ascii=False
    settings.collision=False
    settings.export_morph_targets=True
    settings.level_of_detail=False
    task.object=obj
    task.filename=str(folder/(key+'.fbx'))
    task.options=settings
    task.automated=True
    task.prompt=False
    task.replace_identical=False
    if not u.Exporter.run_asset_export_task(task):raise RuntimeError(asset)
    record[key]=dict(source=asset,skeleton=obj.get_editor_property("skeleton").get_path_name(),
                     materials=[str(m.material_slot_name) for m in obj.materials],
                     ticket=os.environ["FPSGAME_QUEUE_BATCH"])
    (folder/'hosts.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
