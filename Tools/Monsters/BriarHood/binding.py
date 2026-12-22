"""BriarHood. Centimetres, glTF (+Y up, +Z forward). All lengths are in model space."""
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation as R
from scipy.sparse import coo_matrix,diags
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree
from scipy.optimize import least_squares
import shapely
import trimesh as tm
from surface import load,unit

V=lambda *a:np.array(a,float)
X=lambda a:R.from_euler('x',a,degrees=True).as_matrix()
Y=lambda a:R.from_euler('y',a,degrees=True).as_matrix()
Z=lambda a:R.from_euler('z',a,degrees=True).as_matrix()
def smooth(a,b,x):
    t=np.clip((x-a)/(b-a),0.,1.)
    return t*t*(3-2*t)
def mix(a,b,q):
    return a+(b-a)*q
def shortest(a,b):
    x=unit(a);y=unit(b)
    axis=np.cross(x,y)
    return R.from_rotvec(axis*(np.arctan2(np.linalg.norm(axis),x@y)/max(1e-10,np.linalg.norm(axis)))).as_matrix()

SIDES=[(1,'_l'),(-1,'_r')]
FINGERS=['index','middle','ring','pinky']
PIV=V(-4.14,5.44,-1.04)
SCALE=.74
REST=V(0,40,89)
ANCHORS={'tether':(-1,[-22.8,-45.6,5.5]),'blade_chain':(-1,[13,23,-1.6]),'ring_chain':(1,[37.5,-89.8,-2])}

def stock(point):
    return REST+SCALE*(np.array(point)-PIV)

def grip(side):
    return stock([side*28.48-4.48,-60.,-1.94])
def shaft(side):
    return unit(V(-side*.305,1,.006))
def skeleton():
    bones={}
    def put(n,p,a,b):
        bones[n]=(p,np.array(a,float),np.array(b,float))
    put('root','',[0,-100,0],[0,-91,0])
    put('pelvis','root',[0,-5,-3],[0,8,-3])
    put('spine_01','pelvis',[0,8,-3],[0,25,-3])
    put('spine_02','spine_01',[0,25,-3],[0,43,-4])
    put('spine_03','spine_02',[0,43,-4],[0,60,2])
    put('neck_01','spine_03',[0,60,2],[0,69,13])
    put('head','neck_01',[0,69,13],[0,94,20])
    put('cowl','head',[0,65,27],[0,49,31])
    put('belt_satchel','pelvis',[-25,5,10],[-29,-13,11])
    for s,k in SIDES:
        off=0 if s==1 else -2
        def side(n,p,a,b):
            put(n+k,p,V(s,1,1)*a,V(s,1,1)*b)
        side('clavicle','spine_03',[5,56,-3],[28,50,-5])
        side('bough','clavicle'+k,[19,65,-6],[34,79,-6])
        side('upperarm','clavicle'+k,[28,50,-5],[38,23,-5])
        side('lowerarm','upperarm'+k,[38,23,-5],[44+off,-6,6])
        side('lowerarm_twist','lowerarm'+k,[41+off*.5,8.5,.5],[44+off,-6,6])
        side('hand','lowerarm_twist'+k,[44+off,-6,6],[46+off,-19,9])
        for name,z,xx,yy,end in zip(FINGERS,[14.35,10.15,6.25,2.35],[45.5,47.5,48,47.6],[-18,-18,-17.7,-17],[-29.1,-30.,-28.8,-26.]):
            pts=[[xx+off,yy,z],[xx+off-1.1,yy+(end-yy)*.47,z+.15],[xx+off-3.6,yy+(end-yy)*.8,z+.45],[xx+off-6.2,end,z+.7]]
            for i in range(3):
                side(name+'_0'+str(i+1),'hand'+k if not i else name+'_0'+str(i)+k,pts[i],pts[i+1])
        side('thumb_01','hand'+k,[42+off,-10,10],[39.7+off,-14,14])
        side('thumb_02','thumb_01'+k,[39.7+off,-14,14],[38.4+off,-18,15.5])
        side('thumb_03','thumb_02'+k,[38.4+off,-18,15.5],[37.3+off,-22.5,15.9])
        side('thigh','pelvis',[14,-5,-3],[21,-46,5])
        side('calf','thigh'+k,[21,-46,5],[25,-83,-5])
        side('foot','calf'+k,[25,-83,-5],[28,-96,11])
        side('ball','foot'+k,[28,-96,11],[30,-96,21])
        side('apron','pelvis',[10,1,16],[11,-29,18])
        side('hem','apron'+k,[11,-29,18],[12,-56,17])
        side('coat','pelvis',[18,-1,-18],[24,-54,-23])
    put('shears','root',REST,REST+V(0,0,10))
    for s,k in SIDES:
        put('lever'+k,'shears',REST,grip(s))
        put('socket'+k,'lever'+k,grip(s),grip(s)+shaft(s)*6)
    for name,(s,pos) in ANCHORS.items():
        pt=stock(pos)
        put(name,'lever'+('_l' if s==1 else '_r'),pt,pt+(V(9,-3,0) if name=='ring_chain' else V(0,-13,0)))
    return bones

