"""Inventory of the 725 keys, their operating models and their shared source artwork."""
from paths725icons import *
import hashlib
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
master=ROOT/'SourceAssets/FirearmFramedIcons20260930/muzzle_brake_framed_v2.png'
table=read(DATA/'gunsmith.json')
gun=next(r for r in table['weapons'] if r['id']=='ue_725')
back=read(ART/'Stock_R1'/'Source'/'published_ue.json')
base='/Game/Weapons/OverUnder725/SK_725_Manny'
models={'barrel_false':base,'barrel_725_short_barrel':base+'_Short','stock_false':base}
models.update({'stock_'+x:y['name'] for x,y in back['rears'].items()})
entries=[]
for group in ('barrel','stock'):
    for row in [{'id':'category','name':table['categories'][table['slots'].index(group)]}]+gun['options'][group]:
        key=group+'_'+row['id'] if row['id']!='category' else 'category_'+group
        shared=group=='stock' and row['id'] not in ('false','725_stockless','725_xuanyu')
        ico=key if shared else 'ue_725_'+key
        target=FRAMES/(ico+'.png')
        inputfile=target if shared else OUT/'FramedFirearms'/target.name
        entries.append(dict(slot=group,id=row['id'],name=row['name'],shared=shared,key=ico,
            texture='/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms/'+ico,
            png=target.relative_to(ROOT).as_posix(),hash=sha(inputfile),
            model=models.get(key,models.get(group+'_false')),source='shared' if shared else 'barrel_false' if key=='category_barrel' else key))
write(OUT/'mapping.json',dict(master=master.relative_to(ROOT).as_posix(),sha256=sha(master),
    views=entries,stockless='Closed walnut palm with neutral removal symbol on the framed version.',
    colors='AgX monochrome. Neutral silver on key light, reduced wood toe, preserved normals and roughness.',
    layer='725_FrameOnly.png',backing='725_EmptyFrame.png',sizes={'source':1024,'framed':1254}))
print(len(entries),'slot references including categories')
