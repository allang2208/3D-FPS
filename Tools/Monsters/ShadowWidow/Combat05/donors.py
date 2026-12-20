import os,json,unreal as u
from pathlib import Path
h=Path(os.environ['SW_HOST']);r=Path(os.environ['SW_DIR'])
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=(h/'Host').resolve():raise RuntimeError('Isolated host required')
for k in ['FireMagic20260921/S_MeteorBurn','FireMagic20260921/S_FireMagicCast','Fireball/ImpactRealistic20260914/S_FireballImpactLayered','FireMagic20260921/S_MeteorLand']:
 job=u.AssetExportTask();job.object=u.load_asset('/Game/Skills/'+k)
 job.filename=str(r/'Original'/(k.split('/')[-1]+'.wav'))
 job.automated=True;job.prompt=False;job.replace_identical=True
 if not u.Exporter.run_asset_export_task(job):raise RuntimeError(str(job.errors))
 u.log_warning('WIDOW_DONOR '+job.filename)
