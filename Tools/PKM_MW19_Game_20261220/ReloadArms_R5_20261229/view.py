"""Diagnostic CPU raster of actual bound triangles, including the PKM Blue Mage glove."""
from pathlib import Path
import sys,os,json,gzip
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
from numba import njit
from PIL import Image,ImageDraw,ImageFont
from scipy.sparse import csr_matrix
from scipy.spatial.transform import Rotation
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'ReloadArms_R4_20261228'))
from solve import base,bind,fk,idx,names,parents,work as r4,unit
work=base/'Work/PKM_ReloadArms_R5_20261229'
def take(role,version):
    path=(r4 if version=='R4' else work)/f'{role}_{version}.bin'
    return np.fromfile(path,'<f4').reshape(-1,len(names),10).astype('d')
def camera_pose(role,version):
    # R3 and R5 keep identical left shoulder controls. Use the same project
    # offline retreat about the wrist for all three versions.
    sys.path.insert(0,str(here.parent/'ReloadStudy_20261228'))
    from clearance import retreat
    g=fk(take(role,version))
    reflect=np.diag([1.,-1.,1.,1.])
    state=reflect@g
    state[...,:3,3]*=.01
    retreat(state,g,np.tile(np.eye(4),(len(g),1,1)))
    state[...,:3,3]*=100.
    return reflect@state
def follower(tag):
    with gzip.open(work/(tag+'.json.gz'),'rt',encoding='utf8') as fd:data=json.load(fd)
    p=np.array(data['points']);f=np.array(data['faces']);section=np.array(data['sections'])
    if tag!='BlueMage':f=f[~np.isin(section,data['covers'])]
    bone_names=sorted(set(k for row in data['weights'] for k in row))
    joints=[idx(k) for k in bone_names]
    source=np.array([data['bind'][k] for k in bone_names])
    b=np.tile(np.eye(4),(len(joints),1,1))
    b[:,:3,:3]=Rotation.from_quat(source[:,3:7]).as_matrix()*source[:,None,7:]
    b[:,:3,3]=source[:,:3]
    ib=np.linalg.inv(b)
    i,j,w=np.array([(i,bone_names.index(k),wt) for i,r in enumerate(data['weights']) for k,wt in r.items()]).T
    i=i.astype(int);j=j.astype(int);w/=np.bincount(i,w)[i]
    skin=csr_matrix(((np.c_[p[i],np.ones(len(i))]*w[:,None]).ravel(),
        (i.repeat(4),(j[:,None]*4+np.arange(4)).ravel())),shape=(len(p),4*len(joints)))
    def posed(g):
        return skin@((g[joints]@ib)[:,:3].transpose(0,2,1).reshape(-1,3))
    return p,f,posed
def mesh(who='Jason'):
    raw=np.load(work/'assembly.npz')
    body,bf,deform=follower(who);gl,gf,glove=follower('BlueMage')
    p=raw['points']; n=len(p)
    use=~np.isin(raw['material'],[1,2])
    f=np.vstack((raw['faces'][use],bf+n,gf+n+len(body)))
    mat=np.r_[raw['material'][use],np.full(len(bf),1),np.full(len(gf),19)]
    bones=[idx(b) if b in names else -1 for b in raw['names']]
    a,b,c=raw['weights'].T
    a=a.astype(int);b=np.array(bones)[b.astype(int)]
    c/=np.bincount(a,c)[a]
    m=csr_matrix(((np.c_[p[a],np.ones(len(a))]*c[:,None]).ravel(),
        (a.repeat(4),(4*b[:,None]+np.arange(4)).ravel())),shape=(len(p),len(names)*4))
    def world(g):
        return np.vstack([m@((g@np.linalg.inv(bind))[:,:3].transpose(0,2,1).reshape(-1,3)),deform(g),glove(g)])
    return p,f,mat,world
