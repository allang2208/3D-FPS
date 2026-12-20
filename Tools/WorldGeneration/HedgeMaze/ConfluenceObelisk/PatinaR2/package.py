"""Collect editable source and textures. No rendering or engine operations."""
from pathlib import Path
import sys,json,zipfile,hashlib
root=Path(sys.argv[1]);batch=Path(sys.argv[2]);here=Path(__file__).parent
assembly=json.loads((root/'Assembly.json').read_text())
entries=['HC_SplitHalo_Patina_R2.blend','README.md','Assembly.json','Layout.json']
entries+=['Export/'+p['mesh']+'.fbx' for p in assembly['parts'].values()]
for sheet in assembly['atlas_area_pct']:
    types=['BaseColor','AO','Roughness','Metallic','NormalGL','NormalDX','Height16','ORM']
    if sheet=='Relic':types+=['Emissive','Transmission','Opacity','Thickness']
    else:types.append('WeatherMask')
    entries+=['Textures/'+sheet+'/T_HC_'+sheet+'_'+k+'.png' for k in types]
archive=batch/'HC_SplitHalo_Blender_4K_R2.zip'
with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_STORED,allowZip64=True) as z:
    for ent in entries:z.write(root/ent,'HC_SplitHalo/'+ent)
    for name in ['form.py','erosion.py','growth.py','weather_fields.py','tuning.py','pack.py','bake.py','assemble.py','exchange.py','package.py','README.md']:
        z.write(here/name,'HC_SplitHalo/Recipe/'+name)
    for name in ['Approach.png','Aerial.png']:
        z.write(root/'Reference'/name,'HC_SplitHalo/Reference/'+name)
def stamp(path):
    with path.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
    return dict(path=path.as_posix(),sha256=digest,bytes=path.stat().st_size)
note=dict(editable=stamp(root/'HC_SplitHalo_Patina_R2.blend'),portable=stamp(root/'Export/HC_SplitHalo_Patina_R2.glb'),archive=stamp(archive),
          files=[stamp(root/e) for e in entries[1:]],assembly=assembly,backup='pending',runtime_tested=False)
(batch/'delivery.json').write_text(json.dumps(note,indent=2))
print('Blender + 4K + FBX',archive.name,archive.stat().st_size,'bytes')
