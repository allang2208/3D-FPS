"""Compile historical changes plus the retained corrections into current slot recipes."""
import json,hashlib
from pathlib import Path
REV='WorkbenchSurfaceUnification_20261108_R1'
DEST='/Game/Building/WorkbenchSurfaces20261108'
def asset_path(folder,name):return folder+'/'+name+'.'+name
V4='/Game/Building/WoodworkingBenchV4/Materials'; WBK='/Game/Dungeons/AtmosphereV2/RoomInteriors/WorkbenchKit/Materials'; PW='/Game/Building/PotionWorkbench20261015/V1/Materials'; GW='/Game/Building/GunWorkbenchApproved20261006/Materials'
# Authoring UVs and textures remain unchanged. Common surfaces use common bindings.
specs=[
 ('M_WBU_BenchWood',asset_path(V4,'M_WSBench_BenchWood'),(.38,.85,1.,.35)),
 ('M_WBU_EndGrain',asset_path(V4,'M_WSBench_EndGrain'),(.52,.90,1.,.30)),
 ('M_WBU_RackPaint',asset_path(V4,'M_WSDetail_RackPaint'),(.40,.82,.70,.35)),
 ('M_WBU_MachinedSteel',asset_path(V4,'M_WSSculpt_Machined'),(.25,.62,.70,.50)),
 ('M_WBU_RubberGrip',asset_path(V4,'M_WSSculpt_RubberGrip'),(.58,.92,.65,.35)),
 ('M_WBU_UsedWood',asset_path(WBK,'M_WBK_Wood'),(.38,.85,1.,.35)),
 ('M_WBU_WoodworkingProps',asset_path(V4,'M_WW_PropsAtlas'),(.22,.90,.90,.40)),
 ('M_WBU_GunProps',asset_path(GW,'M_GWDesign_PropsPBR'),(.22,.90,.90,.40)),
 ('M_WBU_PotionProps',asset_path(PW,'M_PW_SurfaceAtlas'),(.22,.90,.90,.40)),
 ('M_WBU_SiliconePad',asset_path('/Game/Building/GunWorkbenchPolish20260928/Materials','M_GW3_Mat'),(.55,.90,.80,.35)),
]
mapping={}
def mapped(old,new):mapping[old]=DEST+'/'+new+'.'+new
for name,source,profile in specs:
 if name!='M_WBU_UsedWood':mapped(source,name)
for old,name in [('M_PW_wood','M_WBU_BenchWood'),('M_PW_endgrain','M_WBU_EndGrain')]:mapped(asset_path(PW,old),name)
for old,name in [('WSBench_EndGrain','M_WBU_EndGrain'),('WSDetail_RackPaint','M_WBU_RackPaint'),('WSSculpt_Machined','M_WBU_MachinedSteel'),('WSSculpt_RubberGrip','M_WBU_RubberGrip')]:mapped(asset_path(WBK+'/InUse','MI_WBK_'+old),name)
old_used=asset_path(WBK+'/InUse','MI_WBK_WSBench_BenchWood_R3')
mapped(old_used,'MI_WBU_UsedBenchWood')

def compile_plan(audit,overrides):
    materials=[dict(asset=asset_path(DEST,name),source=origin,roughness_min=profile[0],roughness_max=profile[1],
                    normal_multiplier=profile[2],specular=profile[3])for name,origin,profile in specs]
    materials.append(dict(asset=asset_path(DEST,'MI_WBU_UsedBenchWood'),source=old_used,
                          retains='original tabletop wear, dust, local masks'))
    changes=[];target={};historical={}
    for path,mesh in audit['meshes'].items():
        if 'ArcaneWorkbench' in path or '/Props/CastingStation' in path or '/RuntimeV2/Meshes/SM_AlchemyBody.' in path:continue
        modifications=[];bindings=[]
        for slot in mesh['slots']:
            old=slot['material']
            if old in mapping:
                modifications.append(dict(slot=slot['index'],name=slot['slot'],before=old,after=mapping[old]))
            bindings.append(dict(slot=slot['slot'],index=slot['index'],material=mapping.get(old,old)))
        if not modifications:continue
        changes.append(dict(mesh=path,changes=modifications))
        historical[path]=bindings
        target[path]=overrides.get(path,bindings)
    surfaces=[dict(id=s['id'],before=s['surface'],after=mapping[s['surface']])for s in audit['palette'] if s['id'] in ('workbench_table','gun_workbench_table')]
    if set(overrides)-set(target):raise ValueError('Invalid override')
    return dict(revision=REV,created=materials,bindings=changes,palette_changes=surfaces,historical=historical,assigned=target)
def current(index):
    obj=json.loads(index.read_bytes())
    result=compile_plan(obj['initial'],obj['overrides'])
    if result['revision']!=obj['revision']:raise ValueError('Unexpected revision')
    return result
if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser()
    ap.add_argument('--index',type=Path,default=Path(__file__).with_name('index.json'))
    args=ap.parse_args()
    print(json.dumps(current(args.index),ensure_ascii=False,indent=2))
