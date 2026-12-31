"""Measure the 30 actual camp anchors against the serialized un-restored sites.
Run from the project root after the queued OutpostGuardSurvey commandlet.
Distances in cm. No changes to the game data or map packages.
"""
import math,re,sys,csv
from pathlib import Path
import numpy as np

folder=Path(__file__).resolve().parents[2] / "Work" / "SteamWorkshopQuest_20261231"
src=Path("Source/FPSGAME/WorldGeneration")
def positions(site):
    if site in ("LumberMill","Quarry"):
        text=(src/(site+"QuestSubsystem.cpp")).read_text("utf-8-sig").split(" GarrisonSlots[",1)[1].split("};",1)[0]
        rows=re.findall(r"FVector\(\s*([-\d.]+),\s*([-\d.]+),\s*0.0\),\s*([-\d.]+)f",text)
        rows=[tuple(map(float,e)) for e in rows]
        if site=="Quarry":
            return [(-48400-y,29000+x,yaw+90) for x,y,yaw in rows]
        return [(15400+x,6200+y,yaw) for x,y,yaw in rows]
    text=(src/"FishingCabinQuestSubsystem.cpp").read_text("utf-8-sig").split("namespace "+site+"Encounter",1)[1].split("Positions[] = {",1)[1].split("};",1)[0]
    return [(float(x),float(y), (118 if i>=7 else 123) if site=="SteamWorkshop" else (26 if i==6 else 18)) for i,(x,y) in enumerate(re.findall(r"{\s*([-\d.]+),\s*([-\d.]+)}",text))]

def body(site,i):
    if site in ("LumberMill","Quarry"):
        return (305,233,150,124,195) if i==6 else (116,93,57,34,135)
    return (74,74,74,40,135) if (site=="SteamWorkshop" and i==8) or (site=="FishingCabin" and i==6) else (62,62,62,34,135)

