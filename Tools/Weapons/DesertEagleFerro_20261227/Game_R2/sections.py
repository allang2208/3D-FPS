from pathlib import Path
import sys,unreal as u
sys.path.insert(0,str(Path(__file__).parent))
from env import *
S=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
E=u.EditorAssetLibrary
receipt={}
for op in ('rd01','hx10','fl01','rl01','bl01','ext_mag'):
    asset=guide['parts'][op]['ue_path'] if op!='ext_mag' else '/Game/Weapons/DesertEagle/FerroMKIV_20261228/SM_Ferro_ExtMag'
    m=u.load_asset(asset)
    def slots():
        return [[S.get_lod_material_slot(m,k,i) for i in range(m.get_num_sections(k))] for k in range(m.get_num_lods())]
    old=slots()
    u.log('HX_SECTIONS '+op+' '+str(old))
    if op in ('hx10','rd01'):
        for k,sections in enumerate(old):
            if len(sections)!=len(m.static_materials):raise RuntimeError((op,k,old))
            for i,val in enumerate(sections):
                if val!=i:S.set_lod_material_slot(m,i,k,i)
        if old!=slots():assert E.save_loaded_asset(m,False)
    receipt[op]=dict(asset=asset,before=old,after=slots(),slots=[str(g.material_slot_name) for g in m.static_materials])
    u.log('HX_SECTIONS_DONE '+op+' '+str(slots()))
    (out/'sections.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf8')
