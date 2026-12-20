"""Use the Direct R3 upper bodies and the actual channel generator. Save local trial geometry only."""
from pathlib import Path
import sys,numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from fitlib import *
from hands import *
sys.path.append(str(Path(__file__).resolve().parents[1]/'RailLock_20261219/Direct_R3'))
import forge
plans=json.loads((w/'trial_sections.json').read_text())
forge.blank();forge.mat=forge.trim_material();forge.collection=forge.bpy.context.collection
report={}
for i,n in [(0,'factory')]:
    r={};u={}
    H={g:[tree(*surface(i,g,x)) for x in ['skin','gloves']] for g in hands}
    G={g:geo(i,g) for g in grips};gtrees={k:tree(*a) for k,a in G.items()}
    for m in ['top']:
        M,origin,_,_=settings(i,m)
        for tag in ['RL','BL','FL']:
            key=n+'_'+m+'_'+tag
            v,t=rig(i,tag,m)
            A=tree(v,t)
            forge.pieces=[]
            shape=dict(station=n,kind=tag,half=11.55,start=-32.,end=32.,inset=[(j-1.4,j+1.4,-1.71) for j in (-14.33,4.78,14.35)],walls=[-3.42,-3.42],crest=0.)
            forge.shell(key,shape)
            q,g,_,_=forge.collect()
            p,f=fetch(tag+'_bare')
            p=p@M.T+origin;q=q@M.T+origin
            d=solve(q,g,v,t,M[:,0],.075)
            if d==None:raise RuntimeError(key+' bracket')
            q+=(d+.00022)*M[:,0];p+=(d+.00022)*M[:,0]
            P=np.vstack([p,q]);T=np.vstack([f,g+len(p)])
            B=tree(P,T)
            np.savez(w/(key+'.npz'),p=P,f=T,base=len(f))
            row=dict(shift_mm=d,host_hits=len(A.overlap(B)),landed=bool(A.overlap(tree(q-.001*M[:,0],g))),grip_hits={k:len(B.overlap(o)) for k,o in gtrees.items()})
            row['hand_hits']={h:[len(H[h][j].overlap(B)) for j in [0,1]] for h in hands}
            row['grip_sample']=round(min(near(B,x[0]) for x in G.values()),4)
            win={k:z for k,z in row['hand_hits'].items() if any(z)}
            print(key,'offset',d,'host',row['host_hits'],row['landed'],'grips',sum(row['grip_hits'].values()),row['grip_sample'],'hands',win,flush=True)
            r[m+'_'+tag]=row;u[m+'_'+tag]=(B,P)
            row['to_sight_axis_mm']=round(82.5-float(P[:,2].max()),3)
            print(tag,'axis',row['to_sight_axis_mm'],flush=True)
(out/'top_trial.json').write_text(json.dumps(r,indent=2))
