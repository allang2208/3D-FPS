from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from handfit import *
spec=json.loads((batch/'placements.json').read_text())
names=dict(zip(handles,['angled_foregrip1','canted_foregrip2','vertical_foregrip3','tactical_vertical_foregrip3','prism_handstop0']))
def hand(i,g,kind):
    if not i and g=='base':return get(w/f'tight0_{kind}.npz')
    d=np.load(root/'Work/ASH12_Oden_Game_20261218/SupportR2/Contact'/f"{['OT','EX','RL'][i]}_{g}.npz")
    q=d[kind].reshape(-1,3)*[-10,10,10]+[0,-295,82.5]
    return q,np.arange(len(q)).reshape(-1,3)
def asset(k):return fixture(batch/'SavedLOD0'/(k+'.bin'))[:2]
def runtime(i,s):
    return np.eye(3) if (i,s)==(2,2) else profile(i,s)
def game(i,s,name):
    p,t=raw(batch/'Game'/f'ue_ash12__{i}_{s}'/(name+'.bin'))
    return p@runtime(i,s).T+spec[f'ASH12_{i}_{s}_RL']['offset_mm'],t
def geom(i,k):
    if k=='base':return ref(i,'receiver')
    if not i:return ref(i,names[k])
    v,f=asset(f'G{i}_'+k)
    return np.c_[.439-v[:,1],v[:,0]+(25. if k=='angled' else 5.),v[:,2]-57.765],f
def register(i):
    a,f=game(i,2,'receiver');b,f=game(i,1,'receiver')
    a=a[::11];b=b[::11]
    ca=a.mean(0);cb=b.mean(0);u,_,vt=np.linalg.svd((a-ca).T@(b-cb))
    R=u@vt;delta=cb-ca@R
    print('side2',i,(R-np.eye(3)).round(8),delta,'err',abs(a@R+delta-b).max())
    return R,delta
def measure(use_game=False):
    results={}
    for i in range(3):
        def obj(k):return game(i,1,'receiver' if k=='base' else names[k]) if use_game else geom(i,k)
        H=tree(*clip(*obj('base'),[-110,-157,-150],[110,247,145]))
        if use_game:Q,delta=register(i)
        R=None;rail=[]
        if i:
            v,f=asset(f'Rail_{i}')
            p=np.c_[-v[:,1],v[:,0],v[:,2]]
            if use_game:p,f=game(i,1,'fixed_rail')
            R=tree(p,f)
            for s in range(1,3 if i==1 else 2):
                D=profile(i,s)[:,0]
                t=f[((p[f]@D)>0).all(1)]
                rail.append([len(tree(p,t).overlap(H)),bool(tree(p-D*.001,t).overlap(H))])
        sections={};mods={};pairs={}
        for s in (1,2):
            D=profile(i,s)[:,0]
            for device,tag in tags.items():
                k=f'ASH12_{i}_{s}_{tag}';v,t=asset(k)
                p=v@runtime(i,s).T+spec[k]['offset_mm']
                if use_game:
                    p,t=game(i,s,device)
                    if s==2:p=p@Q+delta
                m=tree(p,t);mods[s,tag]=m
                seat=R if key(i,s) else H
                sections[str(s)+tag]=[len(m.overlap(H)),len(m.overlap(R)) if R else 0,bool(tree(p-D*.001,t).overlap(seat))]
        for a in tags.values():
            for b in tags.values():pairs[a+b]=len(mods[1,a].overlap(mods[2,b]))
        print(i,rail,sections,sum(pairs.values()),flush=True)
        grips={}
        for g in ['base']+handles:
            U=H if g=='base' or i==0 else tree(*get(old/f"assembly_{i}___{g.replace('tactical_','')}.npz"))
            G=None;d=dict(plate=len(R.overlap(U)) if R else 0,body=sum(len(m.overlap(U)) for m in mods.values()))
            if g!='base':
                p,t=obj(g);G=tree(p,t)
                d.update(seat=[len(G.overlap(U)),bool(tree(p+[0,0,.001],t).overlap(U))],grip=sum(len(m.overlap(G)) for m in mods.values())+(len(R.overlap(G)) if R else 0))
                if not any(d['seat']):d['near']=round(near(U,p),5)
            for kind in ['skin','gloves']:
                q,r=hand(i,g,kind);A=tree(q,r)
                d[kind]=[len(A.overlap(U)),len(A.overlap(G)) if G else None,len(A.overlap(R)) if R else 0,sum(len(A.overlap(m)) for m in mods.values())]
            grips[g]=d
            print(i,g,d,flush=True)
        results[i]=dict(rail=rail,sections=sections,pairs=pairs,grips=grips)
    (batch/('game_fit.json' if use_game else 'fit.json')).write_text(json.dumps(results,indent=2))
if __name__=='__main__':measure()
