"""Tailor the real sewn layers around the oval seat; lathe the optical stack in cm."""
from surface import *
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree
cloth=np.load(a/'draped_cm.npz');dest=Parts();report={};lo={};hi={}
def rect_uv(name,r,c):
    x,y,w,h=chart[name]
    return np.stack(np.meshgrid(np.linspace(x+.5,x+w-.5,c),np.linspace(y+.5,y+h-.5,r)),axis=2)/2048.
def shape(name,r,c):
    crown=name=='Crown';p=sample(cloth[name],r,c)
    H,S=np.meshgrid(np.linspace(0,1,r),np.arange(c)/c,indexing='ij')
    angle=S*2*np.pi;sn,cs=np.sin(angle),np.cos(angle)
    delta=normgrid(p,crown)
    # Carve bias folds trailing the rolled opening and compensating diagonal drape under the chin.
    if crown:
        fan=sn**2*np.exp(-((H-.22)/.22)**2)*np.clip(.42-.83*cs,0,1)
        bias=fan*(.45*np.sin(29*H+10*cs+sn*1.3)+.19*np.sin(48*H+16*cs))
        p+=delta*bias[...,None]
        k=fade((.32-H)/.32)
        # Constrain the reveal to a tailored oval, extending the peak over the glass.
        lip=np.stack([(rw+1.41+.46*sn**2)*sn,
                      rim+1.38+2.18*cs+.47*sn+.91*np.maximum(cs,0)**7-H*31.,
                      zc+(rh+1.54)*cs+1.0*np.maximum(cs,0.)**8],-1)
        p=p*(1-k[...,None])+lip*k[...,None]
    else:
        # Cowl must tuck into the measured scarf (the back edge sits higher than the chin).
        scarf=form['scarf'];seam=sample(scarf,9,c)[2]
        seam[:,:2]*=.83
        blend=fade((H-.41)/.59)
        insert=np.broadcast_to(seam,p.shape).copy()
        insert[:,:,2]+=6.*(1-H)-1.5
        p=p*(1-blend[...,None])+insert*blend[...,None]
    # Clearance only on the occupied skin, no global enlargement.
    sv=form['v'];nn=form['n'];tree=cKDTree(sv)
    distance,idx=tree.query(p,k=4)
    direction=unit(nn[idx].mean(axis=2))
    signed=((p-sv[idx].mean(axis=2))*direction).sum(2)
    displacement=np.clip(.47-signed,0,1.6)*(distance[:,:,0]<2.6)
    p+=direction*gaussian_filter(displacement,[.7,.82],mode=['nearest','wrap'])[...,None]
    if not crown and os.environ.get('AF_FITTED_NECK')=='1':
        # Replace the loose outer neck wrap with a tucked gusset. Only the
        # turned end is beneath the new knitted rim. Keep the shell and visor.
        throat=sample(form['scarf'],9,c)[1]
        radius=5.43+.36*cs+.22*np.sin(15.*H+angle)
        inside=np.stack([radius*sn,-.28+radius*1.19*cs,151.05-11.7*H],-1)
        join=throat.copy()
        join[:,:2]*=.71
        join[:,2]-=3.59
        match=np.broadcast_to(join,inside.shape).copy()
        match[:,:,2]+=10.8*(1.-H)
        f=fade((H-.38)/.62)[...,None]
        p=.93*(inside*(1.-f)+match*f)+.07*p
    N=normgrid(p,crown)
    tri=faces(r,c)
    if crown:tri=tri[:,::-1].copy()
    wt,stats=transfer(name,p.reshape(-1,3),N.reshape(-1,3),tri,5.35 if crown else 3.25)
    wt=wt.reshape(r,c,4)
    if crown:
        # Keep the rolled aperture firmly seated on the chased brass.
        t=fade((p[:,:,2]-144.)/6.5)
        rigid_blend=np.maximum(t,fade((.26-H)/.23))
    else:rigid_blend=fade((p[:,:,2]-144.8)/5.1)
    wt=wt*(1-rigid_blend[...,None])+rigid*rigid_blend[...,None]
    lo[name]=p.astype('f');lo[name+'_weights']=wt.astype('f')
    report[name]=stats
    tri=faces(r,c+1,False)
    if crown:tri=tri[:,::-1].copy()
    dest.add(name,ring(p),ring(N),rect_uv(name,r,c+1),tri,ring(wt),0)
    # Build the corresponding dense linen and wool surface with gusset seams, stitch ridges and tension lines.
    high=sample(p,4*(r-1)+1,4*c)
    y,x=np.meshgrid(np.linspace(0,1,len(high)),np.arange(4*c)/(4*c),indexing='ij')
    distance=np.abs((x*(8 if crown else 6)+.5)%1-.5)
    stitch=.038*np.exp(-((distance-.052)/.017)**2)*(.54+.46*np.sin(y*2*np.pi*76))
    h=.059*np.exp(-(distance/.037)**2)+stitch+.018*np.sin(101*y+6*np.cos(25*x))+.014*np.cos(28*np.pi*x+4*np.sin(y*5))
    hi[name]=(high+normgrid(high,crown)*h[...,None]).astype('f')
    if crown:
        # The shell returns to the brass under the bill; no exposed one-sided edge.
        target=np.stack([(rw+.21)*sn[0],np.full(c,rim-.34),zc+(rh+.19)*cs[0]],1)
        out=p[0];radial=np.stack([sn[0],np.zeros(c),cs[0]],1)
        bridge=out+.16*np.array([0.,1.,0.])-.28*radial
        mid=out-.46*radial-[0,.31,0]
        under=out-.68*radial-[0,.92,0]
        folded=np.stack([out,out+.17*np.array([0,1.,0.])-.1*radial,bridge,mid,under,
                         under*.56+target*.44-[0,.55,0],target-[0,.32,0],target])
        strip('Turned_indigo_facing',folded,wt[0],False,0,.16)
        # Close the rear dart cap with a continuous meridian and a blind centre.
        centre=np.mean(p[-1],axis=0)-[0,.66,0]
        rings=np.stack([p[-1],.60*p[-1]+.4*centre-[0,.15,0],.24*p[-1]+.76*centre-[0,.06,0]])
        strip('Crown_dart',rings,wt[-1],True,.9,1.)
        tip=rings[-1];start=np.arange(c)
        tri=np.stack([start,np.roll(start,-1),np.full(c,c)],1)
        if np.cross(tip[1]-tip[0],centre-tip[0])[1]>0:tri=tri[:,::-1]
        dest.add('Blind_cap',np.vstack([tip,centre]),np.tile([0,-1.,0],(c+1,1)),np.vstack([np.stack([.48+.008*sn[0],.58+.01*cs[0]],-1),[.48,.58]]),tri,rigid,0)
    else:
        for end,sign in [(0,1),(-1,-1)]:
            rr=p[end];vec=N[end]
            edge=np.stack([rr,rr-.065*vec+[0,0,.11*sign],rr-.26*vec,rr-.3*vec-[0,0,.67*sign]])
            strip('Neck_return_'+str(end),edge,wt[end],end==0,.8,.98,name)