@njit(cache=False)
def raster(p,f,ma,colors,visible,width,height,focus,x0,y0):
    canvas=np.empty((height,width,3),np.uint8);canvas[:]=np.array([93,112,128],np.uint8)
    depth=np.full((height,width),1.e6)
    x=x0+focus*p[:,0]/(-p[:,1]+1.e-8)
    y=y0+focus*p[:,2]/(p[:,1]+1.e-8)
    norm=np.zeros_like(p);shading=np.ones(len(p))
    for t in range(len(f)):
        if ma[t]!=1 and ma[t]!=19:continue
        a,b,c=f[t]
        u=p[b]-p[a];v=p[c]-p[a]
        n=np.cross(u,v)
        for j in (a,b,c):norm[j]+=n
    for j in range(len(p)):
        nx,ny,nz=norm[j]
        inv=1./np.sqrt(nx*nx+ny*ny+nz*nz+1.e-12)
        if nx*p[j,0]+ny*p[j,1]+nz*p[j,2]>0:inv*=-1.
        shading[j]=.66+.42*max(-.56,(-.56*nx+.35*ny+.75*nz)*inv)
    for t in range(len(f)):
        mat=ma[t]
        if not visible[mat]:continue
        a,b,c=f[t]
        if min(-p[a,1],-p[b,1],-p[c,1])<1.:continue
        x1=max(0,int(np.ceil(min(x[a],x[b],x[c]))));x2=min(width-1,int(max(x[a],x[b],x[c])))
        y1=max(0,int(np.ceil(min(y[a],y[b],y[c]))));y2=min(height-1,int(max(y[a],y[b],y[c])))
        if x1>x2 or y1>y2:continue
        bx=x[b]-x[a];by=y[b]-y[a];cx=x[c]-x[a];cy=y[c]-y[a]
        det=bx*cy-by*cx
        if abs(det)<1.e-8:continue
        u=p[b]-p[a];v=p[c]-p[a]
        nx=u[1]*v[2]-u[2]*v[1];ny=u[2]*v[0]-u[0]*v[2];nz=u[0]*v[1]-u[1]*v[0]
        inv=1./np.sqrt(nx*nx+ny*ny+nz*nz+1.e-12)
        if nx*p[a,0]+ny*p[a,1]+nz*p[a,2]>0:inv*=-1.
        light=.61+.48*max(-.49,(-.45*nx+.4*ny+.8*nz)*inv)
        for j in range(y1,y2+1):
            for i in range(x1,x2+1):
                dx=i-x[a];dy=j-y[a]
                l=(dx*cy-dy*cx)/det; r=(bx*dy-by*dx)/det
                if l<0 or r<0 or l+r>1:continue
                d=-1./((1-l-r)/p[a,1]+l/p[b,1]+r/p[c,1])
                if d>=depth[j,i]:continue
                depth[j,i]=d
                if mat==1 or mat==19:light=(1.-l-r)*shading[a]+l*shading[b]+r*shading[c]
                for k in range(3):canvas[j,i,k]=min(255,colors[mat,k]*light)
    return canvas
def picture(seq,js,role='reload',label='diagnostic',camera=(620,405,523,300,33),bare=False,who='Jason'):
    pts,faces,material,skin=mesh(who)
    colors=np.array([[83,89,92],[230,189,155],[230,189,155],[70,74,82],[52,55,63],[106,68,42],[98,64,39],[49,49,55],[75,78,79],[52,68,52],[46,50,51],[116,78,48],[52,68,52],[173,126,75],[187,108,69],[173,126,75],[75,78,79],[187,108,69],[83,89,92],[35,52,134]],float)
    start=54 if role=='reload_empty' else 0
    panels=[]
    for j in js:
        vis=np.ones(20,bool);vis[19]=not bare
        vis[[0,8,13,14]]=j<252 and not start;vis[9]=j<252
        vis[[12,15,16,17,18]]=j>=273
        row=[]
        for g in seq:row.append(raster(skin(g[j-start]),faces,material,colors,vis,*camera))
        panels.append(np.hstack(row))
    return np.vstack(panels)
def sheet(role,who):
    poses=[camera_pose(role,v) for v in ('R3','R4','R5')]
    picture_data=picture(poses,[275,321],role=role,who=who,camera=(1096,700,960,714,15))
    board=Image.new('RGB',(1680,850),'#111a22')
    paint=ImageDraw.Draw(board)
    def caption(x,y,value,size=22,tone='#dee7ed'):
        paint.text((x,y),value,font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',size),fill=tone)
    caption(13,9,'PKM    /    '+('普通换弹' if role=='reload' else '空仓换弹')+'    /    '+who,26)
    caption(1043,15,'同机位骨架回读   ·   第一人称蒙皮示意   ·   上排托箱，下排装箱',20,'#a5b7c6')
    for i,title in enumerate(('R3   原版','R4   已撤回','R5   保留原版腕角')):
        x=12+i*556
        caption(x,57,title,24,['#c3d0da','#f5af82','#72e7c1'][i])
        for j in range(2):
            tile=Image.fromarray(picture_data[j*700:(j+1)*700,i*1096:(i+1)*1096])
            board.paste(tile.resize((548,350),Image.Resampling.LANCZOS),(x,101+j*358))
    caption(13,811,'双臂与手套采用角色换装网格。为辨认前臂轮廓，使用纯色材质，不含运行时关节形变和场景光照。',19,'#a5b7c6')
    board.save(work/(who+'_compare.png'))
if __name__=='__main__':
    for role,who in [('reload','Jason'),('reload_empty','Kaitlin')]:
        sheet(role,who)
