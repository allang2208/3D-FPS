"""Read-only audit of the delivered virtual item and design-folio data."""
from pathlib import Path
import collections, json, re, math, sys
from PIL import Image
P=Path(__file__).resolve().parents[4]
D=P/'Content/ColdSteelData'
Out=Path(sys.argv[1])
Out.mkdir(parents=True,exist_ok=True)
def read(stem):return json.loads((D/(stem+'.json')).read_bytes())
items=read('items');bows=read('bows')
defs={**items,**bows,**read('staffs'),**read('production_tools')};combat=read('source-combat-items')
catalog=read('tailoring-recipes')
recipes={r['output']:r for r in catalog['recipes']}
problems=[];counts=collections.Counter()
def need(ok,subject,why):
    counts['checks']+=1
    if not ok:problems.append([subject,why])
def package(path):return P/'Content'/(path.split('.')[0].removeprefix('/Game/')+'.uasset')
figures=[];invalidations=[];plates=set();all_products=set()
for fam in ['Tactical','Magic','Heavy','Marksman','Work']:
    spec=read(fam.lower()+'-designs')
    def plate(key):
        path='/Game/Items/EquipmentBlueprint/Pages/'+fam+'/T_Workshop_'+key
        need(package(path).is_file(),key,'missing page');plates.add(path)
    for g in spec['sets']+([dict(id=spec['belt'],pieces=[spec['belt']])] if spec.get('belt') else []):
        pieces=g['pieces'];is_set=len(pieces)>1
        art=('set_' if is_set else '')+g['id']
        entry=items.get('craft_plan_tailor_'+art,{})
        need(entry.get('craft_recipe')=='tailor_'+art and not entry.get('craft_deferred'),art,'missing plan')
        need(0<=entry.get('craft_plate',-1)<120,art,'invalid icon atlas index')
        if is_set:
            counts['sets']+=1
            plate(art)
            need(entry.get('craft_outputs')==pieces and entry['craft_output']==pieces[1],art,'membership')
            need([items[k]['equipSlot'] for k in pieces]==['helmet','armor','pants','gloves','boots'],art,'slot order')
        else:counts['belts']+=1
        total=collections.Counter()
        for k in pieces:
            plate(k)
            need(k not in all_products,k,'repeated member')
            all_products.add(k)
            r=recipes[k];v={**items[k],**combat.get(k,{})}
            need(r['id']=='tailor_'+k and r['slot']==v['equipSlot'],k,'workbench identity')
            if is_set:
                need(v.get('armorSet')==g['id'] and r.get('armorSet')==g['id'],k,'combat set')
                need('craft_plan_tailor_'+k not in items,k,'legacy plan still sold')
                need(v.get('defense',{}).get('perEnhance',0)>0,k,'no enhancement growth')
                need(bool(combat.get(k,{}).get('setBonusDesc')),k,'missing set bonus metadata')
            else:need(bool(v.get('bonusPerEnhance')),k,'belt growth')
            need(package(v['world_mesh']).is_file(),k,'world mesh')
            need((D/v['ue_icon']).is_file(),k,'PNG')
            for key in ['leather_count','metal_count']:
                total[key]+=r[key]
            total['fabric']+=1
            need(r['leather_count']>=1 and r['metal_count']>=0,k,'cost bounds')
            for part in r['inputs']:
                total[part['item']]+=part['count']
                need(not part['item'].startswith(('leather_t','tailor_fabric_')) and part['item']!='wood' and not part['item'].endswith('Ingot'),k,'duplicated selector or wood')
            pts=r['outline'];box=r['iconBox']
            need(len(pts)>10 and len(box)==4 and min(box[2:])>0 and all(0<=c<=1 for p in pts for c in p),k,'invalid trace geometry')
            need(len(set(map(tuple,pts)))>=10,k,'trace degeneracy')
            with Image.open(D/v['ue_icon']) as icon:
                w,h=icon.size
                alpha=icon.getchannel('A') if 'A' in icon.getbands() else None
                if alpha is not None:
                    need(alpha.getbbox() is not None,k,'empty alpha')
                mismatch=abs((box[2]/box[3])/(w/h)-1)
                if mismatch>.025:invalidations.append([k,[w,h],box,round(mismatch,3)])
        figures.append(dict(family=fam,id=art,items=pieces,totals=total))
    for k in spec.get('deferred',[]):
        counts['deferred']+=1
        need(k not in recipes and items['craft_plan_tailor_'+k].get('craft_deferred') and any(r['output']==k for r in catalog['deferred_recipes']),k,'deferred item became active')
