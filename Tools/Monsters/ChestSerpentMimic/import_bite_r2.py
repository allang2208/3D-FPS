"""Unattended import of the two coffer strike clips only."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).parent))
import import_chest_serpent_ue5 as src
root=src.SRC_ROOT/'Bite_R2_20261219'
src.ANIM_EXP_DIR=root/'Exports/Animations'
sk=src.must_load(src.DST_MESH+'/SK_ChestSerpent')
skeleton=sk.get_editor_property('skeleton')
clips=[]
for name in ['A_ChestSerpent_JawBite','A_ChestSerpent_LungeBite']:
    clips.append(src.import_anim(name,skeleton,sk))
(root/'ue_import.json').write_text(json.dumps(clips,indent=2),encoding='utf8')
src.u.log_warning('[BITE_R2] '+str(clips))
