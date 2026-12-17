"""Store this version without touching earlier accepted R3/Solar inputs."""
from pathlib import Path
import json,shutil,sys
root=Path(__file__).resolve().parents[3]
work=root/'Work/ASH12EclipseX_Motion_20261215'
target=Path(sys.argv[1])/'Motion'
target.mkdir(exist_ok=False,parents=True)
shutil.copytree(work/'Package',target,dirs_exist_ok=True)
for obj in ('EclipseMotion.bin','motion_export.json','motion_geometry.json','pose.json','swatches.json'):
    shutil.copy2(work/obj,target/obj)
prev=work/'Previous';prev.mkdir(exist_ok=True)
shutil.copy2(root/'Content/Weapons/ASH12/EclipseX_R3/SK_ASH12_EclipseX_Manny.uasset',prev/'SK_ASH12_EclipseX_Manny.uasset')
spec=json.loads((work/'spec.json').read_text())
for item in spec['sounds']:
    item['wav_path']=str(target/item['wav_path'])
    item['source_provenance']='The Free Firearm Sound Library, CC0 1.0 / '+str(target/'Audio/source.json')
    key=item['asset_name'].removeprefix('S_ASH12_')
    item['sound_class_from']=('/Game/Weapons/M4HK416Audio/S_HK416_'+key if key.startswith('Mag') else '/Game/Weapons/AKM/Audio/S_AKM_'+key)
(work/'audio-spec.json').write_text(json.dumps(spec,indent=2))
(work/'source.json').write_text(json.dumps(dict(source=target.as_posix()),indent=2))
print(target)
