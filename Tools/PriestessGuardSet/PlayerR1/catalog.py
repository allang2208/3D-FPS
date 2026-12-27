"""One heavy folio entry, five independent garments. Never rewrite unrelated recipes."""
from common import *
from publish_wear import install
import sys,shutil
sys.path.insert(0,str(PROJECT/'Tools/Items/EquipmentBlueprint'))
from armor_patterns import trace

book=PROJECT/'Tools/Items/EquipmentBlueprint/Pages/Heavy'
group=next(r for r in read(book/'heavy-designs.json')['sets'] if r['id']==SET)
rows=[
    ('密陵守卫翎盔',145, (29,2.45,.35,2,.65,.02),dict(maxHpPercent=.06,critRes=10,castSpeedPercent=-.04),3,2,
     '盔顶长翎束入铜座，眉棱下开一道窄眼缝。两侧圆轴连着整片护面，细密锁环垂护后颈。'),
    ('密陵守卫胸铠',245, (45,3.9,.55,4,1.65,.05),dict(maxHpPercent=.13,con=5,critRes=12,moveSpeedPercent=-.06),6,3,
     '玄钢胸板下压着锁甲衬领，两肩覆叠片，青晶坠悬在胸前。铜扣束紧腰封，罩袍沿两腿分开。'),
    ('密陵守卫腿甲',165, (27,2.35,.31,2,.85,.02),dict(maxHpPercent=.07,stunResist=30,moveSpeedPercent=-.04),4,2,
     '锁甲护裆接深色衬裤，膝杯外侧展出镶铜护翼，腿后两道交叉皮带收住上下叠甲。'),
    ('密陵守卫护手',95, (13,1.2,.16,1,.45,.01),dict(meleeDamagePercent=.09,str=3,reloadSpeed=-.08,bowDrawSpeed=-.08),3,2,
     '深色皮掌包覆指根，短钢片沿指背逐节搭接。掌骨上覆一整片拱甲，三重腕片以铜钉相连。'),
    ('密陵守卫战靴',135, (16,1.45,.23,1,.60,.02),dict(stunResist=30,meleeStaminaCost=-.055,moveSpeedPercent=-.04),4,2,
     '前后两片胫甲由双带扣合，踝侧嵌圆铆。六道钢片覆住靴面，靴跟裹着厚皮。')]
defense_keys=['base','perEnhance','enhanceCurve','magicBase','magicPerEnhance','magicEnhanceCurve']
bonus='密陵守卫重铠五件套：穿齐五件获得物理防御 +15%、负面状态持续时间 -20%。'
inputs={k:(DATA/(k+'.json')).read_bytes() for k in ('items','source-combat-items','tailoring-recipes','heavy-designs')}
items,combat,tailor,heavy=map(json.loads,inputs.values())
if any(v.get('craft_plate')==123 and k!=PLAN for k,v in items.items()):raise RuntimeError('Plan plate 123 in use')
if not (BATCH/'outfit.json').is_file():raise RuntimeError('Save and install wear first')
if group['pieces']!=PIECES:raise RuntimeError('Use authored slot order')
changes={}
recipes=tailor['recipes']
shapes={}
for num,(part,item,values) in enumerate(zip(PARTS,PIECES,rows)):
    title,cost,defense,stats,metal,leather,desc=values
    src=OUT/'Icons'/(item+'.png')
    path='Icons/'+KEY+'/'+src.name
    for dst in (DATA/path,DATA/'Icons'/src.name):
        dst.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src,dst)
    shape,box,islands=trace(src)
    shapes[item]=dict(icon=digest(src),vertices=len(shape),islands=islands)
    model='SM_PG_'+part+'_Pickup'
    fields=dict(name=title,defense=dict(zip(defense_keys,defense)),enhancement={'maxLevel':10},
        bonusStats=stats,bonusPerEnhance={},armorSet=SET,setBonusDesc=bonus)
    old=items[AT+part.lower()]
    row={k:old[k] for k in ['category','type','equipSlot','stack_max','maxStack','grid_w','grid_h','icon_fallback']}
    items[item]=dict(id=item,**row,price=cost,**fields,desc=desc,ue_icon=path,
        world_mesh=BASE+'/Pickups/'+model+'.'+model,world_material='',ue_equipment_icon_mesh='',
        ue_icon_pitch=0,ue_icon_yaw=0,ue_icon_roll=0)
    combat[item]=fields
    rid='tailor_'+item
    recipe=dict(id=rid,output=item,name=title,slot=row['equipSlot'],armorSet=SET,setName=group['name'],
        difficulty='大师 · 守卫重铠',tier=4,timeSeconds=70,tolerance=.014,liningDefense=0,
        patternType='silhouette_'+item,iconBox=box,outline=shape,
        inputs=[dict(item='magic_crystal_ore',count=1)] if part=='Cuirass' else [],
        metal_count=metal,leather_count=leather)
    idx=next((i for i,v in enumerate(recipes) if v['id']==rid),len(recipes))
    if idx==len(recipes):recipes.append(recipe)
    else:recipes[idx]=recipe
    changes[item]=dict(catalog=items[item],recipe=recipe)
card=dict(items['craft_plan_tailor_set_arcane_templar'],id=PLAN,name=group['name']+'设计图',
          craft_recipe='tailor_set_'+SET,craft_output=PIECES[1],craft_outputs=PIECES,
          craft_plate=123,craft_icon=items[PIECES[1]]['ue_icon'],
          desc='灰白绳封装的密陵守卫重铠套装设计图。右键使用一卷，学会五件防具的裁制配方，将套装总览和五张分件图稿收入图册。重复图纸可在商店出售。')
items[PLAN]=card
heavy['sets']=[g for g in heavy['sets'] if g['id']!=SET]+[group]
for key,doc in zip(inputs,[items,combat,tailor,heavy]):
    install(DATA/(key+'.json'),inputs[key],doc)
write(BATCH/'catalog.json',dict(plan=card,group=group,outputs=changes,shapes=shapes))
print('Registered',PLAN,'and',len(changes),'tailoring recipes')
