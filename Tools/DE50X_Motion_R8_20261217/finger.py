"""Correct V9 index chains in prop space. Preserve sampling, base pose and source arm events."""
from transfer import *
from contacts6 import project,W
from collision import envelope
from scipy.ndimage import gaussian_filter1d as gauss
def blend(a,b,t):
    return unit(a+(b-a)*t[:,None])
def fingerfit():
    data=np.load(w7/'inspect.npz');orig=data['bones'];m=data['m'];p=data['p']
    b=orig.copy()
    h=inv(m[:,0])
    clip=Clip('inspect')
    motion=basis(clip.sample(np.arange(len(p))/180))
    report={}
    active=[]
    for side,letter in [('r','ri'),('l','le')]:
        ix=[index['index_%02d_%s'%(k,side)] for k in [1,2,3]]
        space=h[:,None]@orig[:,ix]
        dirs=space[:,:,:3,1].copy()
        d0=motion[:,clip.names.index('tag_pistol_offset')]
        src=np.stack([(inv(d0)@motion[:,clip.names.index('j_index_'+letter+'_'+str(k))])[:,:3,0] for k in [1,2,3]],axis=1)
        curl=np.sum(src[:,0]*src[:,2],axis=1)
        inner=space[:,0,:3,3].copy()
        if side=='r':
            # Near extension the bind pose is already straight. A second extension would reverse the joints.
            act=gauss(smooth(.36,.94,curl),1.25)
            inner+=act[:,None]*[-.09,0.,.1]
            target=dirs.copy()
            for j in range(3):
                align=unit(np.array([-.112-j*.029,1.,.485-j*.079])+(.24*(src[:,j]-src[600,j])))
                target[:,j]=blend(target[:,j],align,act)
            dirs=target
        else:
            # Follow contact in slide coordinates, including its full displacement during inspection.
            key=(inv(m[:,1])@orig[:,ix[0]])[:,:3,3]
            reach=norm(key-np.array([.78,32.95,-.88]))
            act=gauss(smooth(6.4,1.65,reach),2.0)
            inner+=act[:,None]*[.26,.0,.04]
            for j,v in enumerate([[.53,.64,-.55],[.045,-.015,-.999],[-.095,-.844,-.544]]):
                target=unit(np.array(v)+.27*(src[:,j]-src[600,j]))
                dirs[:,j]=blend(dirs[:,j],target,act)
        old=space[:,:,:3,1]
        # Swing/yaw from the source. No independent axial spin at the two distal hinges.
        new=[]
        for i,j in enumerate(ix):
            aim=dirs[:,i]
            rot=between(old[:,i],aim)@space[:,i,:3,:3]
            if i:
                base=new[-1]@bind[ix[i-1],:3,:3].T@bind[j,:3,:3]
                rot=turn(rot,between(base[:,:,1],aim)@base,act*.87)
                offset=bind[ix[i-1],:3,:3].T@(bind[j,:3,3]-bind[ix[i-1],:3,3])
                inner=inner+mv(new[-1],offset)
            new.append(rot)
            b[:,j]=m[:,0]@mat(rot,inner)
        seg=norm(np.diff(b[:,ix][:,:,:3,3],axis=1))
        deg=np.degrees(np.arccos(np.sum(dirs[:,:2]*dirs[:,1:],axis=2).clip(-1,1)))
        score=np.maximum(act,np.max(norm(b[:,ix][:,:,:3,3]-orig[:,ix][:,:,:3,3]),axis=1))
        if side=='l':
            # Outside the slide contact, retain the approved magazine-contact surface.
            # The underlying chain is still rigid. Let the knuckle share the residual.
            slide_zone=smooth(7.2,3.5,reach)
            follow=(1.-slide_zone[:,None])*(space[:,2,:3,3]-(h@b[:,ix[2]])[:,:3,3])*.48
            for j in ix:b[:,j,:3,3]+=mv(m[:,0,:3,:3],follow)
            score=smooth(6.75,3.35,reach)*smooth(528.,549.,np.arange(len(p)))
        else:score=smooth(.001,.12,score)
        active.append((ix,score))
        report[side]=dict(before_cm=norm(np.diff(orig[600,ix,:3,3],axis=0)).tolist(),after_cm=seg[600].tolist(),arc_deg=deg[600].tolist(),length_span_cm=np.ptp(seg,axis=0).tolist())
    for start in range(0,len(p),96):
        ids=slice(start,start+96)
        skin=deform(b[ids])
        for ix,act in active:
            weight=wts[:,ix].sum(1)
            zone=weight>.001
            w=act[ids,None]*smooth(.001,.84,weight[zone])
            x=p[ids]
            x[:,zone]+=w[:,:,None]*(skin[:,zone]-x[:,zone])
    # Contact on the skin only, fading out beyond the corrected digits.
    fade=np.zeros((len(p),len(ref)),dtype='f')
    for ix,act in active:
        w=wts[:,ix].sum(1)
        fade+=act[:,None]*smooth(.001,.34,w)
    for start in range(0,len(p),140):
        ids=slice(start,start+140)
        x=p[ids].copy()
        project(x,m[ids],.065,(0,1,2,3,0,1),5)
        envelope(x,m[ids],(0,1,3),.075)
        p[ids]+=(x-p[ids])*fade[ids,:,None]
    # Keep the index pad on the actual right face of the moving trim during the approach.
    support=wts[:,[index['index_%02d_l'%j] for j in (1,2,3)]].sum(1)
    for i in range(527,556):
        loc=xform(p[i],inv(m[i,1]))
        x,y,z=loc.T
        w=smooth(527,536,i)*smooth(556,543,i)*smooth(1.05,1.85,x)*smooth(-2.5,-4,z)*smooth(-7.5,-6,z)*smooth(2.7,.65,np.abs(y-35.8))*smooth(.05,.87,support)
        p[i]+=np.outer(w*np.logaddexp(0.,(2.35-x)*12)/12,m[i,1,:3,0])
    print(report)
    (work/'Project/Finger.json').write_text(json.dumps(report,indent=2))
    np.savez(work/'inspect.npz',p=p,bones=b,m=m,contact=data['contact'])
if __name__=='__main__':fingerfit()
