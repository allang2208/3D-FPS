from common import *
from profiles import field
plan={}
for i,n in enumerate(names):
    for m in modes(i):
        M,origin,width,depth=settings(i,m)
        for tag in ['RL','BL','FL']:
            v,t=rig(i,tag,m);v=(v-origin)@M
            leg=29.4 if m!='under' else 29.8
            y=np.arange(-leg,leg,.1);z=np.arange(-width-2,width+2,.1)
            X=field(v,t,y,z)
            ridge=X[abs(z)<5.2].max(0)
            top=float(X[abs(z)<11].max())
            vals=[];edges=np.flatnonzero(np.diff(np.r_[0,((ridge<top-.55)&(y>-leg+1.3)&(y<leg-1.3)).astype(int),0]))
            for a,b in edges.reshape(-1,2):
                l=y[a]+.53;r=y[b-1]-.53
                if r-l<1.4:continue
                floor=max(-depth+.3,float(ridge[(y>l-.25)&(y<r+.25)].max())-top+.138)
                if floor<-.62:vals.append([round(l,2),round(r,2),round(floor,2)])
            if len(vals)>3:vals=[vals[0],vals[len(vals)//2],vals[-1]]
            cheeks=[max(-depth,float(X[z*s>width-.2].max())-top+.11) for s in (-1,1)]
            key=n+'_'+m+'_'+tag;plan[key]=dict(station=n,kind=tag,half=width,start=-leg,end=leg,inset=vals,walls=cheeks,crest=0.)
            print(key,round(top,3),np.round(cheeks,3),len(vals))
(w/'trial_sections.json').write_text(json.dumps(plan,indent=2))
