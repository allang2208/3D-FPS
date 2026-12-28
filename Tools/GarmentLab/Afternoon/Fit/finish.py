"""Construct the outermost hardware on the final garment surface, in bind space."""
import sys,json,numpy as np
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import assemble as M
from assemble import unit,sheet,swatch,surface,thin_tube,hardware,solid,charts,names,doc,joints,grid,g,a
from scipy.ndimage import gaussian_filter1d
from scipy.interpolate import PchipInterpolator,LinearNDInterpolator,NearestNDInterpolator
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation
def smooth(t):
    x=np.clip(t,0,1);return x*x*(3.-2*x)
def mix(a,b,t):
    z={}
    for weights,s in [(a,1-t),(b,t)]:
        for k,v in weights:
            if v:z[int(k)]=z.get(int(k),0)+s*v
    top=sorted(z.items(),key=lambda x:-x[1])[:6]
    w=np.zeros((6,2));w[:len(top)]=top
    w[:,1]/=w[:,1].sum()
    return w
class Section:
    """A chart on the actual sewn shell. Front is phi=0."""
    def __init__(self,keys):
        points=[];weights=[]
        for key in keys:
            p,w,norm=M.all_layers[key]
            points.extend(p.reshape(-1,3));weights.extend(w.reshape(-1,6,2))
        self.v=np.array(points);self.w=np.array(weights)
        self.tree=cKDTree(self.v)
    def wt(self,pos):
        _,i=self.tree.query(pos)
        return self.w[i]
    def y(self,x,z,sg=1,span=1.):
        v=self.v
        # Nearby surface envelope rather than interpolation across an open coat.
        score=(v[:,0]-x)**2+(v[:,2]-z)**2
        valid=(score<span**2)
        if not valid.any():return v[np.argmin(score),1]
        return sg*np.max(v[valid,1]*sg)
    def ring(self,z,t,extra=.0):
        v=self.v;cy=np.interp(z,[96,103,109,115,119,124,130],[2.5,3.59,2.99,2.12,2.84,2.13,-.2])
        pts=v[np.abs(v[:,2]-z)<.94]
        # Offset the convex support of the actual coat at this height.
        from scipy.spatial import ConvexHull
        q=pts[:,:2]-[0,cy]
        rays=np.stack([np.sin(t),np.cos(t)],1)
        eq=ConvexHull(q).equations
        radius=np.min((extra-eq[:,2])[None,:]/np.maximum(1.e-6,rays@eq[:,:2].T),axis=1)
        return np.column_stack([rays*radius[:,None]+[0,cy],np.full(len(t),z)])
def belts():
    # Raised waist, gently tapered along two surface rails and two turned edges.
    th=np.linspace(0,2*np.pi,113)
    r0=coat.ring(108.1,th,.55);r1=coat.ring(104.,th,.56)
    x=[]
    for h,d in [(0,-.19),(0,0),(.06,.11),(.21,.15),(.76,.17),(.94,.13),(1,.0),(1,-.19)]:
        q=(1-h)*r0+h*r1
        q[:,:2]+=d*np.stack([np.sin(th),np.cos(th)],-1)
        x.append(q)
    belt=np.stack(x);ww=coat.wt(belt)
    surface('Waist',belt,ww,'Boot')
    for i in (2,5):
        q=belt[i].copy();q[:,:2]+=.065*np.stack([np.sin(th),np.cos(th)],-1)
        thin_tube('Saddle_stitch',q,.048,ww[i],'Book',4)
    y=float(belt[:,0,1].max())
    wt=coat.wt([0.,y,106.])
    hardware('Belt_buckle',[0,y+.11,106.],[2.9,.32,2.33],wt,'Brass',bevel=.21)
    hardware('Buckle_centre',[0,y+.4,106.],[2.35,.16,1.84],wt,'Boot')
    hardware('Buckle_pin',[-.66,y+.65,106.],[2.11,.09,.136],wt,'Brass')
    return belt
