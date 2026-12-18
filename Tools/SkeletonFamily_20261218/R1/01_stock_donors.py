"""Read existing UE display meshes without changing them."""
import unreal as u,json
from pathlib import Path
t=Path(__file__).resolve().parent
work=t.parents[2]/'Work'/t.parent.name/t.name/'Donors'
work.mkdir(parents=True,exist_ok=True)
rows={
 'ue_m4a1':'ReferenceStock5080/SM_SkeletonStock',
 'ue_akm':'ReferenceStock5080/AKM/SM_SkeletonStock',
 'red':'AKMIronSturgeon/R23/Stocks/SM_AKM_RR_SkeletonStock',
 'ue_qbz191':'QBZ191/Skeleton20261218/SM_QBZ191_Skeleton_R2',
 'ue_m16a2':'M16A2/UniversalAttachments20260920/Meshes/SM_M16_skeleton',
 'ue_a762':'A762/Accessories05/Meshes/SM_A762_skeleton',
 'ue_svd':'SVDDragunov20260922/StockAdapter20260923/Meshes/SM_SVD_skeleton',
 'ue_svch':'SkeletonSniperStock20261031/Meshes/SM_SniperSkeleton_SVCH',
 'ue_m249':'M249/CommonParts20261108/Meshes/SM_M249_skeleton',
 'ue_pkm_lowpoly':'PKMLowpoly20260922/Accessories14/Meshes/SM_PKM_skeleton',
 'ue_lmg201':'LMG201/Accessories22/Meshes/SM_LMG201_skeleton',
 'ue_hk416':'HK416/CommonAttachments20260930/Meshes/SM_HK416_skeleton',
 'ue_super90':'Super90/CommonStocks20261013/Meshes/SM_Super90_skeleton',
 'ue_m870':'M870/CommonFurniture20261016/Meshes/SM_M870_skeleton',
 'ue_saiga12k':'Saiga12K/Detail20261018/Attachments/SM_Saiga12K_skeleton'}
data={}
for k,p in rows.items():
 obj=u.load_asset('/Game/Weapons/'+p)
 if not obj:raise RuntimeError(p)
 f=work/(k+'.fbx')
 task=u.AssetExportTask();task.object=obj;task.filename=str(f)
 task.automated=True;task.prompt=False;task.replace_identical=True
 opt=u.FbxExportOption();opt.set_editor_property('level_of_detail',False);opt.set_editor_property('collision',False)
 task.options=opt
 if not u.Exporter.run_asset_export_task(task):raise RuntimeError('Failed to read '+p)
 data[k]=dict(path=obj.get_path_name(),slots=[(str(m.material_slot_name),m.material_interface.get_path_name() if m.material_interface else None) for m in obj.static_materials])
 (work/'donors.json').write_text(json.dumps(data,indent=2))
 u.log('SOURCE '+k)
