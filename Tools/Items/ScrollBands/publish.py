"""Publish only the new item definitions and affected icon paths. Keep other authors' JSON formatting."""
import json, os, sys, uuid
from pathlib import Path

project=Path(__file__).resolve().parents[3]
art=Path(sys.argv[1])
eng=art/'SourceAssets/Items/EngineeringMaterials/20261212-V2'
scroll=art/'SourceAssets/Items/MagicScroll/20261212-Bands'
batch=art/'MagicScroll/20261212-Bands'
dest=project/'Content/ColdSteelData'
catalog=dest/'items.json'
archive=batch/'Before'
archive.mkdir(parents=True,exist_ok=True)
engName='engineering_materials'
variants=json.loads(Path(__file__).with_name('bands.json').read_text(encoding='utf-8'))
siege='siege_blueprint_insulated_oil_pack'
blue=variants['EnchantBlue']['icon']+'.png'
red=variants['DesignRed']['icon']+'.png'
mesh='/Game/Items/MagicScroll/magic_scroll/SM_magic_scroll.SM_magic_scroll'
source_files=[eng/'Icons/engineering_materials.png']+[scroll/'Icons'/(v['icon']+'.png') for v in variants.values()]

def item(key,title,kind,quality,desc,unit,width,limit,model):
    icon='Icons/'+key+'.png'
    return dict(id=key,name=title,category='material',type=kind,rarity=quality,desc=desc,
                grid_w=width,grid_h=2,stack=1,stack_max=limit,maxStack=limit,
                inventory_unit=unit,icon=icon,ue_icon=icon,icon_fallback=title,world_mesh=model)

entries={engName:item(engName,'工程材料','材料','common',
    '工匠用厚蜡布包好的一份工程用料。交叉皮带压紧折口，正面的齿轮印记便于辨认。','包',2,1,
    '/Game/Items/EngineeringMaterials/SM_EngineeringMaterials.SM_EngineeringMaterials')}
for title,band,tier,rarity,color in [('特殊','DesignGold','special','mythic','金'),
                                     ('传说','DesignRed','legendary','legendary','红')]:
    key=variants[band]['icon']
    entries[key]=item(key,'改造件设计图（'+title+'）','改造件设计图',rarity,
        f'工匠用{color}色腰封捆扎的{title}改造件图纸。羊皮纸上标着齿轮与圆规，便于和附魔卷轴区分。','卷',1,9,mesh)
    entries[key]['modification_tier']=tier
    entries[key]['grade']=rarity

def install(source_copy,output,expected):
    # Stage adjacent to the destination and only replace the bytes we started with.
    tmp=output.with_name('.'+output.name+'.'+uuid.uuid4().hex+'.tmp')
    tmp.write_bytes(source_copy)
    if expected is None:
        tmp.rename(output)
    elif output.read_bytes()==expected:
        os.replace(tmp,output)
    else:
        raise RuntimeError('Concurrent modification, preserving staged copy '+str(tmp))

initial=catalog.read_bytes()
text=initial.decode('utf-8-sig')
parsed=json.loads(text)
newline='\r\n' if '\r\n' in text else '\n'
for key,value in entries.items():
    if key in parsed and value!=parsed[key]:
        raise RuntimeError('Definition already owned '+key)
old=parsed[siege]
if old['icon'] not in ('Icons/'+blue,'Icons/'+red) or old['ue_icon'] not in ('Icons/'+blue,'Icons/'+red):
    raise RuntimeError('Unrecognised original blueprint artwork')
if any(not path.is_file() for path in source_files):
    raise RuntimeError('Missing authored icon')
# The old scroll path remains the blue icon for all existing enchantments and their snapshots.
for icon in source_files:
    target=dest/'Icons'/icon.name
    data=icon.read_bytes()
    actual=target.read_bytes() if target.exists() else None
    if actual==data:
        continue
    backup=archive/target.name
    if actual is not None:
        if target.name!=blue or backup.exists():
            raise RuntimeError('Unexpected pre-existing icon '+str(target))
        with backup.open('xb') as previous:
            previous.write(actual)
    install(data,target,actual)

start=text.index('{',text.index('"'+siege+'":'))
_,length=json.JSONDecoder().raw_decode(text[start:])
block=text[start:start+length]
if not (archive/'siege.json').exists():
    (archive/'siege.json').write_bytes(block.encode('utf-8'))
block=block.replace('"Icons/'+blue+'"','"Icons/'+red+'"')
text=text[:start]+block+text[start+length:]
new_data={k:v for k,v in entries.items() if k not in parsed}
if new_data:
    # Insert at the existing material section without serializing any unrelated record.
    marker='  "magic_crystal_ore": {'
    pos=text.index(marker)
    fragment=json.dumps(new_data,indent=2,ensure_ascii=False)[2:-2].replace('\n',newline)
    text=text[:pos]+fragment+','+newline+text[pos:]
encoded=text.encode('utf-8-sig' if initial.startswith(b'\xef\xbb\xbf') else 'utf-8')
if encoded!=initial:
    install(encoded,catalog,initial)
receipt=dict(catalog='ColdSteelData/items.json',definitions=entries,icons=[p.name for p in source_files],
             siege_icon='Icons/'+red,blue_enchantments=[k for k in parsed if k.startswith('enchant_scroll_')],
             runtime_tested=False)
(batch/'catalog.json').write_text(json.dumps(receipt,indent=2,ensure_ascii=False),encoding='utf-8')
print('Published',list(entries),len(receipt['blue_enchantments']),'enchantments and siege icon',batch/'catalog.json')