def scales():
    # Gently arched seven-column lames nest inside the bottom edge of the collar
    # and stop just above the belt. Each has a single binding at its top centre.
    for j in range(5):
        z=122.14-j*2.67
        phi=np.arange(-4.,5.)*.212+(.037 if j%2 else -.037)
        if j==0:phi*=.932  # Clear the forward arm at the top outside scale.
        row=coat.ring(z,phi,1.24)
        for i,(p,t) in enumerate(zip(row,phi)):
            up=np.array([0.,0.,1.])
            radial=np.array([np.sin(t),np.cos(t),0.])
            offset=.21 if (j+i)%2==1 else .10
            wt=coat.wt(p)
            wt=mix(wt,coat.wt(p+[0,0,1.13]),.46)
            extra=1.02*np.exp(-((z-116.8)/4.85)**2)
            # Faceted scale front. Sample the underlying curvature at the upper,
            # lower and lateral corners. Keep the fold, rivet and raised ridge rigid together.
            profile=np.array([[-.83,.95],[-1.,.31],[-.85,-.25],[-.47,-.7],[0,-1.12],[.47,-.7],[.85,-.25],[1,.31],[.83,.95]])
            pts=[];uv=[];tris=[];n=len(profile)
            centre=list(phi).index(t)==4
            for s,lift in [(.93,-.12),(1.,.03),(.94,.13)]:
                for u,v in profile:
                    angle=t+s*u*(.122 if j==0 and i in (0,8) else .139)
                    alt=z+v*1.82*s-.23*np.cos(t)
                    base=coat.ring(alt,np.array([angle]),1.14+1.02*np.exp(-((alt-116.8)/4.85)**2))[0]
                    base+=radial*(lift+offset+.35*(1.-v))
                    pts.append(base);uv.append([.5+.48*u*s,.5-.42*v*s])
            pts.extend([p+radial*(.63+offset+extra)-up*.26,p+radial*(offset+extra)-up*.3]);uv.extend([[.5,.45],[.5,.55]])
            for k in range(n):
                b=(k+1)%n
                tris.extend([[3*n,2*n+b,2*n+k],[3*n+1,k,b]])
                for start in (0,n):
                    tris.extend([[start+k,start+b+n,start+b],[start+k,start+k+n,start+b+n]])
            sheet(pts,wt,swatch('Pearl',uv),tris,1,'Scale_'+str(j))
            if centre or i in (0,8):
                thin_tube('Chased_scale',np.array(pts[2*n+2:2*n+7])+radial*.036,.064,wt,'Brass',5)
    # Two caps on the exposed portion of each fitted sleeve. No plates beneath the cape.
    for sg,side in [(1,'l'),(-1,'r')]:
        key='Sleeve_'+side;p,w,N=M.all_layers[key]
        for j in range(3):
            row=14+j*2
            for k in range(-2,3):
                ix=((10 if sg>0 else 30)+k*3)%40
                mid=p[row,ix];axis=unit(p[row+1,ix]-p[row-1,ix]);normal=N[row,ix]
                M.prong('Pauldron',mid+normal*(1.16-.06*j),np.cross(normal,-axis),normal,-axis,1.68,1.81,w[row,ix],'Pearl')
def crest():
    # Move the boat to the free side of the mantle, well away from the bandolier.
    y=cape.y(4.65,129.1,1,.57)+1.07
    C=np.array([4.65,y,129.1])
    mat=Rotation.from_euler('xz',[32.,-12.],degrees=True).as_matrix()
    wt=cape.wt(C)
    hull=np.array([[-3.35,0,.65],[-1.73,0,-1.0],[1.73,0,-1.0],[3.35,0,.65],[0,.79,-.24],[0,.74,-1.],[ -1.6,.25,.18],[-.17,.42,1.94],[1.58,.28,.18]])
    tri=[[0,1,5],[5,4,0],[4,5,2],[2,3,4],[6,4,7],[7,4,8]]
    plate=C+hull@mat.T
    sheet(plate,wt,swatch('Brass',hull[:,[0,2]]/[8.,3.65]+[.5,.34]),np.array(tri)[:,::-1],1,'Boat')
    for ids in [[0,1,5,2,3,4,0],[6,7,8],[4,7],[4,5]]:
        thin_tube('Boat_rim',plate[ids],.098,wt,'Brass',6)
    hardware('Pin',C-mat[:,1]*.94,[.36,1.22,.21],wt,'Brass',mat)
def pipeline(key,i,rad,name,mat):
    p,w,N=M.all_layers[key]
    thin_tube(name,p[i]+N[i]*.055,rad,w[i],mat)
