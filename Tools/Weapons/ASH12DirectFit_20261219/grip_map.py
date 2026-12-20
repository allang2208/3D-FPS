import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from handfit import *
from shapes import load,withgrip
def chart():
    for i in (1,2):
        parts=load(i)
        for k,tag in zip(handles,['angled_foregrip1','canted_foregrip2','vertical_foregrip3','tactical_vertical_foregrip3','prism_handstop0']):
            p,t=ref(i,tag);a,b=clip(p,t,[-20,-110,-65],[20,99,-40])
            S=tree(a,b);row=[]
            for alpha in [0.,.25,.5,.75,.97,1.,1.08,1.4]:
                v,f=withgrip(parts,k,alpha);q,r=clip(v,f,[-26,-110,-77],[27,110,-32]);H=tree(q,r)
                row.append((len(H.overlap(S)),round(near(H,a),3)))
            print(i,k,row,flush=True)
if __name__=='__main__':chart()
