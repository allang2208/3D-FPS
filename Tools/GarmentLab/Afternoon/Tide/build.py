"""Finish the hems and attach embroidery to the skirt's exact triangle coordinates."""
import os,sys,runpy
from pathlib import Path
kit=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(kit/'Contour'),str(kit/'Atelier'),str(kit/'Shell'),str(kit/'Nacre')]
from needle import *
from loom import charts

def seam(key,rows,cols,rise):
    p,w,N=M.all_layers[key]
    i,j=np.broadcast_arrays(rows,cols)
    i=np.minimum(np.maximum(i,0),len(p)-1.0001)
    j=j%(p.shape[1]-1) if key=='Tunic' else np.clip(j,0,p.shape[1]-1.0001)
    ii=i.astype(int);jj=j.astype(int)
    a,b=i-ii,j-jj
    third=(a>b)
    i3=ii+third;j3=jj+~third
    r,f,g=1.-np.maximum(a,b),np.minimum(a,b),np.abs(a-b)
    def gather(v):
        return r[:,None]*v[ii,jj]+f[:,None]*v[ii+1,jj+1]+g[:,None]*v[i3,j3]
    result=gather(p)+unit(gather(N))*rise
    weights=[]
    for k in range(len(i)):
        blend=mix(w[ii[k],jj[k]],w[ii[k]+1,jj[k]+1],f[k]/max(r[k]+f[k],1e-7))
        weights.append(mix(blend,w[i3[k],j3[k]],g[k]))
    return result,np.asarray(weights)

def boat():
    # Gold and sky-blue couching follows the pleated cloth. No rigid medal hanging on a flexible fold.
    def line(points,radius,kind='Book',z=.071):
        nodes=[]
        for A,B in zip(points,points[1:]):
            n=max(3,int(np.linalg.norm(np.asarray(A)-B)/.17))
            nodes.extend(np.linspace(A,B,n,endpoint=False))
        nodes.append(points[-1])
        x,y=np.asarray(nodes).T
        # The stitched boat straddles the centre seam. Its hull projects slightly with the bow.
        Q,W=seam('Tunic',50.06-y*.556+.081*np.abs(x),x*1.021,z)
        thin_tube('Tide_boat',Q,radius,W,kind,5)
    line([(-2.95,.45),(-1.38,-.99),(1.35,-.99),(2.94,.45),(0,-.205),(-2.95,.45)],.066,'Book')
    line([(-1.57,.15),(-.18,1.65),(1.51,.126)],.072,'Book')
    line([(-.18,1.65),(0,-.21),(-1.38,-.99)],.055,'Brass')
    line([(0,-.21),(1.35,-.99)],.047,'Brass')
    for h in (.17,.34,.51,.68):
        line([(-2.8+1.42*h,.38-1.33*h),(-1.28,-.02-.81*h)],.058,'Brass',.056)
        line([(1.23,-.02-.81*h),(2.8-1.42*h,.38-1.33*h)],.056,'Book',.055)
    for x,y,r in [(-3.74,1.03,.286),(2.34,2.11,.329),(3.74,1.44,.13)]:
        line([(x-r,y),(x+r,y)],.041,'Book')
        line([(x,y-1.46*r),(x,y+1.46*r)],.046,'Book')
    xx=np.linspace(-3.24,3.24,19)
    line(list(zip(xx,-1.57+.113*np.sin(xx*2.91))),.05,'Stitch',.068)
    for k in (-1,1):
        x=np.linspace(.37,2.33,9)*k
        line(list(zip(x,-2.0+.076*np.sin(x*2.91))),.037,'Book',.065)

def hems():
    # Retire thick square applique patches only where the new facing occupies their footprint.
    old=('Hem_inset','Hem_running','Seat_running','Back_reinforcement','Button_stand',
         'Edge_thread','Bound_vent','Coat_binding','Canvas_rolled_facing','Felled_seam')
    M.parts[:]=[part for part in M.parts if not part[-1].startswith(old)]
    p,w,N=M.all_layers['Coat']
    # A separate indigo weft is visible inside both moving panels and the back vent.
    rev=p[55:]-N[55:]*.139
    u,v=square(*rev.shape[:2])
    x,y,dx,dy=charts['Tunic']
    uv=np.stack([x+.5+(.065+.86*u)*(dx-1),y+.5+(.061+.526*v)*(dy-1)],-1)/4096
    sheet(rev,w[55:],uv,grid(*rev.shape[:2])[:,::-1],0,'Tide_reverse')
    for edge,sg in ((0,1),(108,-1)):
        I=np.linspace(53,95,115)
        pts,wt=seam('Coat',I,edge+.079*sg,.053)
        thin_tube('Tide_piped_facing',pts,.085,wt,'Ink',6)
        for pitch,col in ((.535,.76),(.486,1.26)):
            points,wts=seam('Coat',I,edge+col*sg,.061)
            stitch('Tide_saddle_edge',points,wts,.029,'Book' if col<1 else 'Stitch',pitch)
        # A little bar tack where each free skirt turns back, inset from the lip.
        for delta in (-.14,.14):
            j=edge+sg*np.linspace(.86,2.44,12)
            pts,bind=seam('Coat',np.linspace(88.39,90.05,12)+delta,j,.073)
            thin_tube('Tide_tack',pts,.045,bind,'Book',5)
    for j in (11,38,70,97):
        r=np.linspace(66.,94.32,78)
        q,b=seam('Coat',r,float(j)+.37*np.sin(r*.14),.042)
        stitch('Tide_saddle_dart',q,b,.033,'Leather',.522)
    for name in ['Tunic','Coat']:
        p,w,N=M.all_layers[name]
        j=np.linspace(0,p.shape[1]-1,4*p.shape[1])
        pts,bind=seam(name,len(p)-1.3,j,.041)
        thin_tube('Tide_highlight',pts,.041,bind,'Book' if name=='Tunic' else 'Stitch',5)
        pts,bind=seam(name,len(p)-1.65,j,.054)
        stitch('Tide_filament',pts,bind,.027,'Book',.426)
    boat()

runpy.run_path(str(kit/'Contour/build.py'),init_globals={'hem_finish':hems,**globals().get('stride_hooks',{})})
