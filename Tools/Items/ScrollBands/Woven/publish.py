"""Add new icons and refresh just the three visual fields on scroll catalog entries."""
from pathlib import Path
import json, os, re, sys
from datetime import datetime

project=Path(__file__).resolve().parents[4]
art=Path(sys.argv[1])
version='20261212-Woven'
src=art/'SourceAssets/Items/MagicScroll'/version
batch=art/'MagicScroll'/version
data=project/'Content/ColdSteelData'
catalog=data/'items.json'
receipt=json.loads((batch/'import.json').read_text(encoding='utf8'))
out=data/'Icons/WovenScroll'
prefix='/Game/Items/MagicScroll/Woven/'
mesh=prefix+'SM_WovenScroll.SM_WovenScroll'
if mesh not in receipt['saved']:
    raise RuntimeError('New item mesh was not published')
settings=json.loads((Path(__file__).resolve().parents[1]/'bands.json').read_text(encoding='utf8'))
for name in settings:
    if prefix+'MI_'+name+'.MI_'+name not in receipt['saved']:
        raise RuntimeError('Missing material import for '+name)
raw=catalog.read_bytes()
text=raw.decode('utf-8-sig')
rows=json.loads(text)
eol='\r\n' if '\r\n' in text else '\n'
which={key:'EnchantBlue' for key in rows if key.startswith('enchant_scroll_')}
which.update(mod_blueprint_special='DesignGold',mod_blueprint_legendary='DesignRed',
             siege_blueprint_insulated_oil_pack='DesignRed')
patches=[]
originals={}
for key,kind in which.items():
    row=rows[key]
    file=settings[kind]['icon']+'.png'
    icon='Icons/WovenScroll/'+file
    desired=dict(icon=icon,ue_icon=icon,world_mesh=mesh)
    if any(row.get(k) not in ('Icons/'+file,icon) for k in ('icon','ue_icon')):
        raise RuntimeError('Unexpected author icon: '+key)
    if row.get('world_mesh') not in (None,mesh,'/Game/Items/MagicScroll/magic_scroll/SM_magic_scroll.SM_magic_scroll'):
        raise RuntimeError('Unexpected author mesh: '+key)
    originals[key]={k:row.get(k) for k in desired}
    index=re.search(r'(?m)^  "'+re.escape(key)+r'"\s*:\s*(?=\{)',text).end()
    obj,n=json.JSONDecoder().raw_decode(text[index:])
    block=text[index:index+n]
    for k,v in desired.items():
        if k in obj:
            block=re.sub(r'("'+k+r'"\s*:\s*)"[^"]+"',lambda m:m.group(1)+json.dumps(v),block,count=1)
        else:
            block=block[:1]+eol+'    "'+k+'": '+json.dumps(v)+','+block[1:]
    patches.append((index,index+n,block))
for i,j,block in sorted(patches,reverse=True):
    text=text[:i]+block+text[j:]
snapshot=batch/'Before'/datetime.now().strftime('%Y%m%d-%H%M%S-%f')
snapshot.mkdir(parents=True)
(snapshot/'visual_fields.json').write_text(json.dumps(originals,indent=2),encoding='utf8')
out.mkdir(exist_ok=True)
for spec in settings.values():
    name=spec['icon']+'.png'
    file=out/name
    picture=(src/'Icons'/name).read_bytes()
    if file.exists():
        if file.read_bytes()!=picture:
            raise RuntimeError('Existing image in new destination: '+name)
    else:
        with file.open('xb') as fp:
            fp.write(picture)
updated=text.encode('utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'utf8')
if updated!=raw:
    temp=data/('items.'+snapshot.name+'.tmp')
    temp.write_bytes(updated)
    if catalog.read_bytes()!=raw:
        raise RuntimeError('Parallel catalog update. Re-apply the scoped change to the latest file.')
    os.replace(temp,catalog)
metadata={'previous_fields':str(snapshot/'visual_fields.json'),'mesh':mesh,'variants':which,
    'icons':[str(out/(v['icon']+'.png')) for v in settings.values()],'runtime_tested':False}
(batch/'catalog.json').write_text(json.dumps(metadata,indent=2),encoding='utf8')
print('Updated',len(which),'scroll entries. Original meshes and icons remain in place.')