class Grid:
    def __init__(self,site):
        self.site=site
        self.anchors=positions(site)
        assert len(self.anchors)==(9 if site=="SteamWorkshop" else 7)
        maps=folder/"Survey"
        head=(maps/(site+".csv")).read_text("utf-8-sig")
        self.x0,self.y0,self.w,self.h,self.step,n,tri,missing=map(int,head.split(','))
        raw=(maps/(site+".bin")).read_bytes()
        self.z=np.frombuffer(raw,'<f4',self.w*self.h).reshape(self.h,self.w)
        self.mask=np.frombuffer(raw,'u1',offset=self.w*self.h*4).reshape(self.h,self.w).copy()
        assert n>0 and tri>0 and self.step==10
        self.mask[[0,-1],:]=255
        self.mask[:,[0,-1]]=255
        self.cx,self.cy=None,None
        print(site,head,"blocked %.1f%%"%(np.count_nonzero(self.mask)*100/self.mask.size))

    def area(self,x,y,r):
        xs=max(0,round((x-self.x0-r)/10))
        ys=max(0,round((y-self.y0-r)/10))
        j,i=np.nonzero(self.mask[ys:ys+r//5+2,xs:xs+r//5+2])
        return (xs+i)*10+self.x0-x,(ys+j)*10+self.y0-y,self.mask[ys+j,xs+i]

    def height(self,x,y):
        return float(self.z[round((y-self.y0)/10),round((x-self.x0)/10)])

    def assess(self,i,p,anchors=None,fast=False):
        x,y,yaw=p
        front,rear,width,r,reach=body(self.site,i)
        if anchors is None: anchors=self.anchors
        d=math.radians(yaw)
        c,s=math.cos(d),math.sin(d)
        xy=self.area(x,y,650 if front>200 else 410)
        dx,dy,t=xy
        u=dx*c+dy*s
        v=dy*c-dx*s
        dd=np.hypot(np.maximum(np.maximum(0,u-front),-rear-u),np.maximum(0,np.abs(v)-width))
        margin=float(dd.min(initial=270))-7.08
        if fast and margin<32:return None
        flag=int(np.bitwise_or.reduce(t[dd<7.08],initial=0))
        z=self.height(x,y)
        offsets=[(c*front*.64,s*front*.64),(-c*rear*.64,-s*rear*.64),(-s*r*.8,c*r*.8),(s*r*.8,-c*r*.8)]
        foot=max(abs(z-self.height(x+a,y+b)) for a,b in offsets)
        safe=all(abs(z-self.height(x+a,y+b))<min(38,max(16,math.hypot(a,b)*.44)) for a,b in offsets)
        exits=0
        for k in range(8):
            a=d+math.pi/4*k
            nx,ny=math.cos(a),math.sin(a)
            if abs(self.height(x+reach*nx,y+reach*ny)-z)>48:continue
            dist=np.clip(dx*nx+dy*ny,0,reach)
            if not np.any((dx-nx*dist)**2+(dy-ny*dist)**2 < (r+7.08)**2):
                exits+=1
        # True separation between oriented footprints via the separating axes.
        gap=1e7
        for j,(ox,oy,ang) in enumerate(anchors):
            if j==i:continue
            f2,b2,w2,_,_=body(self.site,j)
            ca,sa=math.cos(math.radians(ang)),math.sin(math.radians(ang))
            xx=x+c*(front-rear)/2-ox-ca*(f2-b2)/2
            yy=y+s*(front-rear)/2-oy-sa*(f2-b2)/2
            sep=max(abs(xx*nx+yy*ny)-abs(nx*c+ny*s)*(front+rear)/2-abs(-nx*s+ny*c)*width-abs(nx*ca+ny*sa)*(f2+b2)/2-abs(-nx*sa+ny*ca)*w2 for nx,ny in ((c,s),(-s,c),(ca,sa),(-sa,ca)))
            gap=min(gap,sep)
        # Sweep the farthest corner through 360 degrees, at the same centre.
        # No farther than half the sampled square, so capped lower bounds hold.
        pivot=float(np.hypot(dx,dy).min(initial=645 if front>200 else 405))-7.08-math.hypot(front,width)
        return [x,y,yaw,round(z,1),round(margin,1),flag,round(foot,1),round(gap,1),exits,round(pivot,1), bool(safe and margin>0 and exits>=2 and gap>0)]

    def suggest(self,i,r=480):
        x,y,yaw=self.anchors[i]
        best=(-1e6,None)
        for xx in range(-r,r+1,30):
            for yy in range(-r,r+1,30):
                if xx*xx+yy*yy>r*r:continue
                for angle in ([0,30,-30,60,-60,90] if body(self.site,i)[0]>200 else [0]):
                    v=self.assess(i,(x+xx,y+yy,yaw+angle),fast=True)
                    if not v or not v[-1] or v[7]<70 or v[9]<16:continue
                    score=min(85,v[9])*.68+min(105,v[4])+min(130,v[7])*.38+min(6,v[8])*16-v[6]*2-math.hypot(xx,yy)*.20-abs(angle)*.14
                    if score>best[0]:best=score,v
        return best[1]

if __name__=="__main__":
    label=sys.argv[1]
    with (folder/(label+".csv")).open("w",encoding="utf-8-sig",newline="") as file:
        w=csv.writer(file)
        w.writerow(["camp","slot","x","y","yaw","z","body_margin_cm_lower_bound_capped_262","blocked_flags","foot_delta","peer_separation","exits","turn_margin_cm_lower_bound","clear"])
        for name in ("LumberMill","Quarry","FishingCabin","SteamWorkshop"):
            g=Grid(name)
            for i,p in enumerate(g.anchors):
                a=g.assess(i,p)
                w.writerow([name,i]+a)
                print(i,*a)
                if 'suggest' in sys.argv and (not a[-1] or a[4]<48 or a[7]<70 or a[8]<4 or a[9]<26):
                    print("    ->",g.suggest(i))
