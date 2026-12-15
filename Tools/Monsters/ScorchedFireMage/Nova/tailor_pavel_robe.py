"""Derive a separate world robe for Pavel. Preserve original UVs, inner shirt,
skirt proxy and material identities. Capelet layers use one coherent cloth sheet."""
from pathlib import Path
import json
import sys
import numpy as np
from scipy.spatial.transform import Rotation

source = Path(sys.argv[1])
out = Path(sys.argv[2])
out.mkdir(parents=True,exist_ok=True)
d=json.loads((source/'os_robe_Jason_world.json').read_text(encoding='utf8'))
recipe=json.loads((source/'os_robe_collision_jason.json').read_text(encoding='utf8'))
bones={b['name']:b for b in d['bones']}
slots=d['material_slots']
# These are the two secondary-cloth slot names recognized by the robe baker.
cape, simulation=len(slots),len(slots)+1
slots.extend(['RobeStole','StoleSimulationProxy'])
parts=d['parts']
shell=np.array(d['positions'],dtype=float)


def blend(low,high,v):
    t=max(0.,min(1.,(v-low)/(high-low)))
    return t*t*(3.-2.*t)


def binding(point,orig):
    x,y,z=map(float,point)
    side='l' if x>=0 else 'r'
    # The ring at the stand collar stays with the original collar weights.
    # From there the clavicle rolls the yoke, then the weighted sleeve cap
    # follows the humerus. The near-shoulder twist helper limits axial shear.
    side_weight=blend(8.,18.5,abs(x))*(1.-blend(5.6,13.8,abs(y+1.)))
    if side_weight < .001:
        return orig
    swing=blend(6.,23.,149.8-z)
    carry=.08+.65*swing
    dist={int(k):float(w)*(1.-side_weight) for k,w in orig}
    for name,weight in [('clavicle_'+side,1.-carry),('upperarm_'+side,.46*carry),
                        ('upperarm_twist_01_'+side,.54*carry)]:
        i=bones[name]['index']
        dist[i]=dist.get(i,0.)+weight*side_weight
    top=sorted(((k,w) for k,w in dist.items() if w>.0001),key=lambda kw:-kw[1])[:5]
    return [[k,round(w/sum(x[1] for x in top),7)] for k,w in top]


# A continuous atlas selector in UV0.x survives reduction, including the
# welt, shell reverse faces and hem. All three PBR sources remain unchanged.
for label,(start,tri,end,last) in list(parts.items()):
    if not label.startswith('ScholarCapelet'):
        continue
    for idx in range(start,end):
        xyz=shell[idx]
        x,y,z=xyz
        outer=blend(8.5,18.5,abs(x))
        drop=blend(1.5,15.,149.8-z)
        lead=outer*blend(1.,8.,149.8-z)*(1.-blend(6.,13.,abs(y)))
        # Extra allowance at both deltoids, with a slightly wider upper tier.
        normal=xyz-np.array([0.,-1.,min(z,138.)])
        normal/=max(.001,np.linalg.norm(normal))
        xyz+=normal*(.82*lead+.24*outer*drop+(.45*outer if 'Upper' in label else 0.))
        xyz[2]+=.38*lead
        d['weights'][idx]=binding(xyz,d['weights'][idx])
        d['positions'][idx]=xyz.round(6).tolist()
    for fi in range(tri,last):
        material=slots[int(d['triangle_materials'][fi])]
        band={'OS_IndigoWool':0.,'OS_TaupeWaistcoat':8.,'OS_Embroidery':16.}[material]
        d['uv'][fi]=[[u+band,v] for u,v in d['uv'][fi]]
        d['triangle_materials'][fi]=cape

# One open-front polar sheet. The two hems and trim all use the same normal
# offsets to this proxy, instead of separate cloth simulations that can cross.
def grid(label):
    a,_,b,_=parts[label]
    return np.arange(a,b).reshape(-1,96)

