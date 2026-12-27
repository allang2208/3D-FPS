"""Free-flight and ground contact for the 189 cm halberd, baked at 8 substeps per frame."""
from rig import *
from scipy.spatial import ConvexHull
from scipy.spatial.transform import Rotation
from math import exp
geo=np.asarray(read(source/'Halberd/LOD0.json.gz')['positions'])
hull=geo[ConvexHull(geo).vertices]
pivot=np.array([0.,0.,114.])
points=(hull-pivot)*.01
# Unit mass inertia tensor. Roll about the shaft is far less expensive
# than tumbling end over end.
diagonal=np.diag([1/.323,1/.323,1/.0039])
def bake(W,release):
    seq=halberd(W)
    p=transform(seq[release],pivot)*.01
    R=seq[release,:3,:3].copy()
    vel=(p-transform(seq[release-2],pivot)*.01)*30
    ang=Rotation.from_matrix(R@seq[release-2,:3,:3].T).as_rotvec()*30
    dt=1/480
    hits=[];last_touch=-1
    for fr in range(release+1,len(seq)):
        for step in range(8):
            vel[2]-=9.81*dt
            p+=vel*dt
            R=Rotation.from_rotvec(ang*dt).as_matrix()@R
            I=R@diagonal@R.T
            z=points@R[2]+p[2]
            minimum=z.min()
            if minimum<=.0018:
                p[2]+=.0018-minimum
                if not hits or fr-last_touch>1:hits.append(fr)
                last_touch=fr
                # Sequential impulses at each end. Only contacts actually
                # approaching the floor receive normal or friction impulses.
                candidates=np.argsort(z)[:24]
                for _ in range(2):
                    for i in candidates:
                        if z[i]>minimum+.0012:break
                        r=R@points[i]
                        v=vel+np.cross(ang,r)
                        if v[2]>=0:continue
                        n=np.array([0.,0.,1.]);tau=np.cross(r,n)
                        bounce=.19 if v[2]<-.72 else 0.
                        impulse=-(1.+bounce)*v[2]/(1.+tau@I@tau)
                        vel[2]+=impulse;ang+=I@tau*impulse
                        v=vel+np.cross(ang,r);v[2]=0.
                        tang=unit(v);torque=np.cross(r,tang)
                        stick=min(.49*impulse,np.linalg.norm(v)/(1.+torque@I@torque))
                        vel-=stick*tang;ang-=I@torque*stick
                ang*=exp(-3.5*dt)
                vel[:2]*=exp(-.95*dt)
            else:ang*=exp(-.25*dt)
        seq[fr]=m4(R,p*100-R@pivot)
        if fr>release+30 and np.linalg.norm(ang)<.05 and np.linalg.norm(vel)<.008 and z.min()<.003:
            seq[fr:]=seq[fr]
            break
    return seq,hits

def makefile():
    groups=[]
    report={}
    for key,start in [('Death',20),('DeathDown',97)]:
        W=np.load(work/(key+'.npy'))
        seq,hits=bake(W,start)
        clip=[]
        for index,T in enumerate(seq):
            # The existing static mesh uses the right-hand grip as its local origin.
            trans=transform(T,[0,0,62])
            q=Rotation.from_matrix(T[:3,:3]).as_quat()
            if index and np.dot(q,clip[-1][3:])<0:q=-q
            clip.append(np.r_[trans,q])
        np.save(work/(key+'_weapon.npy'),seq)
        seq=np.array(clip)
        last=len(seq)-1
        while last>start+1 and np.linalg.norm(seq[last,:3]-seq[-1,:3])<.03 and np.linalg.norm(seq[last,3:]-seq[-1,3:])<.0003:last-=1
        first=seq[start]
        table=seq[start:min(last+3,len(seq))]
        lines=['    {'+', '.join(f'{x:.7f}f' for x in row)+'},' for row in table]
        groups.append('constexpr int32 '+key+'Release = '+str(start)+';\nconstexpr FDropKey '+key+'Keys[] = {\n'+'\n'.join(lines)+'\n};')
        report[key]=dict(release=start,first_contact=hits[0],impacts=hits,at_release=first.tolist(),end=seq[-1].tolist(),settle=last+1)
        print(key,hits,'start',first,'end',seq[-1],'stopped',last,flush=True)
    text='// Generated from the selected guard rig by Tools/PriestessGuardSet/DeathR1/drop.py. Centimetres, 60 Hz.\n'+'\n'.join(groups)+'\n'
    dest=project/'Source/FPSGAME/Monsters/PriestessGuardDrop.inl'
    if not dest.exists() or dest.read_text(encoding='utf8')!=text:
        dest.write_text(text,encoding='utf8')
    (batch/'drop.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':makefile()
