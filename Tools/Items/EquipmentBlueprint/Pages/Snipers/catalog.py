"""Game collection and five-piece illustrated folio puzzle. Publish only this batch's changes."""
from pathlib import Path
from datetime import datetime
import sys, json, copy, os
sys.dont_write_bytecode=True
project=Path(__file__).resolve().parents[5]
sys.path.insert(0,str(project/'Tools/GunWorkbench'))
from assembly_recipe_policy import apply_folio_costs, FOLIO_PRODUCTS

art=Path(sys.argv[1])
source=art/'SourceAssets/Items/EquipmentBlueprint/20261215-Snipers'
batch=art/'EquipmentBlueprint/20261215-Snipers'
source.mkdir(parents=True,exist_ok=True)
batch.mkdir(parents=True,exist_ok=True)
data=project/'Content/ColdSteelData'
catalog=data/'items.json'
workbench=data/'gun-assembly.json'
original={p:p.read_bytes() for p in (catalog,workbench)}
items=json.loads(original[catalog])
assembly=json.loads(original[workbench])['recipes']
by_id={r['id']:r for r in assembly}
template=by_id['assemble_svch']
card_id='craft_plan_assemble_m24'
plan=dict(items['craft_plan_assemble_svch'])
plan.update(id=card_id,name='制作图纸·M24',craft_recipe='assemble_m24',craft_output='ue_m24',
            craft_icon=items['ue_m24']['ue_icon'],craft_plate=119,
            desc='灰白绳封装的M24制作图纸。在背包中右键使用，消耗一卷，将M24记入图册并解锁枪械装配台的对应配方。已学会的图纸可在任意商店出售。')
if any(v.get('craft_plate')==119 and k!=card_id for k,v in items.items()):
    raise RuntimeError('Last atlas cell already assigned')
if card_id in items and items[card_id]!=plan: raise RuntimeError('Different plan already published')
# Keep the camera, snap rules and scoring of this workshop. The draggable objects
# are ornamental tiles belonging to a printed puzzle, not mechanical components.
mount='/Game/Items/EquipmentBlueprint/Pages/Snipers/'
new={k:template[k] for k in ['camera','look_at','position_tolerance_cm','angle_tolerance_deg','calibration_seconds']}
new.update(id='assemble_m24',output='ue_m24',metal_count=20,
           inputs=[dict(item='search_assembly_component_box',count=2),dict(item='search_precision_mechanism',count=1)],
           body_mesh=mount+'SM_ProofFrame',body_position=[82,0,96],parts=[])
for n,(x,y,angle) in enumerate([(55,-25,15),(109,13,-20),(55,25,-15),(109,-13,20),(55,0,-10)],1):
    new['parts'].append(dict(id='print_'+str(n),name='图稿印片 · '+'一二三四五'[n-1],
        mesh=mount+'SM_ProofTile'+str(n),target=[82,(n-3)*12,97.1],
        loose=[x,y,95.85],extent=[10.8,5.93,.46],angle=angle,radius=5))
if 'assemble_m24' in by_id and by_id['assemble_m24']!=new: raise RuntimeError('Conflicting M24 recipe')
if any(r['output']=='ue_m24' and r['id']!='assemble_m24' for r in assembly): raise RuntimeError('Duplicate M24 output')
changes={}
for ident in ['assemble_svd','assemble_svch']:
    row=copy.deepcopy(by_id[ident])
    apply_folio_costs(row)
    changes[ident]=row
changes[new['id']]=new
write=lambda p,x:p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf8')
payload=dict(recipes=list(changes.values()),plan=plan)
if '--publish' not in sys.argv:
    write(source/'prepared.json',payload)
    write(source/'plans.json',{k:v for k,v in {**items,card_id:plan}.items() if k.startswith('craft_plan_')})
    print('Prepared directory entry, folio artwork inputs and 5 puzzle tiles.')
    sys.exit(0)

if json.loads((source/'prepared.json').read_text(encoding='utf8'))!=payload:
    raise RuntimeError('The inputs have changed since pagination')
if not (batch/'import.json').is_file(): raise RuntimeError('Publish the visual packages first')
stamp=datetime.now().strftime('%Y%m%d-%H%M%S-%f')
def indent(obj,margin,eol):
    return (eol+' '*margin).join(json.dumps(obj,indent=2,ensure_ascii=False).splitlines())
# Patch decoded object boundaries only; retain the old refund lists and original formatting elsewhere.
text=original[workbench].decode('utf8')
for ident in ['assemble_svd','assemble_svch']:
    if by_id[ident]==changes[ident]: continue
    marker='"id": "'+ident+'"'
    if text.count(marker)!=1:raise RuntimeError('Could not select '+ident)
    start=text.rfind('\n    {',0,text.index(marker))+5
    old,end=json.JSONDecoder().raw_decode(text,start)
    if old!=by_id[ident]: raise RuntimeError('Wrong catalog boundary')
    block=text[start:end]
    eol='\r\n' if '\r\n' in block else '\n'
    changed=block.replace('"inputs": '+indent(old['inputs'],6,eol),'"inputs": '+indent(changes[ident]['inputs'],6,eol),1)
    if json.loads(changed)!=changes[ident]: raise RuntimeError('Unrecognized input format')
    text=text[:start]+changed+text[end:]
if 'assemble_m24' not in by_id:
    start=text.rfind('\n    {',0,text.index('"id": "assemble_svch"'))+5
    ref,end=json.JSONDecoder().raw_decode(text,start)
    if ref['id']!='assemble_svch':raise RuntimeError('Missing sibling recipe')
    text=text[:end]+',\r\n    '+indent(new,4,'\r\n')+text[end:]
itemtext=original[catalog].decode('utf8')
if card_id not in items:
    marker='  "equipment_blueprint_book": {'
    if itemtext.count(marker)!=1:raise RuntimeError('Catalog insertion anchor unavailable')
    pos=itemtext.index(marker)
    itemtext=itemtext[:pos]+'  "'+card_id+'": '+indent(plan,2,'\r\n')+',\r\n'+itemtext[pos:]
updated={workbench:text.encode('utf8'),catalog:itemtext.encode('utf8')}
for p,old in original.items():
    if p.read_bytes()!=old:raise RuntimeError('Concurrent edit '+str(p))
    (batch/(p.stem+'-before-'+stamp+'.json')).write_bytes(old)
for p,content in updated.items():
    if content==original[p]: continue
    temp=p.with_name(p.stem+'.'+stamp+'.tmp')
    temp.write_bytes(content)
    if p.read_bytes()!=original[p]: raise RuntimeError('Concurrent edit; retained '+str(p))
    os.replace(temp,p)
write(batch/'catalog.json',dict(stamp=stamp,recipe_ids=list(changes),plan=card_id,plate=119,game_tested=False))
print('Published SVD / SVCh / M24 costs and '+card_id,stamp)
