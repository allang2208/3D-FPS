from pathlib import Path
exec((Path(__file__).parent/'host.py').read_text(encoding='utf8'))
from catalog import *
summaries={}
for k,path in plan.items():
    a=must(path)
    m=a.get_base_material()
    fields={}
    for p in ('MP_BASE_COLOR','MP_NORMAL','MP_ROUGHNESS','MP_SPECULAR','MP_WORLD_POSITION_OFFSET','MP_EMISSIVE_COLOR','MP_OPACITY'):
        node=L.get_material_property_input_node(m,getattr(mp,p))
        if node:fields[p[3:]]=[node.get_name(),str(L.get_material_property_input_node_output_name(m,getattr(mp,p)))]
    data=graph(m)
    record(k,dict(parent=m.get_path_name(),fields=fields,nodes=data))
    summaries[k]=[m.get_name(),str(m.get_editor_property('shading_model')).split(':')[0].split('.')[-1],textprop(m,'tangent_space_normal'),fields.get('NORMAL'),len(data)]
    print('CW2 INPUT',k,summaries[k])
slots={}
for path in [hm+'PlanA32/Meshes/SM_HM_A32_CloisterFont',roman+'SM_RomanFountain_WaterWaves',roman+'SM_RomanFountain_WaterFX',cave+'TransitionRooms/Meshes/SM_CAV_T_M3_Water',cave+'TransitionRooms/Meshes/SM_CAV_TUN_T06_Water',cave+'R12_MineBossArena/Meshes/SM_CAV_R12_MoatWater',cave+'ThemeRooms/Meshes/SM_CAV_TH_T4_WaterfallVFX']:
    if E.does_asset_exist(path):
        m=must(path)
        slots[path.split('/')[-1]]=[m.get_material(i).get_path_name() if m.get_material(i) else '' for i in range(len(m.get_editor_property('static_materials')))]
record('sources',summaries);record('slots',slots)
print('CW2 INPUTS READY')
