import sys,bpy,json
from pathlib import Path
from mathutils import Vector,Matrix
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/'Modern_R1'),str(D.parent/'Fittings_R1')]
from settings import *
from stage import stage,place
from softbox import light_case
import craft
from craft import sx
from interface import wrist,bridge
from donors import extract
CONTROL='00 • 725 | 配件切换'
def drive(obs,i):
    for ob in obs:
        ob['APX2_rear']='all common' if i<0 else OPTIONS[i]
        for prop in ['hide_render','hide_viewport']:
            d=ob.driver_add(prop).driver
            d.type='SCRIPTED'
            v=d.variables.new();v.name='stock';v.type='SINGLE_PROP'
            v.targets[0].id=ctrl;v.targets[0].data_path='["Stock"]'
            d.expression=f'stock != {i}' if i>=0 else 'stock == 0'
def choose(i):
    ctrl['Stock']=i;ctrl.update_tag()
    sc.frame_set(sc.frame_current);bpy.context.view_layer.update()
def image(name,point,angle,span,size,roll=0,samples=24,ortho=False):
    place(sc,point,angle,span,size,roll,ortho=ortho)
    sc.cycles.samples=samples;sc.render.filepath=str(REV/(name+'.png'))
    bpy.ops.render.render(write_still=True)
    print('APX2 rendered',name,flush=True)
def stock_title(i):return f'{i:02d}_'+OPTIONS[i]
def build():
    # Work exclusively in the loaded R1 copy; discarded pieces remain in the R1 archive.
    old=('X • Heel spar','X • Damper shell','X • Damper pinstripe','X • Heel plate','X • Rubber overmould','X • Heel tread','X • Index mark','X • Comb lip','X • Dial','X • Escutcheon','X • Stud','X • Socket')
    for o in list(sc.objects):
        if o.type=='MESH' and o.name.startswith(old):bpy.data.objects.remove(o,do_unlink=True)
    craft.prep();craft.make_pad();screws=craft.fasteners()
    common=wrist()
    ctrl['Stock']=0
    ctrl.id_properties_ui('Stock').update(min=0,max=5,default=0,description='   /   '.join(str(i)+' '+v for i,v in enumerate(TITLES)))
    factory=[]
    for o in sc.objects:
        if o.type!='MESH':continue
        if o.name in ('01 • Circassian stock','22 • Grip cap'):factory.append(o);continue
        if not o.name.startswith('X • ') or o in common or o.get('panel')=='inlay':continue
        if o in list(screws.objects) and max(v.co.x for v in o.data.vertices)<.2:continue
        factory.append(o)
    drive(factory,0);drive(common,-1)
    records=[]
    for i in range(1,6):
        sx.group(f'4{i}   •   '+TITLES[i]+' | '+OPTIONS[i])
        assembly=sx.coll
        settings=extract(i,assembly,sx.steel)
        linkage=bridge(i,settings)
        drive(list(assembly.objects)+linkage,i)
        records.append(settings)
        print('APX2 fitted',OPTIONS[i],settings['pieces'],settings['projection'],settings['furthest'],flush=True)
    (OUT/'sources.json').write_text(json.dumps(records,indent=2,ensure_ascii=False,default=float),encoding='utf8')
    ctrl['Optic']=2;ctrl['Device']=4
    choose(0)
    note=bpy.data.texts.new('玄羽 • 换装说明')
    note.write('选中 '+CONTROL+'，在物体属性的自定义属性内切换 Stock。\n'+'\n'.join(f'{i}   {label}  /  {OPTIONS[i]}' for i,label in enumerate(TITLES))+'\n\nOptic 与 Device 沿用 Fittings_R1。静态外观母版，游戏道具比例。')
    for j in bpy.data.images:
        if j.users and not j.packed_file and j.source=='FILE' and Path(bpy.path.abspath(j.filepath)).is_file():j.pack()
    bpy.ops.object.select_all(action='DESELECT')
    ctrl.select_set(True);bpy.context.view_layer.objects.active=ctrl
    sc['AP725_release']='Modern_R2  /  玄羽后托与五款通用后托'
    sc.render.filepath='//725_X_R2'
    sc.cycles.samples=35
    place(sc,(-16,0,20),(-.2,-1,.21),1100,(3300,1210),-7)
    bpy.ops.wm.save_as_mainfile(filepath=str(file),compress=True)
def still_choice(i):
    choose(i)
    # Explicit visibility in this temporary photography scene. The saved master
    # retains its live switch; never freeze a previous view layer between shots.
    for o in sc.objects:
        part=o.get('APX2_rear')
        if not part:continue
        for prop in ('hide_render','hide_viewport'):
            if o.animation_data and o.animation_data.drivers.find(prop):o.driver_remove(prop)
        visible=i!=0 if part=='all common' else part==OPTIONS[i]
        o.hide_render=not visible;o.hide_viewport=not visible
        o.update_tag()
    bpy.context.view_layer.update()
def run():
    choose(0)
    if 'hero' in sys.argv or 'all' in sys.argv:
        image('Heel',(388,0,-15),(.365,-1,.205),291,(2460,1492),3,34)
        image('Cushion',(448,0,-20),(1,-.61,.23),192,(1920,1580),-11,32)
        image('Seat',(373,0,8),(.165,-1,.16),184,(1910,1050),4,34)
        image('Lockup',(-14,0,20),(-.2,-1,.21),1092,(3264,1200),-7,26)
    if 'portrait' in sys.argv or 'all' in sys.argv:
        for i in (4,5):
            still_choice(i)
            image('Atelier_'+stock_title(i),(-6,0,17),(.18,-1,.204),1117,(3280,1160),-6,25)
    if 'native' in sys.argv:
        image('Profile_'+stock_title(0),(338,0,1),(0,-1,0),391,(1638,741),0,23,True)
        image('Full_'+stock_title(0),(4,0,23),(0,-1,0),1082,(2632,760),0,20,True)
    if 'sets' in sys.argv or 'all' in sys.argv:
        for i in (4,3,1,5,2,0):
            still_choice(i)
            image('Profile_'+stock_title(i),(338,0,1),(0,-1,0),391,(1638,741),0,19,True)
            image('Full_'+stock_title(i),(4,0,23),(0,-1,0),1082,(2632,760),0,19,True)
    if 'link' in sys.argv or 'all' in sys.argv:
        for i in (4,3,5):
            still_choice(i)
            image('Link_'+stock_title(i),(286,0,16),(.31,-1,.29),212,(1932,1200),4,27)
file=OUT/'725_X_Stock_R2.blend'
bpy.ops.wm.open_mainfile(filepath=str(OLD if 'build' in sys.argv else file),load_ui=False)
sc=stage();sc.view_settings.exposure=-.32;sc.render.use_persistent_data=False
ctrl=sc.objects[CONTROL]
if 'build' in sys.argv:build()
run()
