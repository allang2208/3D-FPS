"""Record the current, inspected Blender files; no engine publication."""
from pathlib import Path
import shutil,json,hashlib,zipfile
from PIL import Image
tool=Path(__file__).resolve().parent
root=tool.parents[1];name=tool.name
wk=root/'Work'/name
src=root/'SourceAssets'/name
art=Path('F:/FPSGAMEData/ArtProduction')/name
rev=Path('F:/FPSGAMEData/ArtReviews')/name
for n in ('readback.json','uv_stats.json','uv_audit.json'):
 shutil.copy2(wk/n,art/n)
shutil.copyfile(tool/'index.html',rev/'index.html')
shutil.copyfile(art/'Inputs/Reference.png',rev/'Reference.png')
data=json.loads((art/'readback.json').read_text(encoding='utf-8'))
uv=json.loads((art/'uv_audit.json').read_text(encoding='utf8'))
uv['pre_split_object_count']=uv.pop('objects_count')
uv['pre_split_objects']=uv.pop('objects')
uv['pre_split_groups']=uv.pop('groups')
uv['final_mesh_count']=data[0]['mesh_count']
uv['final_groups']={r['asset']:r['mesh_count'] for r in data[1:]}
(art/'uv_audit.json').write_text(json.dumps(uv,indent=2,ensure_ascii=False),encoding='utf-8')
assert len(data)==24 and data[0]['packed']==15 and not data[0]['external_libraries']
assert sum(r['mesh_count'] for r in data[1:])==data[0]['mesh_count']==40
assert all(not r['missing'] for r in data)
assert all(r['closed'] and r['winding'] for r in uv['pre_split_objects'].values())
manifest={}
screens=sorted((rev/'Viewport').glob('*.png'))
assert len(screens)==8
for file in screens:
 with Image.open(file) as im:assert im.size==(1920,1080)
for folder in ['Blend','Parts','PBR']:
 for file in sorted((art/folder).iterdir()):
  if file.is_file() and file.suffix in ['.blend','.png','.json']:manifest[file.relative_to(art).as_posix()]=dict(bytes=file.stat().st_size,sha256=hashlib.sha256(file.read_bytes()).hexdigest())
assert len(manifest)==55
record=dict(task=name,source='QBZ191_RearGripSections_Editable.blend',stage='Blender',includes_magazine=False,uv_sets=3,texture_count=30,meshes=40,triangles=data[0]['triangles'],
              files=manifest,views=[s.name for s in screens],changed_meshes=['13.1','13.2'],rendered_examples=['Blade.png','Obverse.png','Crest.png','Mix.png','Alternative.png'])
for at in (art,):
 (at/'release.json').write_text(json.dumps(record,indent=2),encoding='utf8')
with zipfile.ZipFile(art/'QBZ191_Argent_R3_1_Blender.zip','w',compression=zipfile.ZIP_STORED,allowZip64=True) as z:
 for k in list(manifest)+['assembly.json','uv_audit.json','readback.json','release.json','README.md']:z.write(art/k,name+'/'+k)
 for file in [rev/'BeforeAfter.png',rev/'ThreeViews.png',rev/'Split.png',rev/'UV.png',rev/'Blade.png',rev/'Obverse.png',rev/'Crest.png',rev/'Node.png',rev/'Hero.png',rev/'Focus.png',rev/'Under.png']+screens:
  z.write(file,name+'/Review/'+file.name)
print('RELEASE',len(manifest),len(screens),(art/'QBZ191_Argent_R3_1_Blender.zip').stat().st_size)
