"""Publish the handoff documents and a portable, explicit-member art archive."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from layouts import specs
import json, shutil,zipfile
t=Path(__file__).resolve().parent
base=t.parents[2]; job=t.parent.name+'/'+t.name
prod=Path('F:/FPSGAMEData/ArtProduction')/job
rev=Path('F:/FPSGAMEData/ArtReviews')/job
w=base/'Work'/job
rows=json.loads((rev/'results.json').read_bytes())
checks=json.loads((w/'Final_bvh.json').read_bytes())
limits={s[0]:s[3] for s in specs}
limits['QBZ191']=.24
for k,row in rows.items():
 b=checks[k]
 row['contactInsideSeat']=b['crossings']>0 and b['interval'][1]<=limits[row['profile']]
print('seat contacts / loaded / no stray rings / rows',*[sum(r[a] for r in rows.values()) for a in ['contactInsideSeat','loaded','separate']],len(rows))
payload=json.dumps(rows,ensure_ascii=False,indent=2)
(rev/'fit_summary.json').write_text(payload,encoding='utf-8')
(rev/'index.html').write_text((t/'gallery.html').read_text('utf-8-sig').replace('__DATA__',payload),encoding='utf-8')
fontpath=base/'Content/UI/GunsmithWorkbench/Fonts/NotoSansSC-Medium.otf'
def f(n):return ImageFont.truetype(str(fontpath),n)
factory=[k for k in rows if k.endswith('__factory')]
canvas=Image.new('RGB',(1660,142+7*308),'#101419')
d=ImageDraw.Draw(canvas)
d.rectangle((24,24,31,90),fill='#edaa61')
d.text((53,14),'骨架枪托   /   整枪比例',font=f(39),fill='#e6eaf0')
d.text((55,70),'UE 背包摄影棚   ·   原厂枪身   ·   各枪独立取景，画面比例尺不同',font=f(20),fill='#abb7c5')
d.text((1630,41),'13 款升级     +     1 款对照',anchor='rm',font=f(24),fill='#efb77d')
for i,k in enumerate(factory):
 row=rows[k];x=24+814*(i%2);y=118+(i//2)*308
 d.rectangle((x,y,x+797,y+292),fill='#242c35')
 d.text((x+15,y+5),row['title'].split('/')[0].strip(),font=f(23),fill='white')
 d.text((x+779,y+22),('R2   ·   参照' if row['profile']=='QBZ191' else 'R3   /   '+row['profile']),font=f(18),anchor='rm',fill='#f5bc82')
 raw=Image.open(rev/'Views'/(k+'.png')).convert('RGBA')
 im=raw.crop(raw.getbbox())
 im.thumbnail((750,229),Image.Resampling.LANCZOS)
 d.rectangle((x,y+44,x+797,y+292),fill='#727c86')
 canvas.paste(im,(x+(798-im.width)//2,y+44+(249-im.height)//2),im)
canvas.save(rev/'Overview.jpg',quality=95,subsampling=0)
def keep(src,dst):
 dst.parent.mkdir(parents=True,exist_ok=True)
 if not dst.exists():shutil.copy2(src,dst)
for sub in ['Source','Config']:
 for src in (w/'Before'/sub).rglob('*'):
  if src.is_file():keep(src,prod/'Before'/src.relative_to(w/'Before'))
for src in [w/'frames.json',w/'Donors/donors.json']:keep(src,prod/'Inputs'/src.name)
for filename in 'Final_bvh.json Final_contact.json bind.log published.log finish.log 06_import.log Final.log FinalHighlights.log Final_bvh.log gallery.log'.split():
 keep(w/filename,prod/'Receipts'/filename)
for filename in ('results.json','fit_summary.json'):shutil.copy2(rev/filename,prod/'Receipts'/filename)
shutil.copy2(base/'SourceAssets'/job/'README.md',prod/'README.md')
out=prod/'Skeleton_R3_Art.zip'
with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=2) as z:
 for p in [prod/n for n in ['SK_Frame_R3.blend','SK_Frame_R3_Variants.blend','SM_SK_Frame_R3.fbx','profiles.json','Inputs/uv_audit.json','geometry.json','README.md']]+sorted(prod.glob('Exports/*/*.fbx'))+sorted(prod.glob('PBR/*.png')):
  z.write(p,p.relative_to(prod).as_posix())
 for p in [rev/n for n in ['index.html','Hero.png','Game.png','Inlay.png','Heel.png','Card.png','Side.png','Overview.jpg','results.json','fit_summary.json']]+sorted((rev/'Views').glob('*.jpg'))+sorted((rev/'Views').glob('*.png')):
  z.write(p,'Review/'+p.relative_to(rev).as_posix())
print(out,out.stat().st_size)
