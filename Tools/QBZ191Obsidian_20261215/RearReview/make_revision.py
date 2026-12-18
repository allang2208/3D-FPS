"""Regenerate the V5.1 display master, changed mesh and original FBX skin with V5 coordinates."""
from pathlib import Path
import bpy,sys,shutil,os,json
t=Path(__file__).resolve().parent
task=t.parent;root=task.parents[1];w=root/'Work'/task.name/'RearReview'
def run(path,src,args):
 orig=sys.argv[:]
 sys.argv=[str(path),'--']+args
 try:exec(compile(src,str(path),'exec'),{'__name__':'__main__','__file__':str(path)})
 finally:sys.argv=orig
for key in ('mounts.json','base_pose.json','native.blend','addons.blend'):
 shutil.copyfile(w/'Inputs'/key,w/key)
studio=task/'V5/05_studio.py'
s=studio.read_text(encoding='utf-8-sig')
s=s.replace("wk=root/'Work'/name/'V5'","wk=root/'Work'/name/'RearReview'").replace("art=Path(\"F:/FPSGAMEData/ArtProduction\")/name/'V5'","art=wk").replace("review=Path(\"F:/FPSGAMEData/ArtReviews\")/name/'V5'","review=wk").replace('QBZ191_Obsidian_V5.blend','QBZ191_Obsidian_V5_1.blend')
assert 'art=wk' in s and 'review=wk' in s
run(studio,s,['final'])
master=w/'Blend/QBZ191_Obsidian_V5_1.blend'
if not master.exists():raise RuntimeError(str(master))
fb=task/'UE_20261216/export_v5.py'
s=fb.read_text(encoding='utf-8-sig').replace("v=author/'V5';","v=root/'Work'/t.parent.name/'RearReview';").replace("out=author/'UE_20261216/Exports'","out=v/'Exports'").replace("QBZ191_Obsidian_V5.blend","QBZ191_Obsidian_V5_1.blend")
s=s[:s.index('magpose=Matrix(')]+"""(out/'slots.json').write_text(json.dumps(dict(meshes=slots,cap_shift=round(100*(back-join_y),6)),indent=2),encoding='utf-8')"""
assert "out=v/'Exports'" in s
run(fb,s,[])
