from pathlib import Path
import os,sys,json
HERE=Path(__file__).resolve().parent
PROJECT=HERE.parents[3]
WORK=PROJECT/'Work'/HERE.parent.name/HERE.name
SOURCE=WORK/'Source'
REVIEW=WORK/'Review'
for d in (SOURCE,REVIEW):d.mkdir(parents=True,exist_ok=True)
ART=Path(os.environ.get('FPS_ART_WEAPONS','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))/HERE.parent.name
ROOT='/Game/Weapons/OverUnder725/Fittings'
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def write(p,o):p.write_text(json.dumps(o,indent=2,ensure_ascii=False),encoding='utf8')
NAMES={'RD01':'panoramic_red_dot','HX10':'holographic','EOTH':'eoth_holographic','PX20':'prism_scope_2x','KV':'kv_scope_4x','VX16':'lpvo_1_6x','TX800':'thermal_scope','RL01':'laser','BL01':'blessed_laser','FL01':'flashlight'}
# The six finishes share one atlas; all sight lenses and device electronics retain their original materials.
METALS=[('Midnight',(0.042,.069,.104),.92,.255),('Burnished',(.265,.317,.374),.96,.235),('French',(.51,.499,.458),.94,.23),('Champagne',(.88,.513,.138),.935,.201),('Engraved',(.008,.014,.021),.58,.355),('Graphite',(.031,.036,.042),.72,.34)]
BANDS=[0,1536,2048,2560,3328,3712,4096]
