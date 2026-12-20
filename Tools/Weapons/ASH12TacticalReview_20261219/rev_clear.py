from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from rev_model import *
def new(key,kind):
    data=np.load(rev/f'{key}_{kind}.npz')
    return data['p'],data['f']
def gripmesh(i,g):
    if not g:
        v,f=geo(i)
        return crop(v,f,[-120,-130,-144],[99,239,139])
    return fetch(f'assembly_{i}___{gripkey(g)}')
def old(i,s):
    p,t=fetch(f'{i}_laser_side{s}')
    if i==1 and s==2:p=p+[0.,0.,4.]
    return p,t
def full(x,y):
    return np.vstack((x[0],y[0])),np.vstack((x[1],y[1]+len(x[0])))
data={}
for i in ([1,2] if __name__=='__main__' else []):
    G={g:tree(*geo(i,g)) for g in grips}
    H={g:[tree(*surface(i,g,k)) for k in ('skin','gloves')] for g in hands}
    casings={g:tree(*gripmesh(i,g)) for g in ['']+grips}
    nominees={}
    for key in (['EX_L','EX_R'] if i==1 else ['RL_L','RL_Nose']):
        sign=layouts[key][1];station=new(key,'rail');p,t=station;A=tree(p,t)
        baseline=tree(*old(i,1 if sign>0 else 2))
        previous=tree(*fetch(f'cover_{i}_'+('laser' if i==1 else '')))
        rec={'old_rail_pairs':len(previous.overlap(baseline)),'rail':{},'devices':{}}
        for g,V in casings.items():
            rec['rail'][g or 'bare']={'crossings':len(V.overlap(A)),'touches':bool(V.overlap(tree(p-[sign*.001,0.,0.],t)))}
        for kind in ['RL','BL','FL']:
            device=new(key,kind);v,f=device
            C=tree(v,f);q=full(station,device);combo=tree(*q)
            nominees[key+'_'+kind]=(combo,q[0])
            row=dict(skin_pairs={g or 'bare':len(C.overlap(V)) for g,V in casings.items()},
                cheek_pairs=len(C.overlap(A)),landed=bool(A.overlap(tree(v-[sign*.001,0.,0.],f))),
                grips={g:len(combo.overlap(T)) for g,T in G.items()},
                hands={g:[len(combo.overlap(T)) for T in arms] for g,arms in H.items()})
            gp,_=surface(i,'base')
            row['glove_mm']=round(min(near(combo,gp[::3]),near(H['base'][1],q[0])),3)
            row['clear']=not any(row['skin_pairs'].values()) and not any(row['grips'].values()) and not any(any(x) for x in row['hands'].values()) and not row['cheek_pairs'] and row['landed']
            rec['devices'][kind]=row
        print(key,rec['old_rail_pairs'],rec['rail'],[(k,j['clear'],j['glove_mm']) for k,j in rec['devices'].items()],flush=True)
        data[key]=rec
    if i==2:
        for tag in ['RL','BL','FL']:
            p,t=fetch('rose_under_'+tag);nominees['under_'+tag]=tree(p,t),p
    for key in (['EX_L'] if i==1 else ['RL_L','RL_Nose']):
        other='EX_R' if i==1 else 'under'
        pairings={}
        for a in ['RL','BL','FL']:
            for b in ['RL','BL','FL']:
                T,p=nominees[key+'_'+a];J,q=nominees[other+'_'+b]
                pairings[a+'_'+b]=[len(T.overlap(J)),round(min(near(T,q[::8]),near(J,p[::8])),2)]
        data[key]['dual']=pairings
        print(key,'dual',sum(x[0] for x in pairings.values()),min(x[1] for x in pairings.values()),flush=True)
    (result/'clearance.json').write_text(json.dumps(data,indent=2))
