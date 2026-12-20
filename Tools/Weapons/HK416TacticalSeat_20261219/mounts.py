"""Unified local art-space mesh sources. All runs are offline, no actors or map mutation."""
from pathlib import Path
import json,numpy as np
proj=Path(__file__).resolve().parents[3]
def inputs(src,work):
    global base,tmp,old,rails,fitted,G,B,u1,gun
    base=src.parents[2]
    tmp=work
    old=src.parent/'Inputs'
    rails=base/'RedLaser_20261219/Game_R4/Rails'
    fitted=base/'M4TacticalSeat_20261219/Single_R1'
    frame=json.loads((proj/'SourceAssets/DualTactical20261008/HK416NativeRailCorrection/frames.json').read_text())
    G=np.array(frame['asset_to_gun']);B=np.array(frame['runtime_opposite_blender'])
    G[:3,3]*=1000;B[:3,3]*=1000
    B=np.diag([-1.,1.,-1.,1.]);B[:3,3]=[100.51646,0,-10.95754]
def npmesh(path):
    with np.load(path) as data:return data['p'].astype('d'),data['f'].astype('i')
def oldmesh(n):return npmesh(old/(n+'.npz'))
def raw(file):
    with file.open('rb') as f:
        n,i=np.fromfile(f,'<i4',2)
        return np.fromfile(f,'<f4',n*3).reshape(-1,3).astype('d'),np.fromfile(f,'<i4',i).reshape(-1,3)
def join(parts):
    V=[];F=[];i=0
    for p,f in parts:V.append(p);F.append(f+i);i+=len(p)
    return np.vstack(V),np.vstack(F)
def transform(p,m):return p@m[:3,:3].T+m[:3,3]
def mirror(x,y,z):return np.diag([x,y,z,1.])
def root(key):
    if key<3:return mirror(-1,-1,1)
    if key==4:return mirror(-1,1,-1)@G
    if key==6:return np.array([[0.,0.,-1.,0.],[0.,1.,0.,0.],[1.,0.,0.,0.],[0.,0.,0.,1.]])@G
    return G
def slot(key):
    return rails/(f'ue_m4a1__{key}_1' if key<3 else 'ue_hk416__0_1')
def gunmesh(key):
    if key<2 or key in (3,4):v,f=raw(slot(key)/'receiver.bin')
    if key==2:
        # Read the actual R6 export that was appended to the live energy skeleton.
        m=base/'M4EnergyAccelerator_20261213/Source/EnergyGame_R6/Export'
        t=np.array(json.loads((base/'M4FrostArcane_20261213/Contracts/m4_exact_contracts.json').read_text())['wpn_root_matrix_world'])
        parts=[]
        for path in m.glob('*.bin'):
            with path.open('rb') as fh:
                desc=json.loads(fh.readline());q=np.fromfile(fh,'f',3*desc['vertices']).reshape(-1,3)*[.01,-.01,.01]
                v=transform(q,np.linalg.inv(t))*1.e3;tri=np.fromfile(fh,'i',3*desc['triangles']).reshape(-1,3)
            parts.append((v,tri))
        v,f=join(parts)
    if key==5:
        tags=['silent_SH_Handguard_FrontCarbon','silent_SH_Handguard_RearCollar','silent_SH_Handguard_Details','silent_SH_Suppressor_Shell','silent_SH_Handguard_PulseFX','silent_SH_Suppressor_PulseFX','silent_Front_up_Rail_low']
        v,f=join([oldmesh(n) for n in tags]+[npmesh(tmp/'rail.npz')])
    if key==6:
        tags=['heavy_HH_SkeletalHandguard','heavy_HH_HydraulicHousing','heavy_HH_HydraulicPistons','heavy_HH_ThermalBarrelSleeve','heavy_HH_ThermalBarrelCore','heavy_HH_FactoryMuzzleBrake']
        v,f=join([oldmesh(n) for n in tags])
    return transform(v,root(key)),f
def hardware(key,tag):
    if key<3:
        q=tag+('_'+str(key)+'_1' if tag!='Light' else '1')
        v,f=npmesh(fitted/(q+'.npz'))
    else:
        prefix={'RL01':'red','BL01':'gold','Light':'light'}[tag]
        v,f=npmesh((tmp if tag=='Light' else old)/(prefix+('2' if key==4 else '1')+'.npz'))
    T=np.eye(4)
    if key==4:T=B
    if key<3:T=mirror(-1,1,-1)
    if key==6:T=np.array([[0.,0.,1.,0.],[0.,1.,0.,0.],[-1.,0.,0.,0.],[0.,0.,0.,1.]])
    return v,f,T
def initial(key,tag):
    n=['RL01','BL01','Light'].index(tag)
    if key<3:
        vec=[[[.680,7.96,149.31],[-.322,13.15,149.19],[-3.426,7.77,145.81]],[[.909,6.46,149.31],[-.100,11.65,149.19],[-3.198,4.67,145.81]],[[-2.586,-23.456,149.31],[-3.09,-19.157,149.8],[-6.56,-22.446,145.81]]][key][n]
        return np.array(vec)*[-1,1,1]
    if key in [3,4]:return np.zeros(3)
    sta=248.23 if tag=='Light' else 233.9
    if key==5:return np.array([34.34-31.59,186-sta,81.1-79.13])
    return np.array([-46.8-31.59,295-sta,-79.13])
def start(key,tag):
    v,f,T=hardware(key,tag)
    P=root(key)
    x=transform(v,G) if key==6 else transform(v,P@T)
    target=x.mean(0)+initial(key,tag)
    T[:3,3]+=np.linalg.solve(P[:3,:3],target-transform(v,P@T).mean(0))
    return v,f,T
def adjust(key,T,offset):
    m=T.copy();m[:3,3]+=np.linalg.solve(root(key)[:3,:3],offset)
    return m
def posed(key,v,T):return transform(v,root(key)@T)
labels=['M4','Frost','Energy','HK1','HK2','Silent','Heavy']
devices=['RL01','BL01','Light']
