"""Geometry-only alternative for the handguards. No packages are edited."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from fitlib import *
from hands import *
sys.path.append(str(Path(__file__).resolve().parents[1]/'RailLock_20261219/Direct_R3'))
import forge as a
bpy=a.bpy
rev=w/'RailRevision';result=out/'RailRevision'
# The original equipment side slots must be off, including the old side recess morphs.
layouts={'EX_L':(1,1,55.75,12.1,27.962,7.55),'EX_R':(1,-1,55.75,12.1,27.262,7.55),
         'RL_L':(2,1,43.5,12.7,27.45,6.74),'RL_Nose':(2,1,142.,-26.05,28.94,6.15)}
def layout(key):
    i,s,y,z,d,h=layouts[key]
    return np.diag([s,1.,s]),np.array([s*d,y,z])
def base_shape(key):
    i,s,y,z,d,h=layouts[key]
    if i==1:
        absolute=[(28.05,13.77),(29.63,12.19),(33.54,12.19),(42.38,6.45),(80.87,6.45),(83.45,9.03),(83.45,15.21),(81.23,17.43),(30.31,17.43),(28.05,15.17)]
        return [(u-y,(v-z)*s) for u,v in absolute]
    return a.poly(0,0,55.64,10.84 if key=='RL_L' else 10.42,1.92)
def plate(key):
    i,s,y,z,d,h=layouts[key]
    poly=base_shape(key)
    # Single rail casting: swept root follows the solid upper shoulder and clears the sloping cuts.
    a.slab('Contour-matched flat foot',poly,0.,1.83,0,.185)
    a.slab('Rail neck',a.poly(0,0,53.6,10.12,1.72),1.72,2.13,1,.12)
    for j in range(-2,3):
        cy=j*9.52
        xz=[(1.91,-h+.94),(2.84,-h),(3.39,-h),(5.11,-h+1.63),(5.11,h-1.63),(3.39,h),(2.84,h),(1.91,h-.94)]
        a.form('Tooth '+str(j+3),[(cy-2.42,xz),(cy+2.42,xz)],1,.122,along=True)
    for sign in (-1,1):
        y0=sign*24.09
        z0=1.84*s if i==1 and sign==-1 else 0.
        a.slab('Recess',a.circ(y0,z0,2.11),2.02,2.25,4,.071)
        a.form('Countersunk collar',[(x,a.circ(y0,z0,rad)) for x,rad in [(2.1,1.98),(2.38,1.87),(2.5,1.55),(2.33,1.31),(2.1,1.31)]],3,0,loop=True)
        a.slab('Head',a.circ(y0,z0,1.26),2.2,2.37,0,.05)
        a.slab('Drive',a.circ(y0,z0,.7,6),2.36,2.41,4,.014)
    return poly
def mesh_export(key,part,P,F,base_count=None):
    np.savez(rev/(key+'_'+part+'.npz'),p=P,f=F,base=base_count or 0)
def assembly(key):
    i,s,y,z,d,h=layouts[key]
    a.blank();a.mat=a.trim_material();a.collection=bpy.context.collection;a.pieces=[]
    M,o=layout(key);axis=M[:,0]
    interval=plate(key);p,t,_,_=a.collect()
    p=p@M.T+o
    v,f=fetch(f'assembly_{i}___angled')
    delta=solve(p,t,v,f,axis,.1)
    p+=axis*(delta+.00034)
    mesh_export(key,'rail',p,t)
    result=dict(shift=delta,contact_polygon=[[round(y+u,4),round(z+r*s,4)] for u,r in interval],contact_x=d+delta+.00034)
    A=tree(p,t)
    for tag in ('RL','BL','FL'):
        a.pieces=[]
        params=dict(station='ASH12',kind=tag,start=-22.32,end=22.32,half=h+.44,walls=[-3.33,-3.33],crest=0.,inset=[[c-1.74,c+1.74,-2.76] for c in (-14.28,4.76,14.28)])
        a.shell(key+'_'+tag,params)
        q,g,_,_=a.collect()
        v,f=fetch(tag+'_bare')
        start=o+axis*(delta+5.11+.00034)
        q=q@M.T+start
        v=v@M.T+start
        snap=solve(q,g,p,t,axis,.14)
        q+=axis*(snap+.00026);v+=axis*(snap+.00026)
        Q=np.vstack([v,q]);G=np.vstack([f,g+len(v)])
        mesh_export(key,tag,Q,G,len(f))
        result[tag]=dict(snap=snap,pairs=len(A.overlap(tree(Q,G))),connected=bool(A.overlap(tree(q-axis*.001,g))))
    return result
if __name__=='__main__':
    data={}
    for k in layouts:
        data[k]=assembly(k);print(k,data[k],flush=True)
    (result/'concept.json').write_text(json.dumps(data,indent=2))
