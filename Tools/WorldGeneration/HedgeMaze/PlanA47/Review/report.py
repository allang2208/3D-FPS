"""Make a local contact sheet viewer and match completed console commands to character landings."""
from pathlib import Path
import re,json,csv
out=Path('F:/FPSGAMEData/ArtReviews/HedgeMaze/20261217-PlanA47')
base=out/'B'
lines=(base/'run.txt').read_text(encoding='utf-8').splitlines()
logs=(base/'game.log').read_text(encoding='utf-8',errors='replace').splitlines()
tele=None
checks=[]
for s in logs:
    if '[HedgeMaze] Teleported to T' in s:
        tele=re.search(r'Teleported to (T\d).*Seed=(\d+)\] at \(([^)]+)\)',s)
    elif '[Court47] LAND ' in s:
        cmd,coords=s.split(' LAND ')[-1].split(' | ')
        seed,query=cmd.split(' ',1)
        point=coords.split()
        same=bool(tele and tele.group(2)==seed and tele.group(1)==query[:2])
        if same:
            x,y,z=map(float,tele.group(3).split(','))
            same=abs(x-float(point[0]))<2 and abs(y-float(point[1]))<2 and abs(z-float(point[2]))<65
        checks.append([seed,query,*point[:3],int(same),int('ground=1' in coords),int('ok=1' in coords and same)])
        tele=None
with (out/'landings.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f);w.writerow(['种子','指令参数','角色X','角色Y','角色Z','控制台回执匹配','角色已着地','落点通过']);w.writerows(checks)
roster={}
for row in lines:
    if not row.startswith('ROOM '):continue
    _,seed,code,lane,slot,count,art,x,y=row.split()
    if count!='count=1' or len(set(art[4:].split('/')))!=1:raise ValueError(row)
    roster.setdefault(seed,{})[code]={'Left':'左','Right':'右','Center':'中'}[lane]+slot[-1]
if len(roster)!=6 or len(checks)!=78 or not all(r[-1] for r in checks) or lines[-1]!='FINISH reason=complete failures=0':
    raise RuntimeError(str((len(roster),len(checks),[r for r in checks if not r[-1]],lines[-1])))
for seed,rooms in roster.items():
    if len(rooms)!=6 or len(set(rooms.values()))!=6:raise ValueError(seed)
    if {r[1] for r in checks if r[0]==seed}!={x+y for x in rooms for y in ('',' center')}|{'T6l'}:raise ValueError(seed)
table=''.join('<tr><td><a href="B/'+seed+'.json">'+seed+'</a></td>'+''.join('<td>'+r['T'+str(k)]+'</td>' for k in range(1,7))+'<td>13 / 13</td></tr>' for seed,r in roster.items())
photos=''.join(f'<a href="B/Seed{s}_T6.png"><img src="B/Seed{s}_T6.png"><p>{s}　{r["T6"]}</p></a>' for s,r in roster.items())
html=(Path(__file__).parent/'gallery.html').read_text(encoding='utf8')
(out/'index.html').write_text(html.replace('<!--table-->',table).replace('<!--shots-->',photos),encoding='utf8')
print('Confirmed 78 matching console calls / 36 generated themes / 6 layouts.',roster)