def trim(combat):
    for side in 'lr':
        key='Sleeve_'+side;p,w,N=M.all_layers[key]
        surface('Cuff',p[-6:]+N[-6:]*.19,w[-6:],'Leather')
        pipeline(key,-6,.165,'Wrist_seam','Boot');pipeline(key,-1,.163,'Wrist_seam','Boot')
        for i in [-5,-2]:
            thin_tube('Cuff_gilt',p[i]+.218*N[i],.06,w[i],'Brass',5)
        for j in range(4):
            i=-9-j;f=35 if side=='r' else 5
            for sg in (1,-1):
                thin_tube('Darn',np.stack([p[i,f]+N[i,f]*.085,p[i+1,f+sg]+N[i+1,f+sg]*.085]),.092,w[i,f],'Stitch',5)
    for key in ['Mantle','Coat','Tunic']:
        p,w,N=M.all_layers[key]
        pipeline(key,-1,.144,'Folded_hem','Ink')
        if key=='Mantle':
            thin_tube('Cape_border',p[-3]+N[-3]*.09,.075,w[-3],'Brass',5)
            for j in [-1,1]:
                k=j*8
                path=p[-7:,k]+N[-7:,k]*.12
                thin_tube('Cape_seam',path,.062,w[-7:,k],'Stitch',5)
        if key=='Coat':
            for idx in [0,-1]:
                thin_tube('Lapels',p[:,idx]+.048*N[:,idx],.185,w[:,idx],'Ink')
                j=2 if idx==0 else -3
                thin_tube('Lapel_stitch',p[:,j]+.061*N[:,j],.063,w[:,j],'Stitch',5)
            # Match the opening without floating bars across the hips.
            for height in ([99,94] if combat else [117,112,99,94]):
                i=np.argmin(abs(p[:,0,2]-height))
                row=np.stack([p[i,0],p[i,-1]])
                mid=row.mean(0);mid[1]=max(mid[1],coat.y(0,height,1,1.5))+.51
                thin_tube('Loop',[row[0],mid,row[1]],.117,w[i,0],'Leather')
                hardware('Toggle',row[0]+[0,.155,0],[.91,.31,.27],w[i,0],'Brass')
            for sign in [1,-1]:
                # Princess seams in the canvas run from the yoke down past the waist.
                for ind in [10,41]:
                    k=ind if sign>0 else -ind-1
                    thin_tube('Princess_seam',p[10:,k]+.054*N[10:,k],.071,w[10:,k],'Leather',5)

def pack_binding():
    return mix(solid('pelvis'),solid('thigh_l'),.844)
def satchel():
    wt=pack_binding()
    y=unit(np.array([.95,.32,0.]));z=np.array([0.,0.,1.]);x=np.cross(y,z)
    R=np.stack([x,y,z],axis=1)
    # Fit straps to the bag attachment points, not its centre.
    pivot=np.array([26.22,5.42,84.7])
    def part(label,offset,ext,mat,r=.21):hardware(label,pivot+R@offset,ext,wt,mat,R,r)
    part('Traveller_satchel',[0,0,0],[7.41,2.69,7.55],'Boot',1.16)
    part('Foldover',[0,2.61,3.98],[7.32,.71,3.68],'Leather',.56)
    part('Notebook',[.37,.07,7.8],[5.47,1.53,2.25],'Book')
    for s in (-1,1):
        part('Book_cover',[.37,.08+1.54*s,7.75],[5.62,.12,2.54],'Ink')
        part('Keeper',[s*4.,3.47,1.6],[.87,.27,4.91],'Boot')
        part('Buckle',[s*4.,3.81,-.35],[1.19,.21,1.16],'Brass')
        part('Buckle_hole',[s*4.,4.,-.35],[.7,.13,.64],'Leather')
        for j in [-1,1]:
            path=np.array([pivot+R@[s*4.+j*.53,3.75,m]for m in (1.3,5.5)])
            thin_tube('Pack_stitch',path,.043,wt,'Book',5)
        part('Side_ring',[s*7.48,.18,6.72],[.41,.97,.94],'Brass')
    part('Blue_ribbon',[-1.62,1.76,8.41],[.35,.126,2.08],'Stitch')
    part('Pencil',[-5.95,1.1,8.73],[.27,.27,3.25],'Brass')
    part('Lead',[-5.95,1.1,12.18],[.12,.12,.31],'Sole')
    return pivot-R[:,0]*7.46+R[:,2]*6.7,pivot+R[:,0]*7.46+R[:,2]*6.7
