from pathlib import Path
import sys,bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from settings import *
bpy.ops.wm.open_mainfile(filepath=str(OUT/'725_X_Stock_R2.blend'),load_ui=False)
sc=bpy.context.scene
ctrl=sc.objects['00 • 725 | 配件切换']
for n in (0,1,2):
    ctrl['Stock']=n;ctrl.update_tag();sc.frame_set(sc.frame_current);bpy.context.view_layer.update()
    print('selected',n,ctrl.get('Stock'),ctrl.evaluated_get(bpy.context.evaluated_depsgraph_get()).get('Stock'))
    for o in sc.objects:
        if o.name.startswith(('01 / SKT_01','X • Walnut cheek','02 / SM_Core','725 • Walnut','X • Crescent')):
            print(o.name,o.hide_render,o.hide_viewport,o.get('APX2_rear'),[(f.driver.expression,f.driver.is_valid,f.driver.variables[0].targets[0].data_path) for f in o.animation_data.drivers] if o.animation_data else '-')
