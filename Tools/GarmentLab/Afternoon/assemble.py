"""Assemble close-view travelling and battle outfits. Coordinates and weights stay in native Kaitlin space."""
from loom import charts,swatches,unit,root,a,g
import json,numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter
rig=json.loads((a/'rig.json').read_bytes());names=[j['name'] for j in rig['bones']]
body=np.load(a/'form.npz');V=body['v'];N=body['n'];W=body['w'];doc=np.load(a/'tailored.npz')
def solid(name):
    t=np.zeros((6,2));t[0]=[names.index(name),1.]
    return t
def sheet(p,w,uv,tri,slot,tag):
    P=np.array(p).reshape(-1,3)
    Q=np.asarray(w)
    if Q.shape==(6,2):Q=np.broadcast_to(Q,(len(P),6,2))
    Q=Q.reshape(len(P),6,2)
    UV=np.asarray(uv).reshape(-1,2);T=np.array(tri,dtype=int).reshape(-1,3)
    parts.append((P,Q,UV,T,slot,tag))
def grid(r,c):
    s=np.arange(r*c).reshape(r,c)[:-1,:-1];q=s+1
    return np.stack([np.stack([s,q,q+c],-1),np.stack([s,q+c,s+c],-1)],2).reshape(-1,3)
def swatch(name,uv):
    index=swatches.index(name)
    return (np.array([index%4,index//4])+np.asarray(uv)*.88+.06)/[4,2]
def surface(name,p,w,kind,flip=False,faces=None,uv=None):
    h,n=p.shape[:2]
    if faces is None:faces=grid(h,n)
    if uv is None:uv=np.stack(np.meshgrid(np.linspace(0,1,n),np.linspace(0,1,h)),axis=-1)
    sheet(p,w,swatch(kind,uv),faces[:,::-1] if flip else faces,1,name)
def loop(p):return np.concatenate((p,p[:,:1]),axis=1)
def dress(key,combat,fitted=False):
    p=doc[key].copy();w=doc[key+'_w'].copy();tag=key.split('_')[0]
    if key!='Coat':p=loop(p);w=loop(w)
    h,n=p.shape[:2];Y,X=np.meshgrid(np.linspace(0,1,h),np.linspace(0,1,n),indexing='ij')
    if combat and not fitted:
        if tag=='Coat':
            # Sweep a folded lapel out from under the cuirass. Release two separate tails behind the hips.
            s=np.sign(p[:,:,0]);z=p[:,:,2];b=np.clip((p[:,:,1]+.3)/9.,0,1)*np.clip((z-70)/15,0,1)
            p[:,:,0]+=s*b*3.2*np.exp(-((z-108)/26)**2)
            p[:,:,1]-=b*2.8
            p[:,:,2]+=9.2*Y**3+3.6*Y**4*np.cos(4*np.pi*X)
            p[:,:,0]+=s*np.clip((105-z)/19,0,1)*np.exp(-((X-.5)/.069)**2)*4.1
        if tag=='Mantle':
            p[:,:,2]+=Y**1.7*(3.4+3.65*np.cos(2*np.pi*X))
            p[:,:,1]+=np.maximum(p[:,:,1],0)*.067
        if tag=='Tunic':
            p[:,:,2]+=1.2*Y**3
    if tag=='Scarf' and not fitted:
        p[:,:,1]+=np.maximum(p[:,:,1],0)*.15
    xx,yy,ww,hh=charts[key]
    uv=np.stack((xx+.5+X*(ww-1),yy+.5+Y*(hh-1)),-1)/4096
    normal=unit(np.cross(np.gradient(p,axis=1),np.gradient(p,axis=0)))
    if key!='Coat':normal[:,0]=normal[:,-1]=unit(normal[:,0]+normal[:,-1])
    faces=grid(h,n)
    keep=np.ones((h-1,n-1),bool)
    if combat and not fitted and tag in ('Mantle','Coat','Tunic'):
        # A rear vent, two sockets over the shoulder blades, and matching under-layer exits.
        centers=(p[:-1,:-1]+p[1:,1:])*.5
        u,v,z=centers.transpose(2,0,1)
        if tag in ('Coat','Tunic'):
            keep&=~((v<0)&(np.abs(u)<(6.6 if tag=='Coat' else 5.8))&(z<99))
        keep&=~((v<0)&(abs(abs(u)-9.6)<4.1)&(z>119)&(z<133))
        faces=faces[np.repeat(keep.ravel(),2)]
    sheet(p,w,uv,faces,0,key)
    # Exposed edges are physically rolled back into the lining including the split and socket boundaries.
    edges=np.vstack((faces[:,[0,1]],faces[:,[1,2]],faces[:,[2,0]]))
    _,idx,freq=np.unique(np.sort(edges,axis=1),axis=0,return_index=True,return_counts=True)
    edges=edges[idx[freq==1]]
    if key!='Coat':edges=edges[~(((edges%n)==0).all(1)|((edges%n)==n-1).all(1))]
    ref=np.unique(edges)
    flat=p.reshape(-1,3);norm=normal.reshape(-1,3)
    wr=w.reshape(-1,6,2);texture=uv.reshape(-1,2)
    # Ringwise bevel and rolled return. Weights are shared with the exterior cloth.
    inset=np.zeros_like(flat)
    for u,v in edges:
        delta=unit(np.cross((norm[u]+norm[v])*.5,flat[v]-flat[u]))
        inset[u]+=delta;inset[v]+=delta
    direction=unit(inset[ref]);depth=(.25 if tag in ['Scarf','Mantle'] else .16) if fitted else (.36 if tag in ['Scarf','Mantle'] else .245)
    pts=np.vstack((flat[ref],flat[ref]-.35*depth*norm[ref]-.24*depth*direction,flat[ref]-depth*norm[ref],flat[ref]-depth*norm[ref]+.69*direction))
    vs=np.searchsorted(ref,edges);count=len(ref);faces=[]
    for j in range(3):
        u,v=(vs+j*count).T
        faces.extend([np.stack([v,u,u+count],1),np.stack([v,u+count,v+count],1)])
    q=np.tile(texture[ref],(4,1))
    for j in range(1,4):q[j*count:(j+1)*count]+=np.array([j*.7,j*1.4])/4096.
    sheet(pts,np.tile(wr[ref],(4,1,1)),q,np.vstack(faces),0,key+'_fold')
    return p,w,normal

def thin_tube(name,path,radius,binding,material,res=7):
    path=np.asarray(path);tangent=unit(np.gradient(path,axis=0))
    ref=np.eye(3)[np.argmin(np.abs(tangent[0]))]
    xx=[unit(np.cross(tangent[0],ref))]
    for u in tangent[1:]:xx.append(unit(xx[-1]-u*np.dot(xx[-1],u)))
    xx=np.array(xx);yy=unit(np.cross(tangent,xx))
    ph=np.linspace(0,np.pi*2,res+1)
    pts=path[:,None]+radius*(xx[:,None]*np.cos(ph)[None,:,None]+yy[:,None]*np.sin(ph)[None,:,None])
    if np.ndim(binding)==3:binding=np.repeat(binding[:,None],res+1,1)
    surface(name,pts,binding,material)

def hardware(name,mid,ext,wt,mat,rot=None,bevel=.12,seg=2):
    # Six bevelled faces, projected onto a rounded box. Major axes follow the strap.
    p=np.array(mid);e=np.array(ext);b=np.minimum(min(e)*.76,bevel)
    for k in range(3):
        i=(k+1)%3;j=(k+2)%3
        for side in [-1,1]:
            def axis(r):return np.array([-r,-r+b,r-b,r])
            x,y=np.meshgrid(axis(e[i]),axis(e[j]))
            q=np.zeros((*x.shape,3));q[:,:,k]=side*e[k];q[:,:,i]=x;q[:,:,j]=y
            u=np.clip(q,b-e,e-b)
            q=u+unit(q-u)*b
            if rot is not None:q=q@rot.T
            surface(name,p+q,wt,mat,flip=side<0)

def boots(s):
    side='l' if s>0 else 'r';foot=solid('foot_'+side);calf=solid('calf_'+side)
    # Last follows the outward toe angle and the leather bell follows each shank.
    def last(z,x,y,rx,ry,n=32):
        th=np.linspace(0,2*np.pi,n+1);sn=np.sin(th);cs=np.cos(th)
        return np.stack([x*s+rx*sn+ry*cs*.175*s,y+ry*cs,np.full_like(sn,z)],-1)
    def lathe(key,rows,mat):
        pts=np.stack([last(*row) for row in rows])
        wt=np.stack([calf if q[0]>10 else foot for q in rows]);wt=np.repeat(wt[:,None],pts.shape[1],1)
        surface(key,pts,wt,mat)
    lathe('Boot_'+side,[(35,12.5,-1.1,8.5,8.55),(34.3,12.5,-1.1,8.6,8.65),(32,12.5,-1.1,8.0,8.3),(29,12.8,-1.5,7.7,8.1),(22,13.1,-1.1,6.45,6.6),(16,13.2,-.65,5.6,5.9),(14,13.3,-.5,5.8,6.1),(13.3,13.3,-.5,5.45,5.8),(12.4,13.4,-.4,5.7,6.2),(10,13.5,-.2,5.2,6.3),(8,13.8,1.3,5.18,7.8),(6.7,14,3.4,5.19,9.9),(5.4,14.55,6.1,5.5,12.5),(4.7,14.9,7.4,5.8,13.8),(2.5,15,7.5,6.,14.1),(1.25,15,7.5,6.1,14.)],'Boot')
    lathe('Welt_'+side,[(2,15,7.5,6.,14.),(1.85,15,7.5,6.4,14.4),(1.4,15,7.5,6.4,14.35),(.15,15,7.5,6.21,14.21),(.05,15,7.5,.04,.04)],'Sole')
    for z,x,y,rx,ry in [(34.9,12.5,-1.1,8.88,8.95),(17.4,13.2,-.65,6.21,6.51)]:
        lathe('Turned_boot_trim',[(z,x,y,rx-.52,ry-.48),(z+.21,x,y,rx,ry),(z-2.4,x,y,rx,ry),(z-2.62,x,y,rx-.62,ry-.51)],'Leather')
        hardware('Brass_buckle',[s*(x+rx),y+1,z-1.1],[.38,1.67,1.26],calf,'Brass')
        hardware('Strap',[s*(x+rx+.32),y+1,z-1.1],[.19,1.17,.83],calf,'Boot')
    for z in (18,21,24,27,30):
        yy=np.interp(z,[18,30],[5.2,6.98]);xx=s*13.85
        for sg in (1,-1):
            thin_tube('Cross_lace',[[xx+1.85*sg,yy,z],[xx,yy+.54,z+1.3],[xx-1.85*sg,yy+.35,z+2.6]],.145,calf,'Leather',5)
def fingers():
    # Repurpose the native isolated glove section as brass gauntlets, preserving finger deformations.
    row=next(r for r in data_sections if r[0]==2)
    idx,tri=np.unique(body['t'][row[1]//3:row[1]//3+row[2]],return_inverse=True)
    wt=np.zeros((len(V),len(names)),dtype='f')
    wt[W['v'],W['b']]=W['w']
    slots=np.argpartition(wt[idx],-8,axis=1)[:,-8:]
    scalars=np.take_along_axis(wt[idx],slots,axis=1)
    scalars/=np.maximum(scalars.sum(1,keepdims=True),1e-9)
    # Hands use six major influences just like the sewn shells.
    ids=np.argsort(-scalars,1)[:,:6];slots=np.take_along_axis(slots,ids,1);scalars=np.take_along_axis(scalars,ids,1)
    scalars/=np.maximum(scalars.sum(1,keepdims=True),1e-9)
    uv=body['uv'][idx];uv=(uv-uv.min(0))/np.maximum(uv.ptp(0) if hasattr(uv,'ptp') else np.ptp(uv,0),1.e-6)
    sheet(V[idx]+.134*N[idx],np.stack([slots,scalars],2),swatch('Brass',uv),tri.reshape(-1,3)[:,::-1],1,'Articulated_hands')
    for side in ('l','r'):
        for finger in ['thumb','index','middle','ring','pinky']:
            for j in (2,3):
                name=finger+'_0'+str(j)+'_'+side
                origin=joints[name];axis=unit(origin-joints[finger+'_0'+str(j-1)+'_'+side])
                x=unit(np.cross(axis,[0,1,0]));y=np.cross(axis,x)
                r=(.99 if j==2 else .81)*(.82 if finger=='pinky' else 1.14 if finger=='thumb' else 1.)
                arc=np.linspace(0,2*np.pi,14)
                rim=origin+r*(x*np.cos(arc)[:,None]+y*np.sin(arc)[:,None])
                thin_tube('Knuckle_ring',rim,.108,solid(name),'Boot',5)

def prong(tag,base,x,y,z,w,h,wt,mat):
    # Closed, individually ridged plates with a rolled border and a pointed low apex.
    outline=np.array([[-.92,.84],[-1,.18],[-.72,-.41],[0,-1.08],[.72,-.41],[1,.18],[.92,.84]])
    points=[];texture=[];tri=[]
    for scale,lift in [(.91,-.17),(1,.03),(.91,.2)]:
        for u,v in outline:
            point=base+x*w*u*scale+z*h*v*scale+y*(lift+.33*(1-v)-.16*u*u)
            points.append(point);texture.append([.5+.45*u*scale,.52-.41*v*scale])
    points+= [base+y*.96,base-y*.15]
    texture+=[[.48,.54],[.51,.55]]
    for i in range(7):
        j=(i+1)%7
        tri.extend([[21,14+j,14+i],[22,i,j]])
        for b in [0,7]:tri.extend([[b+i,b+j+7,b+j],[b+i,b+i+7,b+j+7]])
    # local x cross z points inward on the front of the coat.
    sheet(points,wt,swatch(mat,texture),tri,1,tag)

def plates():
    # Overlapping separate lames, no hinge crosses the waist or binds the elbow.
    for j in range(7):
        z=124.2-j*4.14
        rx=np.interp(z,[98,105,111,119,124],[18.2,16.6,16.6,18.3,19.6])
        ry=np.interp(z,[98,105,111,119,124],[14.7,13.3,13.2,16.9,17.3])
        cy=np.interp(z,[98,106,115,123],[3,3.5,2.1,1.65])
        wt=solid('spine_05' if j<2 else 'spine_04' if j<4 else 'spine_03' if j<6 else 'spine_02')
        for i in range(-4,5):
            ph=(i+(.5 if j%2 else 0))*.305
            x,y=np.sin(ph),np.cos(ph)
            pos=np.array([rx*x,cy+ry*y,z-.98*y])
            normal=unit(np.array([x/rx,y/ry,0]));tangent=np.cross(normal,[0,0,1])
            prong('Scale_'+str(j),pos,tangent,normal,np.array([0.,0.,1.]),3.14,3.37,wt,'Pearl')
    for side,sg in [('l',1),('r',-1)]:
        arm=joints['upperarm_'+side];vec=unit(joints['lowerarm_'+side]-arm)
        horizontal=unit(np.cross(vec,[0,1,0]));front=unit(np.cross(horizontal,vec))
        for j in range(4):
            for k in range(-2,3):
                ph=k*.51+.11*(j%2)
                normal=sg*horizontal*np.cos(ph)+front*np.sin(ph)
                centre=arm+vec*(4+j*3.04)+normal*(9.25-j*.37)
                prong('Pauldron',centre,np.cross(normal,-vec),normal,-vec,2.53,2.75,solid('upperarm_'+side),'Pearl')
def clasp():
    C=np.array([-5.,17.65,127.7]);wt=solid('spine_05')
    hull=np.array([[-4,0,.65],[-2,0,-1.14],[2,0,-1.14],[4,0,.65],[0,.72,-.28],[0,.71,-1.07],[-1.8,.23,.18],[-.24,.42,2.39],[1.73,.25,.18]])
    faces=[[0,1,5],[5,4,0],[4,5,2],[2,3,4],[6,4,7],[7,4,8]]
    plate=C+hull
    tex=hull[:,[0,2]]/[9.,4.]+[.5,.34]
    sheet(plate,wt,swatch('Brass',tex),np.array(faces)[:,::-1],1,'Boat')
    for row in [[0,1,5,2,3,4,0],[6,7,8],[4,7],[4,5]]:
        thin_tube('Boat_rim',plate[row],.095,wt,'Brass',6)
    hardware('Clasp_pin',C-[0,1.,0],[.49,1.65,.34],wt,'Brass')
def pack(combat):
    # A shoulder strap with a return over the back and a sliding leather keeper at the bag.
    control=np.array([[-13,-3,137.5],[-13,7,135.7],[-11,14.2,131.8],[-6,18.8,124],[-2,20.7,118],[3,18.6,110],[8,16.6,102],[15,14,94],[21.4,7.9,91],[21.8,-5,92],[15,-10.4,97],[5,-12.9,107],[-5,-15.3,116],[-11,-15.9,124],[-13,-11.6,133],[-13,-3,137.5]],float)
    if not combat:control[4:7,1]-=1.1
    path=PchipInterpolator(np.arange(len(control)),control)(np.linspace(0,len(control)-1,117))
    ts=unit(np.gradient(path,axis=0))
    outward=path-[0,1.3,0];outward[:,2]=np.maximum(path[:,2]-128,0)*3
    outward[:,0]*=.45
    width=unit(np.cross(outward,ts));up=unit(np.cross(ts,width))
    section=np.array([[-1.58,-.16],[-1.58,.12],[-1.35,.24],[0,.32],[1.37,.24],[1.58,.11],[1.58,-.15],[-1.58,-.16]])
    strap=path[:,None]+section[None,:,0:1]*width[:,None]+section[None,:,1:2]*up[:,None]
    coat=all_layers['Coat'];_,ii=cKDTree(coat[0].reshape(-1,3)).query(path)
    weight=coat[1].reshape(-1,6,2)[ii]
    surface('Strap',strap,np.repeat(weight[:,None],len(section),axis=1),'Leather')
    for s in [-1,1]:thin_tube('Strap_seam',path+1.21*s*width+.24*up,.06,weight,'Book',4)
    # Hip satchel, brass hardware, book and pencil retained in both forms.
    pivot=np.array([22.,8.8,83.8])
    y=unit(np.array([.81,.585,0]));z=np.array([0.,0.,1.]);x=np.cross(y,z)
    R=np.stack([x,y,z],axis=1);wt=solid('pelvis')
    def box(label,mid,ext,kind,r=.25):hardware(label,pivot+R@mid,ext,wt,kind,R,r)
    box('Traveller_satchel',[0,0,0],[8.85,3.08,8.9],'Boot',.98)
    box('Foldover',[0,3.2,4.35],[8.6,.68,4.4],'Leather',.56)
    box('Notebook',[.85,.34,9.2],[6.18,1.75,3.05],'Book')
    for s in [-1,1]:
        box('Book_cover',[.85,.35+1.78*s,9.1],[6.47,.15,3.45],'Ink')
        box('Keeper',[s*5,4.1,.9],[1.05,.31,5],'Boot')
        box('Buckle',[s*5,4.47,-.1],[1.43,.32,1.55],'Brass')
        box('Buckle_hole',[s*5,4.79,-.1],[.89,.12,1.02],'Leather')
    box('Blue_ribbon',[-2,2.32,10.4],[.43,.13,2.3],'Stitch')
    box('Pencil',[-7,1.4,10.6],[.36,.38,3.7],'Brass')
    box('Lead',[-7,1.4,14.6],[.15,.15,.42],'Sole')
    # Close the travel coat at the raised waist. The armour rests on the belt.
    ang=np.linspace(0,np.pi*2,61)
    band=[]
    for z0,rx,ry in [(105,16.55,13.4),(104.6,16.95,13.88),(101,17.98,14.4),(100.5,17.83,14.09)]:
        band.append(np.stack([rx*np.sin(ang),3.45+ry*np.cos(ang),np.full_like(ang,z0)],-1))
    belt=solid('spine_02')
    surface('Waist',np.array(band),belt,'Boot')
    hardware('Belt_buckle',[.2,17.86,102.86],[3.26,.45,2.66],belt,'Brass')
    hardware('Buckle_centre',[.2,18.21,102.86],[2.43,.29,1.85],belt,'Boot')
    hardware('Buckle_pin',[-.6,18.62,102.86],[2.41,.09,.17],belt,'Brass')
def finish():
    for side in ('l','r'):
        p,w,N=all_layers['Sleeve_'+side]
        for i in [-1,-4]:
            thin_tube('Wrist_seam',p[i]+N[i]*.14,.21,w[i],'Ink')
        surface('Cuff',p[-5:]+.31*N[-5:],w[-5:],'Leather')
        for j in range(5):
            i=-7-j;f=12 if side=='r' else 19
            for sg in [1,-1]:
                thin_tube('Darn',np.stack([p[i,f]+N[i,f]*.14,p[i+1,f+sg]+N[i+1,f+sg]*.14]),.096,w[i,f],'Stitch',5)
    for k,mat in [('Mantle','Ink'),('Coat','Leather'),('Tunic','Ink')]:
        p,w,N=all_layers[k]
        thin_tube('Folded_hem',p[-1],.19,w[-1],mat)
        if k=='Coat':
            for idx in [0,-1]:thin_tube('Lapels',p[:,idx],.28,w[:,idx],'Ink')
            for i in (24,28,32,36):
                l=p[i,0];r=p[i,-1]
                thin_tube('Loop',np.stack([l,(l+r)/2+[0,.6,0],r]),.19,w[i,0],'Leather')
                hardware('Toggle',l,[1.1,.39,.36],w[i,0],'Brass')
def export(name):
    points=[];weights=[];uv=[];faces=[];slots=[];section=[];offset=0
    for p,q,tex,tri,slot,tag in parts:
        points.append(p);weights.append(q);uv.append(tex);faces.append(tri+offset);offset+=len(p)
        slots.extend([slot]*len(tri))
        if section and section[-1][0]==tag:section[-1][1]+=len(tri)
        else:section.append([tag,len(tri)])
    verts=np.vstack(points);tris=np.vstack(faces);s=np.vstack(weights)
    norm=np.zeros_like(verts)
    f=np.cross(verts[tris[:,1]]-verts[tris[:,0]],verts[tris[:,2]]-verts[tris[:,0]])
    for j in range(3):np.add.at(norm,tris[:,j],f)
    norm=unit(norm)
    coords=np.vstack(uv)
    # Flatten split UV corners once. UE's MeshDescription uses opposite winding.
    bind=[]
    for row in s:
        vals=[(int(k),float(v))for k,v in row if v>.0001]
        total=sum(v for k,v in vals)
        if not vals:raise RuntimeError('Missing skin influences')
        bind.append([[k,v/total]for k,v in vals])
    data=dict(positions=verts.round(6).tolist(),normals=norm.round(7).tolist(),uv=coords.round(7).tolist(),weights=bind,
        triangles=tris[:,::-1].tolist(),slots=slots,sections=section,bones=names)
    (g/(name+'.json')).write_text(json.dumps(data,separators=(',',':')))
    (g/(name+'_parts.json')).write_text(json.dumps(dict(vertices=len(verts),triangles=len(tris),parts=section),indent=1))
    print(name,len(verts),'vertices',len(tris),'triangles')
joints={j['name']:np.array(j['tf'][:3])for j in rig['bones']}
data_sections=body['sec']
if __name__=='__main__':
    for combat,name in [(False,'Traveler'),(True,'WhiteDragon')]:
        parts=[];all_layers={}
        for key in charts:
            all_layers[key]=dress(key,combat)
        finish();boots(1);boots(-1);fingers()
        if combat:plates()
        pack(combat);clasp();export(name)