def bandolier(front,back,combat):
    # Build a convex rail above all visible surfaces, including the ridged armour.
    for sg,attach in [(1,front),(-1,back)]:
        ends=np.array([attach[0],attach[1],attach[2]])
        curve=[(-15.52,-1.34,141.11),(-15.06,sg*6.74-1.34,140.28),(-13.88,sg*10.3-1.,138.19)]
        for h in np.linspace(135.5,97,30):
            x=np.interp(h,[97,105,116,127,135.5],[15.1 if sg>0 else 16.35,8.4,1.1,-6.55,-12.25])
            curve.append((x,sg*10,h))
        if sg<0:
            curve.extend([(19.5,-8.7,94.),(23.36,-6.16,92.9),(26.2,-4.6,92.6)])
        else:
            curve.extend([(18.15,13.62,94.6),(21.83,12.73,92.93)])
        curve.append(ends)
        curve=np.asarray(curve)
        envelope=np.vstack([q[0]for q in M.parts if q[5] in ['Tunic','Coat','Mantle','Sleeve_l','Sleeve_r','Waist','Lapels','Scarf','Boat','Belt_buckle','Toggle','Loop','Cape_border']or q[5].startswith('Scale_')])
        tree=cKDTree(envelope[:,[0,2]])
        for i in range(2,33):
            x,y,z=curve[i]
            ids=tree.query_ball_point([x,z],1.98)
            if ids:curve[i,1]=sg*(np.max(sg*envelope[ids,1])+.59+1.17*np.exp(-((z-98)/3.1)**2))
        # Stretch over a change of slope before meeting the next panel.
        for _ in range(6):
            yy=gaussian_filter1d(curve[:,1],1.33)
            curve[2:-1,1]=sg*np.maximum(sg*yy[2:-1],sg*curve[2:-1,1])
        length=np.r_[0,np.cumsum(np.linalg.norm(np.diff(curve,axis=0),axis=1))]
        C=PchipInterpolator(length,curve)(np.linspace(0,length[-1],92))
        if sg>0:
            C[:,1]+=.72*np.exp(-((C[:,2]-116.7)/5.)**2) if combat else 0.
            C[:,0]+=.98*np.exp(-((C[:,2]-94.4)/3.25)**2)
        tangent=unit(np.gradient(C,axis=0))
        reference=C-[0,1.15,0];reference[:,2]=np.maximum(C[:,2]-130,0)*1.94;reference[:,0]*=.44
        width=unit(np.cross(reference,tangent));up=unit(np.cross(tangent,width))
        section=np.array([[-1.23,-.12],[-1.23,.12],[-1.11,.21],[0,.27],[1.11,.21],[1.23,.12],[1.23,-.12],[-1.23,-.12]])
        strap=C[:,None]+section[None,:,0:1]*width[:,None]+section[None,:,1:2]*up[:,None]
        w=coat.wt(C)
        w[C[:,2]>125]=cape.wt(C[C[:,2]>125])
        for j in range(len(C)):
            w[j]=mix(w[j],pack_binding(),smooth((98.6-C[j,2])/7.2))
            w[j]=mix(w[j],solid('spine_05'),smooth((C[j,2]-134.)/6.))
        for i in range(2):
            w=np.stack([mix(mix(w[max(0,k-1)],w[min(k+1,len(w)-1)],.5),q,.59)for k,q in enumerate(w)])
        surface('Strap_front' if sg>0 else 'Strap_back',strap,np.repeat(w[:,None],len(section),1),'Leather')
        for k in [-1,1]:thin_tube('Strap_seam',C+.94*k*width+.243*up,.044,w,'Book',4)
        if sg>0:
            i=int(np.argmin(abs(C[:,2]-112)))
            shape=np.stack([width[i],up[i],tangent[i]],1)
            hardware('Slider',C[i]+up[i]*.14,[1.49,.25,1.33],w[i],'Brass',shape)
            hardware('Tongue',C[i]+up[i]*.41,[1.04,.12,.82],w[i],'Leather',shape)