counts['armor_pages']=len(plates)
for k,v in items.items():
    if not k.startswith('craft_plan_') or v.get('craft_deferred'):continue
    counts['active_plans']+=1
    need(v.get('world_material','').endswith('MI_CraftIvory') and package(v['world_mesh']).is_file(),k,'scroll visual')
    need(v['craft_output'] in defs or v['craft_output'].startswith('stable_'),k,'output registration')
for name in ('engineering_materials','equipment_blueprint_book','ue_alchemy_spellbook'):
    need((items[name]['grid_w'],items[name]['grid_h'])==(2,2) and package(items[name]['world_mesh']).is_file(),name,'book or bundle')
for file in ('gun-assembly','forging-recipes','woodworking-recipes','crafting-recipes'):
    for r in read(file)['recipes']:
        k=r['output'];k=k['item'] if isinstance(k,dict) else k
        p=items.get('craft_plan_'+r['id'])
        if file=='crafting-recipes' and (k not in defs or defs[k].get('category')=='material') and not p:continue
        need(p and p['craft_output']==k,k,'plan link')
        fixed={a['item']:a['count'] for a in r['inputs']}
        if file=='gun-assembly':
            need('wood' not in fixed and r['metal_count']>0,k,'game cost type')
            qty=2 if k in ('ue_m249','ue_lmg201','ue_pkm_lowpoly') else 1
            need(fixed.get('search_precision_mechanism')==qty,k,'precision item count')
            if k in ('ue_m249','ue_m24'):need(r['metal_count']==(24 if k=='ue_m249' else 20),k,'cost')
        elif file=='forging-recipes':
            one={'ue_kukri':8,'ue_tactical_hatchet':6,'ue_crystal_dagger':10}
            need(fixed.get('search_forging_alloy_blank')==(1 if k in one else 2) and 'wood' not in fixed,k,'alloy or wood')
            if k in one:need(r['metal_count']==one[k],k,'cost')
            if k=='ue_thunder_god_hammer':need(r['metal_count']==20,k,'cost')
            if k=='ue_frost_crystal_sword':need((r['fixed_metal'],r['metal_count'],r['metal_step'])==('magicCrystalIngot',8,2),k,'fixed grade')
        elif file=='woodworking-recipes':
            need(fixed.get('wood',0)==dict(bow_dark=6,bow_woodsteel=12,ue_apprentice_staff=16,ue_wooden_buckler=8).get(k,0),k,'wood')
            if k=='ue_wooden_buckler':need(r['metal_count']==4 and r['leather_count']==1,k,'shield')
            if k=='bow_frontier_compound':need(r['metal_count']==12 and fixed.get('search_resin_adhesive')==2,k,'compound')
        if file!='crafting-recipes':counts['other_equipment']+=1
for key in ('ue_svd','ue_svch','ue_m24','bow_dark','bow_woodsteel','bow_frontier_compound'):
    need(defs[key].get('critDamageBonus')==(1.5 if key=='ue_m24' else 1.),key,'crit bonus')
reader=(P/'Source/FPSGAME/UI/DesignFolioReader.cpp').read_text(encoding='utf-8-sig')
ed=reader[reader.index('static const FEdition Editions[]'):reader.index('static const FEdition* FindEdition')]
for folder,products in re.findall(r'ESection::\w+,\s*TEXT\("(\w+)"\),\s*\{([^}]+)\}',ed):
    for key in re.findall(r'TEXT\("([^"]+)"\)',products):
        path='/Game/Items/EquipmentBlueprint/Pages/'+folder+'/T_Workshop_'+key
        need(package(path).exists(),key,'missing printed edition')
        plates.add(path)
counts['total_dedicated_spreads']=len(plates)
counts['trace_aspect_warnings']=len(invalidations)
counts['problems']=len(problems)
doc=dict(counts=counts,problems=problems,shape_warnings=invalidations,groups=figures,spreads=sorted(plates))
(Out/'catalog.json').write_text(json.dumps(doc,ensure_ascii=False,indent=2),encoding='utf8')
print(counts,problems[:12],invalidations[:4])