lower=np.concatenate([grid('ScholarCapeletLower_top_outer'),grid('ScholarCapeletLower_hemband_outer')[1:]])
inner=np.concatenate([grid('ScholarCapeletLower_top_inner'),grid('ScholarCapeletLower_hemband_inner')[1:]])
rows=[0,1,2,4,6,8,10,12,14,16,18,19]
cols=np.rint(np.linspace(0,95,40)).astype(int)
pts=.5*(shell[lower]+shell[inner])
proxy=pts[rows][:,cols]
new_len,first=len(d['positions']),len(d['triangles'])
for ri,r in enumerate(rows):
    for ci,c in enumerate(cols):
        d['positions'].append(proxy[ri,ci].round(6).tolist())
        d['weights'].append(d['weights'][lower[r,c]])
for r in range(len(rows)-1):
    for c in range(len(cols)-1):
        a=r*len(cols)+c
        b=a+len(cols)
        for tri in ((b+1,a+1,a),(b,b+1,a)):
            xyz=proxy.reshape(-1,3)[list(tri)]
            n=np.cross(xyz[1]-xyz[0],xyz[2]-xyz[0])
            n/=max(.00001,np.linalg.norm(n))
            if n@np.array([xyz[0,0],xyz[0,1]+1.,max(0,xyz[0,2]-137.)]) < 0:
                n=-n
            d['triangles'].append([new_len+i for i in tri])
            d['triangle_materials'].append(simulation)
            d['uv'].append([[(i%len(cols))/(len(cols)-1),(i//len(cols))/(len(rows)-1)] for i in tri])
            d['normals'].append([n.round(7).tolist()]*3)
parts['PavelCapeletSimulation']=[new_len,first,len(d['positions']),len(d['triangles'])]
# Use smooth normals across the physical sheet so UV/normal splits never
# split a simulation vertex into disconnected per-triangle particles.
verts=proxy.reshape(-1,3)
ns=np.zeros_like(verts)
for face,normals in zip(d['triangles'][first:],d['normals'][first:]):
    for k in face: ns[k-new_len]+=normals[0]
ns/=np.maximum(.0001,np.linalg.norm(ns,axis=1)[:,None])
for i in range(first,len(d['triangles'])):
    d['normals'][i]=[ns[k-new_len].round(7).tolist() for k in d['triangles'][i]]

def capsule(start,end,radius,lo,hi):
    b=bones[start]
    local=Rotation.from_quat(b['quat']).inv().apply(np.array(bones[end]['position'])-b['position'])
    recipe['capsules'].append(dict(bone=start,start=(lo*local).round(5).tolist(),
                                    end=(hi*local).round(5).tolist(),radius=radius))


for side in ('l','r'):
    capsule('clavicle_'+side,'upperarm_'+side,5.25,.26,1.)
    capsule('upperarm_'+side,'lowerarm_'+side,6.55,.025,.51)
    capsule('upperarm_'+side,'lowerarm_'+side,5.35,.48,.97)
    capsule('lowerarm_'+side,'hand_'+side,4.45,.01,.84)
capsule('spine_05','neck_01',9.85,-.49,.18)
recipe['stole_cloth_profile']=dict(preset='Pavel_DoubleCapelet_A',z_stole_top=149.80,
    lock_drop=4.45,max_distance_hem=13.0,max_distance_ramp_height=13.9,max_distance_power=.91,
    backstop_radius=3.6,backstop_distance_top=.16,backstop_distance_hem=.48,
    density=.47,bending_stiffness=.31,anim_drive_stiffness=.22,anim_drive_damping=.39,
    collision_thickness=.94,damping_coefficient=.095,local_damping_coefficient=.32,
    subdivision_count=2,iteration_count=6,max_iteration_count=8)
recipe['method']='Pavel A | native skirt plus shoulder and arm envelope with a shared two-tier capelet'
(out/'PavelRobe_A.json').write_text(json.dumps(d,separators=(',',':')),encoding='utf8')
(out/'PavelCloth_A.json').write_text(json.dumps(recipe,indent=2),encoding='utf8')
print('Pavel A cloth recipe',out)