def boots(sign):
    side='l' if sign>0 else 'r'
    x=solid('foot_'+side);t=solid('calf_'+side)
    def ring(z,cx,cy,rx,ry,power=1):
        ph=np.linspace(0,2*np.pi,41)
        sn,cs=np.sin(ph),np.cos(ph)
        sn=np.sign(sn)*np.abs(sn)**power;cs=np.sign(cs)*np.abs(cs)**power
        toe=float(smooth((5.4-z)/2.45))
        return np.stack([(cx+toe*.79)*sign+(rx+.29*toe)*sn+ry*cs*.154*sign,cy+ry*cs,np.full_like(ph,z)],1)
    def tube(label,rows,mat):
        verts=np.stack([ring(*row)for row in rows])
        W=np.array([mix(x,t,float(smooth((r[0]-6)/6))) for r in rows])
        surface(label,verts,np.repeat(W[:,None],41,axis=1),mat)
    tube('Boot_'+side,[(35.6,12.8,-1.55,7.18,7.33),(35.4,12.8,-1.55,7.38,7.48),(32,12.8,-1.55,7.21,7.37),
        (28,13.,-1.48,6.97,6.93),(24,13.1,-1.3,6.2,6.2),(19,13.2,-.9,5.15,5.42),(15.,13.25,-.58,4.47,5.05),
        (14,13.26,-.49,4.84,5.41),(13.38,13.32,-.44,4.55,5.08),(12.64,13.44,-.4,4.72,5.18),(11.1,13.39,-.2,4.35,5.35),
        (9,13.51,.2,4.33,6.1),(7.,13.76,1.5,4.77,7.56),(6.1,14.08,3.3,4.86,9.47,.86),(5.3,14.43,5.1,5.02,11.19,.78),
        (4.2,14.74,7.3,5.5,13.65,.69),(3.48,14.76,7.55,5.65,13.96,.64),(1.97,14.78,7.68,5.74,14.24,.64),(.87,14.78,7.68,5.71,14.24,.63)],'Boot')
    tube('Welt_'+side,[(1.93,14.78,7.68,5.7,14.18,.64),(1.73,14.78,7.68,6.,14.56,.64),
            (.19,14.78,7.68,5.9,14.43,.64),(-.12,14.78,7.68,5.57,14.29,.64),(-.12,14.78,7.68,.01,.01)],'Sole')
    # Padded inward leather rim follows the calf into the tongue of the boot.
    tube('Gaiter_return',[(35.55,12.8,-1.55,7.28,7.48),(35.5,12.8,-1.55,6.67,6.72),
                            (35.24,12.8,-1.55,6.02,6.13),(34.82,12.8,-1.55,5.76,5.86)],'Boot')
    for z,cx,cy,rx,ry in [(35.4,12.8,-1.55,7.62,7.78),(18.,13.26,-.81,5.36,5.74)]:
        tube('Turned_boot_trim',[(z,cx,cy,rx-.63,ry-.63),(z+.3,cx,cy,rx,ry),(z-2.05,cx,cy,rx-.21,ry-.25),(z-2.3,cx,cy,rx-.51,ry-.5)],'Leather')
        hardware('Brass_buckle',[sign*(cx+rx),cy+1.,z-1.02],[.32,1.34,1.06],t,'Brass')
        hardware('Strap',[sign*(cx+rx+.29),cy+1.,z-1.02],[.13,1.,.68],t,'Boot')
    for z in (18.6,21.1,23.6,26.1,28.6,31.1):
        yy=np.interp(z,[18,24,31],[4.24,4.81,5.66]);xx=sign*13.98
        for sg in [1,-1]:
            thin_tube('Cross_lace',[[xx+1.55*sg,yy,z],[xx,yy+.59,z+1.08],[xx-1.55*sg,yy+.32,z+2.16]],.105,t,'Leather',5)
def quilt():
    # Brass-stitched backing above the first rank of scales and a tapered leather yoke behind them.
    rows=[];w=[]
    for z in np.linspace(126.9,108.96,28):
        t=np.linspace(-1.,1.,51)*np.interp(z,[108,114,119,126.9],[.83,1.,1.,.78])
        p=coat.ring(z,t,.79+.46*np.exp(-((z-116.8)/2.35)**2))
        rows.append(p);w.append(coat.wt(p))
    rows=np.array(rows);w=np.array(w)
    surface('Cuirass_backing',rows,w,'Ink')
    for idx in (0,-1):
        thin_tube('Cuirass_trim',rows[:,idx],.118,w[:,idx],'Brass',6)
    thin_tube('Cuirass_trim',rows[-1],.126,w[-1],'Brass',6)
    for i in (3,4):
        thin_tube('Upper_chasing',rows[i]+[0,.11,0],.076,w[i],'Brass',5)
    for side in 'lr':
        p,arm,N=M.all_layers['Sleeve_'+side]
        sub=np.arange(12,22)
        guard=p[sub]+N[sub]*.31
        surface('Arm_leather',guard,arm[sub],'Ink')
        for j in (0,-1):thin_tube('Bracer_piping',guard[j],.112,arm[j+12 if j>=0 else 21],'Brass',5)
