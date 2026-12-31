"""Measure the fixed sulfur mine posts and the brute's forward lane."""
from mine_grid import *
import mine_grid as grid
# Separate cosmetic scatter only for the long travel corridor. Keep the
# complete visual mask (including grass) for every spawn point.
full=mask.copy()
j,i=np.nonzero(full)
gx=i*10+xmin
gy=j*10+ymin
mask[:] &= 31
lane_distances=distances()
mask[:]=full & 30
solid_y,solid_x=np.nonzero(full & 31)
physics_distances=distances()
mask[:]=full
def exact_clearance(x,y,tx=0.,ty=0.):
    d2=tx*tx+ty*ty
    p=0 if not d2 else np.clip(((gx-x)*tx+(gy-y)*ty)/d2,0,1)
    return np.hypot(gx-x-p*tx,gy-y-p*ty).min()-math.sqrt(50)

import re
code=Path("Source/FPSGAME/WorldGeneration/FishingCabinQuestSubsystem.cpp").read_text("utf-8-sig")
data=code.split("FPost Posts[] = {",1)[1].split("};",1)[0]
post=[tuple(map(float,row)) for row in re.findall(r"\{\s*([-\d.]+),\s*([-\d.]+),\s*([-\d.]+)f,\s*([\d.]+)\s*\}",data)]
assert len(post)==7
rows=[]
out=[]
for i,(X,Y,yaw,shift) in enumerate(post):
    x,y=X-ox,Y-oy
    width,front,rear=(125,145,125) if i==6 else (62,62,62)
    head=math.radians(yaw)
    fx,fy=math.cos(head),math.sin(head)
    dz=0.
    for u in np.arange(-rear,front+3,5):
        for v in np.arange(-width,width+3,5):
            dz=max(dz,float(ground(x+fx*u-fy*v,y+fy*u+fx*v)-ground(x,y)))
    radius=math.hypot(front,width)
    turn=exact_clearance(x,y)-radius-shift
    gap=min(math.hypot(X-b,Y-c)-radius-(math.hypot(145,125) if k==6 else math.hypot(62,62))-shift-d for k,(b,c,a,d) in enumerate(post) if k!=i)
    exits=0
    for v in range(8):
        a=head+math.radians(45*v)
        s=np.arange(0,136,5)
        cx,cy=x+s*math.cos(a),y+s*math.sin(a)
        if margin(cx,cy).min()>7.08+(42 if i==6 else 29) and np.abs(ground(cx,cy)-ground(x,y)).max()<=48: exits+=1
    vals=[i,int(X),int(Y),yaw,round(float(ground(x,y)),1),shift,round(float(turn),1),round(gap,1),round(dz,1),exits]
    print(*vals)
    rows.append(vals)
    if i==6:
        # Oriented box swept along its own forward axis, conservatively
        # expanded by half a grid-cell diagonal for the full segment.
        dx=solid_x*10+xmin-x;dy=solid_y*10+ymin-y
        u=dx*fx+dy*fy;v=dy*fx-dx*fy
        sweep_gap=float(np.min(np.hypot(np.maximum(0,np.maximum(-105-u,u-1305)),np.maximum(0,np.abs(v)-115)))-math.sqrt(50))
        hard_turn=float(np.hypot(dx,dy).min()-math.sqrt(50)-radius-shift)
        print("beam vs fixed geometry: sweep, turn",round(sweep_gap,2),round(hard_turn,2))
        grid.D=lane_distances
        print("full visual travel centre clearance, radius 42:",exact_clearance(x,y,fx*1200,fy*1200))
        print("separated low dressing cells",np.count_nonzero(full[1:-1,1:-1] & 96))
        offsets=np.arange(0,1201,80)
        probes=[]
        for t in offsets:
            cx=x+fx*t;cy=y+fy*t
            z0=float(ground(cx,cy))
            rim=max(abs(float(ground(cx-fy*u,cy+fx*u))-z0) for u in (-48,48))
            climb=max(float(ground(cx+u*fx-v*fy,cy+u*fy+v*fx))-z0 for u in range(-105,106,10) for v in range(-115,116,10))
            probes.append((t,z0,rim,climb))
        print("largest cross slope and raised ground (cm):",max(round(r[2],1) for r in probes),max(round(r[3],1) for r in probes))
        with (home/'ChargeSupports.csv').open("w",newline="") as support:
            writer=csv.writer(support)
            writer.writerow(["offset","z","side_deviation","max_surface_rise"])
            writer.writerows(probes)
        for d in range(0,1201,10):
            xx,yy=x+d*fx,y+d*fy
            # Include cell rounding, inter-sample error, both corners and allowed displacement.
            model=margin(xx,yy)-math.hypot(105,115)-7.08-5-shift
            peer=min(math.hypot(xx+ox-b,yy+oy-c)-math.hypot(105,115)-math.hypot(62,62)-shift-r-5 for b,c,_,r in post[:-1])
            simple=physics_distances[jy(yy),ix(xx)]-math.hypot(105,115)-7.08-5-shift
            visible=D[jy(yy),ix(xx)]-42-7.08-5-shift
            out.append([d,round(xx+ox,1),round(yy+oy,1),round(float(ground(xx,yy)),1),round(float(model),1),round(peer,1),round(simple,1),round(visible,1)])
        print('12m corridor',lane(x,y,yaw),'min geometry + peer margins',min(r[4] for r in out),min(r[5] for r in out))
for name,title,values in [('Posts','slot,x,y,yaw,ground_z,max_shift,turn_gap_cm,peer_gap_cm,max_ground_rise_cm,exits',rows),('Charge','distance_cm,x,y,z,beam_gap_to_render_layer_cm,peer_gap_cm,beam_gap_to_simple_and_terrain_cm,capsule_gap_all_visuals_cm',out)]:
    with (home/(name+'.csv')).open('w',newline='') as fp:
        writer=csv.writer(fp)
        writer.writerow(title.split(','))
        writer.writerows(values)
