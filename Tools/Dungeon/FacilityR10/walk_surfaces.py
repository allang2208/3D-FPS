"""Independent Blender triangle surfaces, no game scene or asset writes."""
import sys,json,math
from pathlib import Path
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
root=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(root/'SourceAssets/FacilityHillsFinish20261201/BlackoutR10'))
from paths10 import *
from design10 import *
out=ROOT/'Saved/FacilityR10/FitB'
cat=read(BATCH/'map-after.json')
def tree(name):
    source=SRC/'Kit'/(name+'.blend')
    if not source.exists():source=batch.SRC/'Kit'/(name+'.blend')
    bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False)
    o=next(x for x in bpy.context.scene.objects if x.type=='MESH')
    return BVHTree.FromPolygons([Vector((v.co.x*100,-v.co.y*100,v.co.z*100)) for v in o.data.vertices],[tuple(reversed(p.vertices[:])) for p in o.data.polygons])
issues=[];counts=dict(samples=0,clearance=0,feet=0,spawns=0,portals=0); max_dz=0;max_error=0;names=[]
for m in cat['modules']:
    if not m['id'].startswith('B9_'):continue
    name=m['id'];names.append(name)
    L,H,D,W,side,A,B=profile(m['zone'],int(name[-1])-1)
    shell=tree(name.replace('B9_','SM_B9_')+'_Shell')
    def ground(x,y):
        global max_error
        z=D*min(1,max(0,(x-A)/(B-A)))
        hit,normal,_,_=shell.ray_cast(Vector((x,y,z+80)),Vector((0,0,-1)),180)
        counts['samples']+=1
        if hit is None:issues.append([name,'hole',x,y]);return z
        max_error=max(max_error,abs(hit.z-z))
        if abs(hit.z-z)>1.2 or normal.z<.85:issues.append([name,'step',x,y,hit.z-z,normal.z])
        return hit.z
    def free(x,y,z,radius,height):
        for h in (radius+2,height*.5,height-radius):
            counts['clearance']+=1
            hit=shell.find_nearest(Vector((x,y,z+h)),radius-.05)[0]
            if hit:issues.append([name,'clearance',x,y,z,list(hit)])
    for y in (-92,-46,0,46,92):
        prev=None
        for x in [1]+list(range(10,L,10))+[L-1]:
            z=ground(x,y)
            free(x,y,z,42,192)
            if prev is not None:
                max_dz=max(max_dz,abs(z-prev))
                if abs(z-prev)>4:issues.append([name,'height',x,y,prev,z])
            prev=z
        counts['portals']+=2
    for a in m['anchors']:
        if not a['role'].startswith(('E_Spawn','E_Flank')):continue
        x,y,z=a['position']
        ground(x,y);free(x,y,z,62,200)
        counts['spawns']+=1
    for p in m['parts']:
        if 'Bay' not in p['id']:continue
        x,y,z=p['position']
        for dx in [-113,113]:
            for dy in [-42,39]:
                floor=ground(x+dx*p['scale'][0],y+dy*(1 if not p['yaw'] else -1))
                counts['feet']+=1
                if abs(z-floor)>.2:issues.append([name,'floating',p['id'],z-floor])
write(out/'walk.json',dict(rooms=names,counts=counts,issues=issues,max_step_cm=max_dz,max_deviation_cm=max_error))
print('R10 WALK',len(names),counts,len(issues),max_dz,max_error)
