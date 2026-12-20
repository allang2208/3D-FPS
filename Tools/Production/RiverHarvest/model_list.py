"""Stable review codes for the shipped hillside rocks. Draw from the actual registry export."""
import json,sys
from pathlib import Path
root=Path(sys.argv[1])
rows=json.loads((root/'river_map.json').read_text(encoding='utf-8'))
paths={r['mesh']:r['path'] for r in rows}
models=[]
def add(code,label,name,yaw,pitch,rooted=False):
    models.append(dict(code=code,label=label,path=paths[name],yaw=yaw,pitch=pitch,rooted=rooted))
for n,(label,yaw,pitch) in enumerate([('原花岗岩',70,16),('层状扁岩',71,24),('纵裂立岩',14,10),('水蚀圆岩',164,18)]):
    add('G'+str(n+1),label,f'SM_LS_Rock_0{n}A_Stone',yaw,pitch,True)
for n,(label,name,yaw,pitch) in enumerate([
    ('覆苔河岩 A','veqhehl',-56,20),('覆苔河岩 B','ulldfii',65,20),('湿岸巨石','wfstchwaw',-72,20),
    ('岸边长岩','venjcjyqx',-65,23),('风化岩群','vd4iecjva',-76,22),('浅滩岩台','wepoefs',-73,31),('大型卵石','vgincgwmw',34,21)]):
    add('R'+str(n+1),label,name+'_tier_2',yaw,pitch)
(root/'models.json').write_text(json.dumps(models,ensure_ascii=False,indent=2),encoding='utf8')
