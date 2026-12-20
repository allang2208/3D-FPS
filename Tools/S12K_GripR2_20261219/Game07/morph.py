import os,unreal as u
from pathlib import Path
O=Path(os.environ['S12K_WORK'])
mesh=u.load_asset('/Game/Weapons/Saiga12K/Detail20261018/SK_Saiga12K_Manny')
task=u.AssetExportTask()
task.object=mesh;task.automated=True;task.replace_identical=True;task.prompt=False
task.filename=str(O/'V9.fbx')
f=u.FbxExportOption();f.level_of_detail=False;f.export_morph_targets=True;f.collision=False;f.ascii=False;f.vertex_color=False
f.export_source_mesh=True;task.options=f
print('V7_EXPORT',u.Exporter.run_asset_export_task(task),task.errors)
