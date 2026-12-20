"""One animation package only. Existing steering, timings, rig and hit events are retained."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
import import_chest_serpent_ue5 as src
root=src.SRC_ROOT/'V15_20261219'
src.ANIM_EXP_DIR=root/'Exports/Animations'
sk=src.must_load(src.DST_MESH+'/SK_ChestSerpent')
name='A_ChestSerpent_GroundSlam'
info=src.import_anim(name,sk.get_editor_property('skeleton'),sk)
anim=src.must_load(src.DST_ANIM+'/'+name)
anim.set_editor_property('enable_root_motion',False)
anim.set_editor_property('force_root_lock',False)
src.save_strict(anim,name)
(root/'ue_import.json').write_text(json.dumps(info,indent=2),encoding='utf8')
src.u.log_warning('[V15_RECEIPT] '+str(info))