def strip(label,p,weight,reverse,u0,u1,chartname='Crown'):
    r,c=p.shape[:2];N=normgrid(p,reverse)
    uv=rect_uv(chartname,r,c+1)
    x,y,w,h=chart[chartname];uv[:,:,1]=(y+np.linspace(u0*h,u1*h,r)[:,None])/2048
    tri=faces(r,c+1,False)
    dest.add(label,ring(p),ring(N),uv,tri[:,::-1] if reverse else tri,ring(np.broadcast_to(weight,(r,c,4))),0)

def rim_part():
    # Rolled outer bead, fine shadow cut, milled retaining fillet, interior seat and buried return.
    profile=[(.50,-1.12),(.61,-.85),(.61,-.26),(.57,-.07),(.52,.016),(.47,.052),(.44,.035),(.426,-.017),(.40,-.023),(.38,.066),(.35,.135),(.285,.192),(.21,.21),(.154,.176),(.125,.112),(.10,.052),(.08,.038),(.053,.092),(.025,.08),(-.015,.02),(-.029,-.14),(-.029,-.66),(.021,-.96),(.13,-1.11),(.50,-1.12)]
    phi=np.linspace(0,2*np.pi,145)[:-1]
    sn,cs=np.sin(phi),np.cos(phi)
    p=np.stack([np.stack([(rw+x)*sn,np.full_like(cs,rim+y),zc+(rh+x)*cs],1)for x,y in profile])
    normal=normgrid(p,True)
    # At the inner front bead the tangent along rows points radially inward.
    if normal[12,0,1]<0:normal=-normal;rev=False
    else:rev=True
    normal[0]=normal[-1]=unit(normal[0]+normal[-1])
    tri=faces(len(p),145,False)
    uv=np.stack(np.meshgrid(np.linspace(0,1,145),np.linspace(0,1,len(profile))),-1)
    dest.add('Spun_brass_bezel',ring(p),ring(normal),uv,tri[:,::-1] if rev else tri,rigid,1)