def hardware(v,faces):
    """Separate the links from fused straps by a narrow cut through their attachment."""
    from scipy.sparse.csgraph import maximum_flow,breadth_first_order
    pos,ix=np.unique(v.round(5),axis=0,return_inverse=True)
    x,y,z=pos.T
    f=ix[faces]
    e=np.vstack((f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]))
    n=len(pos);g=coo_matrix((np.ones(len(e),'i'),e.T),shape=(n+2,n+2)).tocsr()
    g=g+g.T
    def separate(seed,within):
        a=np.flatnonzero(seed);b=np.flatnonzero(~within&~seed)
        A=np.r_[a*0+n,b];B=np.r_[a,b*0+n+1]
        cap=g+coo_matrix((np.full(len(A),300,'i'),(A,B)),shape=g.shape).tocsr()
        residual=cap-maximum_flow(cap,n,n+1).flow
        residual.eliminate_zeros()
        flag=np.zeros(n+2,bool)
        flag[breadth_first_order(residual,n,return_predecessors=False)]=True
        return flag[ix]
    c1=separate((x>10)&(y<19)&(y>-5)&(x>12.-.5*(y+2)),(x>8)&(y<23.5)&(y>-10))
    c2=separate((x>-25.8)&(x<-17)&(y<-50)&(y>-78)&(z>3.3),
                (x>-27.1)&(x<-16)&(y<-44)&(y>-81)&(z>1))
    c3=separate((x>40.8)&(y<-82),(x>34)&(y<-82))
    return c1,c2,c3

def blade_halves(data):
    # Partition in the inter-blade plane, continuing around the curved forged shanks.
    # Interpolate UVs along each cut edge. Each side gets its own closed bearing face.
    v,f,uv,*maps=data
    c1,c2,c3=hardware(v,f)
    x,y,z=(v-PIV).T
    sd=z.copy()
    sd-=np.sign(x)*np.maximum(0,abs(x)-7)*smooth(2,15,y)*1.6
    sd-=np.sign(x)*smooth(19,28,y)*10
    sd+=np.sign(x)*smooth(-3,-12,y)*14
    sd+=np.sign(x)*np.maximum(0,abs(x)-6)*smooth(-1,-7,y)*1.2
    sd[c1|c2]=-2
    sd[c3]=2
    chain_map=np.zeros(len(v),'B')
    chain_map[c1]=1;chain_map[c2]=2;chain_map[c3]=3
    tree=cKDTree(v)
    sd[np.abs(sd)<1e-6]=1e-6
    cross=f[(sd[f].min(axis=1)<0)&(sd[f].max(axis=1)>0)]
    parts=[]
    for side,k in SIDES:
        whole=f[(sd[f]*side>0).all(axis=1)]
        ix,faces=np.unique(whole.ravel(),return_inverse=True)
        points=list(v[ix]);uvs=list(uv[ix]);faces=list(faces.reshape(-1,3))
        edges=[]
        for tri in cross:
            poly=[];ends=[]
            for a,b in zip(tri,np.roll(tri,-1)):
                if sd[a]*side>0:poly.append((v[a],uv[a]))
                if sd[a]*sd[b]<0:
                    fac=sd[a]/(sd[a]-sd[b])
                    p=mix(v[a],v[b],fac);poly.append((p,mix(uv[a],uv[b],fac)));ends.append(p)
            if len(ends)==2:edges.append(ends)
            start=len(points)
            for p,t in poly:points.append(p);uvs.append(t)
            for j in range(2,len(poly)):faces.append([start,start+j-1,start+j])
        edge=np.round(np.array(edges),5)
        lookup={tuple(a[:2]):a for a in edge.reshape(-1,3)}
        polys=shapely.get_parts(shapely.polygonize(shapely.linestrings(edge[:,:,:2])))
        metal_uv=uv[np.argmin(np.linalg.norm(v-V(-8,45,2),axis=1))]
        for poly in polys:
            if poly.area<.0001:continue
            for item in shapely.get_parts(shapely.constrained_delaunay_triangles(poly)):
                a=list(item.exterior.coords)[:3]
                if item.exterior.is_ccw==(side>0):a.reverse()
                start=len(points)
                for xy in a:
                    points.append(lookup[xy]);uvs.append(metal_uv+.00045*np.array(xy))
                faces.append([start,start+1,start+2])
        p=np.asarray(points);x,y,z=p.copy().T
        component=chain_map[tree.query(p)[1]]
        # Give the passing cutting faces a small running clearance, keeping the two original bolt heads.
        p[:,2]=np.where((y>1)&(component==0),PIV[2]+side*np.maximum(.06,(z-PIV[2])*side),z)
        line=V(side*28.48-4.48,-60,-1.94)
        axis=shaft(side); rel=p-line;along=rel@axis
        radial=rel-along[:,None]*axis
        # Turn down only the wrapped portion of the handles to fit the glove.
        grip_mask=smooth(-43,-49,y)*smooth(-74,-69,y)
        p-=radial*(grip_mask*.485)[:,None]
        names=np.full(len(p),'lever'+k,dtype='U22')
        if side==-1:
            # Separate the iron loop runs from the cord knots and hang them below the hand.
            r=stock(ANCHORS['tether'][1])
            chain=component==2
            names[chain]='tether'
            p[chain]+=radial[chain]*(grip_mask[chain,None]*.485)
            names[component==1]='blade_chain'
        else:
            names[component==3]='ring_chain'
        # Keep each cut link on one driver, including the cut rim of the hanging tab.
        f2=np.array(faces,'i')
        lbl=np.where(names[f2[:,0]]==names[f2[:,1]],names[f2[:,0]],names[f2[:,2]])
        pairs,idx=np.unique(np.stack((f2.ravel(),np.repeat(np.unique(lbl,return_inverse=True)[1],3)),axis=1),axis=0,return_inverse=True)
        parts.append((stock(p[pairs[:,0]]),idx.reshape(-1,3).astype('i'),np.asarray(uvs)[pairs[:,0]],np.unique(lbl)[pairs[:,1]]))
    a,b=parts
    return [np.vstack((a[0],b[0])),np.vstack((a[1],b[1]+len(a[0]))),np.vstack((a[2],b[2])),*maps],np.r_[a[3],b[3]]

