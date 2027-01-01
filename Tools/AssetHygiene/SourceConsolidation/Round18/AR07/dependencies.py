from ar07 import *
def dependencies():
 sights=W/'LegendaryIronSightAudit_20261225'
 return {C/'Monsters/UnknownHumanoidPresentation.cpp',C/'WorldGeneration/VillageSmartTurret.cpp',T/'Weapons/PrismUniform_20261223/prism_solver_lib.py',T/'Weapons/PrismUniform_20261223/upgrade_groups_ab_prism_ue.py',W/'PrismUniform_20261223/prism_uniform_20261223_receipt.json',B.parent/'Super90_MW22_20261222/Grips/A_Super90_MW22_grip_prism.uasset',*(D/'M4Infima/Original/Blender_Source_Files_FreeFpsTemplate/Rigs').glob('*/*.blend'),W/'DesertEagleArt20261216/V9_Retarget_Base_A/Target.json',D/'TacticalVerticalForegrip20260919/Integration/ASH12/Export/SM_TacticalVerticalForegrip.fbx',D/'BareSkinV10_20261226/Foundation/Corrections/Rose.json',D/'BareSkinV10_20261226/Foundation/Corrections/active.json',sights/'Master/LegendaryIronSights_Master.blend',sights/'cnc_irons_manifest.json',sights/'ue_import_receipt.json',*(sights/'FBX').glob('*ASH12*.fbx'),*(B.parent/'LegendaryIronSights_20261225/Meshes').glob('*ASH12*.uasset')}
if __name__=='__main__':
 s=json.loads((Q/'scope.json').read_text('utf8'))
 extra=dependencies()
 assert all(p.is_file() and p.resolve()==p for p in extra)
 write('more.json',sorted(extra))
 assert not (A/'StorageLayout'/Q.parent.name/'AR07/scope-start.json').exists()
 for k in ('extras','protected'):s[k]=sorted(set(s[k])|set(map(str,extra)))
 write('scope.json',s)
 print(len(extra))