def glass(name,rings,n,sag,dy,slot):
    # Conic sag with a single topological centre and analytical normals, no pole strip.
    h=np.arange(1,rings+1)/rings;angles=np.arange(n)*(np.pi*2/n)
    u=np.r_[0,np.outer(h,np.sin(angles)).ravel()];v=np.r_[0,np.outer(h,np.cos(angles)).ravel()]
    s=u*u+v*v
    pos=np.stack([rw*u,rim+dy+sag*(1.-s),zc+rh*v],-1)
    ns=unit(np.stack([2.*sag*u/rw,np.ones_like(u),2.*sag*v/rh],1))
    j=np.arange(n)+1
    tri=np.vstack([np.stack([np.zeros(n,dtype=int),j,np.roll(j,-1)],1),faces(rings,n)[:,::-1]+1])
    dest.add(name,pos,ns,np.stack([.5+u*.5,.5-v*.5],1),tri,rigid,slot)
def origami():
    # Tangent-mounted origami with separate crease normals, recessed under the smooth glass.
    points=np.array([[-1.05,0,.26],[-.55,.01,-.25],[.52,.01,-.25],[1.05,0,.255],[0,.22,-.026],[0,.20,-.26],[-.48,.07,.131],[-.06,.18,.59],[.48,.07,.121],[-.52,-.02,-.13],[.53,-.02,-.13]])
    points[:,0]+=2.83;points[:,2]-=6.05
    points[:,1]+=rim-.57+.96*(1-(points[:,0]/rw)**2-(points[:,2]/rh)**2)+.068
    points[:,2]+=zc
    tris=np.array([[0,5,1],[0,4,5],[5,4,2],[2,4,3],[6,7,4],[4,7,8],[6,9,7],[8,7,10],[0,9,6],[3,8,10]])
    p=points[tris];ns=unit(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]))
    ns[ns[:,1]<0]*=-1
    dest.add('Folded_paper_boat',p,np.repeat(ns[:,None],3,1),np.tile([[.01,.01],[.99,.01],[.51,.99]],(len(tris),1)),np.arange(p.size//3).reshape(-1,3),rigid,3)

shape('Crown',52,104);shape('Gorget',26,72)
rim_part()
glass('Seascape',12,96,.96,-.57,2)
origami()
glass('Polished_glass',26,128,2.17,-.012,4)
dest.export('Hood',report)
np.savez_compressed(a/'tailored.npz',**lo);np.savez_compressed(a/'high.npz',**hi)
(a/'charts.json').write_text(json.dumps(chart,indent=2))