def bind(model,bones):
    # Unify coincident positions for graph solving only. Do not collapse the delivered triangles or UVs.
    raw,faces=model[:2]
    v,back=np.unique(np.round(raw,4),axis=0,return_inverse=True)
    f=back[faces];size=len(v);idx=list(bones)
    e=np.unique(np.sort(np.vstack((f[:,[0,1]],f[:,[1,2]],f[:,[2,0]])),axis=1),axis=0)
    a,b=e.T
    d=np.linalg.norm(v[a]-v[b],axis=1)
    graph=coo_matrix((np.maximum(d,.01),(a,b)),shape=(size,size)).tocsr()
    graph=graph+graph.T
    x,y,z=v.T
    def geo(seed):
        return dijkstra(graph,indices=np.where(seed)[0],min_only=True)
    torso=geo((abs(x)<18)&(y>-10))
    arms=geo((abs(x)>37)&(y<10)&(y>-21))
    leg=geo(y<-70)
    w=np.zeros((size,len(idx)),np.float32)
    def set_weight(name,weight):w[:,idx.index(name)]+=weight
    with np.errstate(invalid='ignore'):
        arm=np.nan_to_num(smooth(-9,10,torso-arms+10))
        drape=np.nan_to_num(smooth(79,56,leg))
    arm*=smooth(-34,-20,y)*smooth(67,49,y)
    arm=np.maximum(arm,smooth(33,36,abs(x))*smooth(34,19,y)*smooth(-35,-27,y))
    arm=np.maximum(arm,smooth(21,35,abs(x))*smooth(64,49,y)*smooth(13,30,y))
    arm=np.maximum(arm,((y<24)&(y>-28)&(abs(x)>34)).astype(float))
    # Hip pouch and sleeves overlap in x and z. Split below the axilla by graph connectivity.
    below=graph.multiply((y<27)[:,None]).multiply((y<27)[None,:]).tocsr()
    below.eliminate_zeros()
    from scipy.sparse.csgraph import connected_components
    _,comp=connected_components(below)
    forearms=np.isin(comp,[comp[np.argmin(np.linalg.norm(v-V(s*43,1,4),axis=1))] for s,k in SIDES])
    arm=mix(arm,forearms.astype(float),smooth(33,23,y))
    cow=smooth(25,30,z)*smooth(68,59,y)*smooth(45,50,y)
    hood=np.maximum(smooth(57,72,y)*smooth(21,13,abs(x))*smooth(-2,11,z),cow)
    hood=np.maximum(hood,smooth(22,28,z)*smooth(45,57,y))
    neck=smooth(48,64,y)*smooth(22,13,abs(x))*smooth(-10,8,z)
    shoulder=smooth(10,25,abs(x))*smooth(36,56,y)
    bottom=smooth(8,-21,y)
    lumbar=smooth(-3,17,y);mid=smooth(12,32,y);high=smooth(30,47,y)
    cow=np.minimum(cow,hood)
    base=1-arm
    set_weight('head',base*(hood-cow))
    set_weight('cowl',base*cow)
    base=base*(1-hood)
    set_weight('neck_01',base*neck)
    base=base*(1-neck)
    bag=smooth(-19,-26,x)*smooth(4,11,z)*smooth(9,-2,y)*smooth(-21,-13,y)
    set_weight('belt_satchel',base*bag)
    base=base*(1-bag)
    core=base*(1-shoulder)*(1-bottom)
    set_weight('pelvis',core*(1-lumbar))
    set_weight('spine_01',core*lumbar*(1-mid))
    set_weight('spine_02',core*mid*(1-high))
    set_weight('spine_03',core*mid*high)
    for s,k in SIDES:
        same=(x*s>=0) if s==1 else (x*s>0)
        def add(n,amount):set_weight(n+k,amount)
        wood=smooth(62,74,y)*smooth(16,25,x*s)
        add('bough',base*shoulder*wood*same)
        add('clavicle',base*shoulder*(1-wood)*same)
        low=base*(1-shoulder)*bottom
        # Follow each knee through the fused cloth. Ease the overlap across the apron centreline.
        front=smooth(7,15,z)*np.maximum(smooth(23,12,abs(x)),smooth(10,16,z))*smooth(-63,-53,y)
        rear=smooth(-10,-18,z)*smooth(-65,-53,y)
        skirt=smooth(-19,19,s*x)
        hem=smooth(-20,-38,y)
        add('apron',low*front*skirt*(1-hem))
        add('hem',low*front*skirt*hem)
        add('coat',low*rear*skirt)
        foot=smooth(-76,-88,y)
        ball=smooth(8,16,z)*smooth(-88,-95,y)
        lower=smooth(-37,-55,y)*np.maximum(smooth(44,25,leg),smooth(-47,-61,y))
        lw=low*(1-front-rear)*mix(skirt,same.astype(float),smooth(2,14,abs(x)))
        add('thigh',lw*(1-lower))
        add('calf',lw*lower*(1-foot))
        add('foot',lw*foot*(1-ball))
        add('ball',lw*foot*ball)
        aw=arm*same;fore=smooth(33,13,y)
        wrist=smooth(-1,-11,y); twist=smooth(17,-3,y)
        add('upperarm',aw*(1-fore))
        add('lowerarm',aw*fore*(1-twist))
        add('lowerarm_twist',aw*fore*twist*(1-wrist))
        palm=aw*wrist
        xx=x*s+(0 if s==1 else 2)
        thumb=smooth(43.5,40,xx)*smooth(8,13,z)*smooth(-8,-14,y)*smooth(-26,-22,y)
        thumb=np.maximum(thumb,((xx<40.6)&(z>11.6)&(y<-14)&(y>-23.5)).astype(float))
        for j in range(3):
            add('thumb_0'+str(j+1),palm*thumb*([1-smooth(-12,-16,y),smooth(-12,-16,y)*(1-smooth(-16,-20,y)),smooth(-16,-20,y)][j]))
        openhand=palm*(1-thumb)
        fingers=smooth(-15.4,-20,y)
        add('hand',openhand*(1-fingers))
        zc=z-.06*np.maximum(0,-y-20)
        affinity=np.exp(-((zc[:,None]-[14.38,10.25,6.22,2.42])/1.28)**2)
        affinity/=np.maximum(affinity.sum(1,keepdims=True),1e-30)
        for j,name in enumerate(FINGERS):
            a=affinity[:,j]*openhand*fingers
            split=smooth(-20,-24,y-(2 if j==3 else 0))
            end=smooth(-24,-27,y-(2 if j==3 else 0))
            add(name+'_01',a*(1-split))
            add(name+'_02',a*split*(1-end))
            add(name+'_03',a*end)
    # Attach isolated ornaments by nearest surface and diffuse across the welded topology.
    from scipy.sparse.csgraph import connected_components
    _,cc=connected_components(graph)
    keep=cc==np.argmax(np.bincount(cc))
    near=np.flatnonzero(keep)[cKDTree(v[keep]).query(v[~keep])[1]]
    w[~keep]=w[near]
    adj=graph.copy()
    adj.data=1/np.maximum(adj.data,.4)
    diffusion=diags(1/np.maximum(np.asarray(adj.sum(1)).ravel(),.001))@adj
    rate=np.where((y<-10)&(abs(x)>34)&(y>-32),.07,np.where((y<-69)|(y>65),.24,.54))
    rate[~keep]=0
    for _ in range(20):w+=(diffusion@w-w)*rate[:,None]
    w[~keep]=w[near]
    joints=np.argpartition(-w,3,axis=1)[:,:4]
    values=np.take_along_axis(w,joints,axis=1)
    values[values<.002]=0
    values/=np.maximum(1e-9,values.sum(1,keepdims=True))
    return joints[back],values[back]
