"""Measure saved guard positions and the opening pounce on the ruined map, in cm."""
from lodge_grid import *
import re,sys
code=Path("Source/FPSGAME/WorldGeneration/FishingCabinQuestSubsystem.cpp").read_text("utf-8-sig")
b=code.split("namespace HunterLodgeEncounter",1)[1].split("FPost Posts[] = {",1)[1].split("};",1)[0]
post=[tuple(map(float,row)) for row in re.findall(r"\{\s*([-\d.]+),\s*([-\d.]+),\s*([-\d.]+)f,\s*([\d.]+)\s*\}",b)]
assert len(post)==4
if len(sys.argv)>1 and sys.argv[1]=='trial':
    post=[tuple(map(float,p.split(','))) for p in sys.argv[2:]]
def bound(i):return math.hypot(94,76) if i==3 else math.hypot(70,70)
rows=[]
for i,(x,y,yaw,shift) in enumerate(post):
    half,front,rear,body=(76,94,76,34) if i==3 else (70,70,70,44)
    fx,fy=math.cos(math.radians(yaw)),math.sin(math.radians(yaw))
    zz=terrain(x,y)
    u,v=np.meshgrid(np.arange(-rear,front+3,4),np.arange(-half,half+2,4))
    rise=float(np.max(terrain(x+fx*u-fy*v,y+fy*u+fx*v)-zz))
    turn=float(margin(x,y))-bound(i)-shift
    solid=float(passage(x,y))-bound(i)-shift
    gap=min(math.hypot(x-b,y-c)-bound(i)-bound(k)-shift-r for k,(b,c,_,r) in enumerate(post) if k!=i)
    exits=0
    for d in range(8):
        a=math.radians(yaw+45*d);t=np.arange(0,136,5)
        xx=x+math.cos(a)*t;yy=y+math.sin(a)*t
        if np.min(passage(xx,yy))>body+10 and np.max(np.abs(terrain(xx,yy)-zz))<=48:exits+=1
    row=[i,int(x),int(y),yaw,round(float(zz),1),int(shift),round(turn,1),round(solid,1),round(gap,1),round(rise,1),exits]
    print(*row); rows.append(row)
x,y,yaw,shift=post[3]
dx,dy=math.cos(math.radians(yaw)),math.sin(math.radians(yaw))
dist=np.arange(0,1201,5)
xs=x+dist*dx;ys=y+dist*dy;zg=terrain(xs,ys)
gap=passage(xs,ys)-65-7.08-2.5-shift
peer=min(math.hypot(px-x-dx*t,py-y-dy*t)-bound(idx)-r-65-shift for idx,(px,py,_,r) in enumerate(post[:3]) for t in dist)
pus=min(math.hypot(px-x-dx*t,py-y-dy*t)-145-r-65-shift for px,py,_,r in post[:3] for t in dist)
print('lane minimum gap, peer, stationary pus margin, rise:',*[round(float(n),1) for n in (gap.min(),peer,pus,np.max(np.abs(zg-zg[0])))])
lane_data=list(zip(dist,xs,ys,zg,gap))
# Simulate the authored 16 straight sweep sections of the 0.65 s parabola.
# Sample column spans every <=5 cm; a 50 cm radius slightly exceeds the 46 cm
# lodge-only collision capsule, with the full half-height instead of rounded caps.
def arc(distance,heading):
    a=math.radians(heading)
    u=np.linspace(0,1,16*16+1)
    xx=x+np.cos(a)*u*distance;yy=y+np.sin(a)*u*distance
    levels=terrain(xx,yy)
    t=np.linspace(0,1,17)
    curve=np.interp(u,t,0.5*980*.65**2*t*(1-t))
    height=levels[0]+87+(levels[-1]-levels[0])*u+curve
    cx=ix(xx);cy=jy(yy)
    blocked=np.zeros_like(xx,dtype=bool)
    for j in range(-7,8):
        for k in range(-7,8):
            tx=cx+k;ty=cy+j
            nearby=(x0+10*tx-xx)**2+(y0+10*ty-yy)**2<=(50+7.08)**2
            if not np.any(nearby):continue
            bottom=(height-84-z[ty,tx])
            top=bottom+168
            lo=np.clip(np.floor(bottom/10),0,62).astype('u8')
            hi=np.clip(np.floor(top/10),0,62).astype('u8')
            bits=(np.left_shift(np.uint64(1),hi+np.uint64(1))-np.uint64(1)) & ~(np.left_shift(np.uint64(1),lo)-np.uint64(1))
            blocked|=nearby&((flight[ty,tx]&bits)!=0)
    v=np.arange(0,360,45)*math.pi/180
    rim=np.max(np.abs(terrain(xx[-1]+64*np.cos(v),yy[-1]+64*np.sin(v))-levels[-1]))
    clear=float(passage(xx[-1],yy[-1]))-65-7.08-shift
    row=[distance,heading,round(float(xx[-1]),1),round(float(yy[-1]),1),round(float(levels[-1]-levels[0]),1),round(float(rim),1),round(clear,1),int(blocked.sum()),round(float(np.max(curve)),1)]
    return row
arcs=[arc(d,yaw) for d in [188,320,500,700,900,993,1050,1125]]
print('arcs',arcs)
if len(sys.argv)==1:
    # Include short hops and near-maximum lead projections between the reference distances.
    full_range=[arc(d,yaw) for d in sorted(set(range(180,1126,5)) | {188,993})]
    with (home/'PounceRange.csv').open('w',newline='') as fp:
        wr=csv.writer(fp)
        wr.writerow('travel,yaw,x,y,dz,support_dz,landing_gap,obstructed_samples,arc_rise'.split(','))
        wr.writerows(full_range)
    print('range',len(full_range),'max support delta',max(row[5] for row in full_range),
        'min gap',min(row[6] for row in full_range),'obstructed',sum(row[7]>0 for row in full_range))
    for file,title,items in [('Posts','id,x,y,yaw,z,shift,turn_gap,solid_gap,peer_gap,rise,exits',rows),('Opening','distance,x,y,z,gap',lane_data),('Pounce','travel,yaw,x,y,dz,support_dz,landing_gap,obstructed_samples,arc_rise',arcs)]:
        with (home/(file+'.csv')).open('w',newline='') as fp:
            writer=csv.writer(fp)
            writer.writerow(title.split(','))
            writer.writerows(items)
