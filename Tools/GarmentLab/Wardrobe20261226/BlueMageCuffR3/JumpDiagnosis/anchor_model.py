"""Rigid translation control, in cm. No UE launch or asset writes.
Only the existing secondary-motion spring is modeled. Not the final WPO.
"""
from math import exp,ceil,sqrt,pi
from pathlib import Path
import csv
import numpy as np

def run(up,rate,share):
    # Fixed forearm copied from a recorded first-person pose.
    dt=1./rate
    n=max(1,min(12,ceil(dt*120)))
    h=dt/n
    omega=2*pi*2.65
    speed=offset=vel=z=0.
    peak=delta=0.
    hits=0
    r=sqrt(1-up**2)
    for i in range(1,int(rate*.3)+1):
        t=dt*i
        newz=650*t-499.8*2*t*t
        raw=share*(newz-z)/dt
        z=newz
        filtered=speed+(raw-speed)*(1-exp(-28*dt))
        acc=max(-2400,min(2400,(filtered-speed)/dt))
        speed=filtered
        force=max(-1200,min(1200,(-.55*acc-.24*speed)*r))
        old=offset
        for _ in range(n):
            vel+=(force-omega*omega*offset-2*.56*omega*vel)*h
            offset+=vel*h
            if abs(offset)>1.15:
                hits+=1
                if offset*vel>0:vel=0.
                offset=max(-1.15,min(1.15,offset))
        peak=max(peak,abs(offset))
        delta=max(delta,abs(offset-old))
    return peak,delta,hits

if __name__=='__main__':
    root=Path(__file__).resolve().parents[5]
    with (root/'Work/BlueMageCuffR2/Final02/reload/pose.csv').open(encoding='utf8') as fp:
        q=next(csv.DictReader(fp))
    axis=np.array([float(q['hand_'+d])-float(q['elbow_'+d]) for d in 'xyz'])
    axis/=np.linalg.norm(axis)
    print('arm',axis)
    for rate in (30,45,60,75,90,120,144,165,240):
        dt=np.float32(1/rate)
        rem=np.float32(0)
        steps=[]
        sub=np.float32(1/120)
        for i in range(rate):
            rem=min(rem+dt,np.float32(12)*sub)
            n=0
            while rem>=sub:
                n+=1
                rem-=sub
            steps.append(n)
        print(rate,'fps','max abs spring, max delta cm, substeps at clamp',
            {weight:tuple(round(x,4)for x in run(axis[2],rate,weight)) for weight in (.35,.15,.0)},
            'fixed step pattern',steps[:12],'zero-step frames',steps.count(0))