def face_insert():
    # Collar is open at the throat. Knit a dark inset around the lower neck
    # so the sculpt's cropped base is concealed when the character leans over.
    p,w,N=M.all_layers['Scarf']
    q=p[0]
    stack=[]
    # Recess the lining under the existing turned scarf edge. Welding it to
    # the front fold would give three incident faces on the entire neck ring.
    for amount,down in [(.981,.146),(.94,.165),(.82,.29),(.68,.58),(.53,1.14),(.36,1.95),(.15,2.42),(.01,2.53)]:
        r=q.copy();r[:,:2]*=amount;r[:,2]-=down
        stack.append(r)
    surface('High_neck_lining',np.stack(stack),np.repeat(w[0][None],len(stack),0),'Ink')
def underlays():
    # The render outfit is detachable. Make actual close-fitting inner gussets
    # with native corrective weights, keeping the underlying body unmodified.
    native=M.body;v=native['v'];n=native['n'];s=native['w']
    x,y,z=v.T
    inf=np.zeros((len(v),len(names)),dtype='f')
    inf[s['v'],s['b']]=s['w']
    def facing(name,slots,mask,offset,kind):
        tris=np.vstack([native['t'][sec[1]//3:sec[1]//3+sec[2]] for sec in native['sec'] if sec[0] in slots])
        terms=tris[mask[tris].any(1)]
        idx,faces=np.unique(terms,return_inverse=True)
        ww=inf[idx];bi=np.argsort(-ww,axis=1)[:,:6];values=np.take_along_axis(ww,bi,axis=1)
        values/=np.maximum(1.e-9,values.sum(1,keepdims=True))
        slot=1
        if kind=='Linen':
            # Share a continuous yarn window of the sleeve's atlas, away from
            # its stitch and hem. Reuse existing donor seams and warp direction.
            coord=native['uv'][idx]-[1.,0.]
            x0,y0,sx,sy=charts['Sleeve_l']
            uv=([x0,y0]+(.125+.75*coord)*[sx,sy])/4096.
            slot=0
        else:uv=swatch(kind,native['uv'][idx]-[1,0])
        sheet(v[idx]+offset*n[idx],np.stack((bi,values),-1),uv,faces.reshape(-1,3)[:,::-1],slot,name)
    # Extend directly to the corresponding wrist seam without crossing fingers.
    facing('Glove_lining',[1],(abs(x)>34.)&(z<104.),.134,'Brass')
    facing('Shoulder_gusset',[0,1,3],(abs(x)>9.)&(abs(x)<20.)&(z>117)&(y<-.65),.138,'Linen')
    facing('Riding_yoke',[8,9,10,12,14],(z>70.)&(z<96.),.16,'Ink')
    # Support the metatarsals with a turned slip sole rather than duplicating toes.
    for sign in [1,-1]:
        side='l' if sign==1 else 'r'
        stride=np.linspace(0.,2*np.pi,29)
        last=[]
        for h,amt in [(2.29,.88),(1.61,1.),(.2,1.),(-.041,.95),(-.042,.012)]:
            last.append(np.stack([sign*16.38+amt*5.2*np.sin(stride),12.25+amt*8.47*np.cos(stride),np.full_like(stride,h)],1))
        surface('Insole',np.stack(last),mix(solid('foot_'+side),solid('ball_'+side),.52),'Sole')
    # The gusset spans the gap between the two moving thigh cuffs. It has
    # a bias curve under the seat and sinks back into the sewn trouser yoke.
    xx,yy=np.meshgrid(np.linspace(-1,1,21),np.linspace(-1,1,25))
    zz=75.3+8.25*yy**4+.4*xx**2
    p=np.stack([xx*(6.8-1.2*yy**2),yy*10.+1.,zz],axis=2)
    wt=np.zeros((*xx.shape,6,2))
    for i,x0 in enumerate(xx[0]):
        for j,y0 in enumerate(yy[:,0]):
            trouser=mix(solid('thigh_r'),solid('thigh_l'),smooth(.5+x0*.72))
            wt[j,i]=mix(trouser,solid('pelvis'),.24+.54*abs(y0)**3)
    surface('Seat_gusset',p,wt,'Ink',True)
if __name__=='__main__':
    for combat,mode in [(False,'Traveler'),(True,'WhiteDragon')]:
        M.parts=[];M.all_layers={}
        for key in charts:M.all_layers[key]=M.dress(key,combat,True)
        coat=Section(['Coat','Tunic']);cape=Section(['Mantle'])
        trim(combat);boots(-1);boots(1);M.fingers();underlays()
        face_insert()
        if combat:quilt();scales()
        belts();crest();front,back=satchel();bandolier(front,back,combat)
        M.export(mode)
