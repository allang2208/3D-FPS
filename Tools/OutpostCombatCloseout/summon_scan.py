"""Static geometric samples at the foreman's home position, not a path or combat simulation."""
from evaluate import *

g=Grid('SteamWorkshop')
x,y,home=g.anchors[8]
rows=[]
for yaw in range(int(home),int(home)+360,15):
    anchors=g.anchors.copy()
    for k,(delta,distance) in enumerate(zip([0,-46,46,-92,92],[275,255,255,310,310])):
        ok=False
        for offset in [0,22,-22,48,-48,82,-82,125,-125]:
            a=math.radians(yaw+delta+offset)
            for r in [distance,281.25,460,185]:
                p=x+r*math.cos(a),y+r*math.sin(a),yaw
                trial=g.assess(len(anchors),p,anchors=anchors)
                if trial[-1] and trial[9]>=0 and trial[7]>=5:
                    ok=True
                    break
            if ok:break
        if ok:anchors.append(p)
        rows.append([yaw%360,k,ok,round(p[0],1) if ok else None,round(p[1],1) if ok else None,trial[4] if ok else None,trial[8] if ok else None])
with (folder/'ForemanProbes.csv').open('w',newline='') as stream:
    writer=csv.writer(stream)
    writer.writerow(['heading','formation_index','possible','x','y','clearance_lower_bound_cm','exits'])
    writer.writerows(rows)
print('geometrically open',sum(r[2] for r in rows),'of',len(rows))
