"""Headless action continuity and contact measurements from the saved UE tracks."""
from sampled import *
from PIL import Image
import av
def angle(A,B):
    u=A/np.maximum(1.e-8,np.linalg.norm(A,axis=1)[:,None])
    v=B/np.maximum(1.e-8,np.linalg.norm(B,axis=1)[:,None])
    return np.rad2deg(np.arccos(np.clip((u*v).sum(1),-1.,1.)))
def distance(dx):return np.linalg.norm(dx,axis=-1)
s=live()
metadata=read(work/'sampled.json.gz')['sha256']
result={'packages':metadata}
for tag,release in [('Death',20),('DeathDown',97)]:
    a=s[tag];expected=np.load(work/(tag+'.npy'))
    wp=np.load(work/(tag+'_weapon.npy'))
    geom=np.asarray(read(source/'Halberd/LOD0.json.gz')['positions'])
    drop=lambda k:transform(wp[k],geom)
    held=transform(halberd(a[release]),geom)
    delta=distance(held-drop(release))
    pose=dict(release=release,end_hands_cm=[loc(a[-1],n).tolist() for n in ('hand_l','hand_r')],
        grip_max_deviation_cm=float(delta.max()),
        grip_handoff_cm=float(distance(transform(halberd(a[release]),[0,0,62])-transform(wp[release],[0,0,62]))),
        start_contact_cm=float(drop(release)[:,2].min()),floor_cm=float(min(drop(i)[:,2].min() for i in range(release,145))),
        drift_last_10_cm=float(distance(drop(134)-drop(144)).max()))
    for side in 'lr':
        for part,chain in [('elbow',('upperarm','lowerarm','hand')),('knee',('thigh','calf','foot'))]:
            u,m,e=[loc(a,t+'_'+side)for t in chain]
            flex=angle(m-u,e-m)
            pose[part+'_'+side]=dict(final_flexion=float(flex[-1]),peak_flexion=float(flex.max()),
                link_length_variation_cm=float(max(np.ptp(distance(m-u)),np.ptp(distance(e-m)))))
    z=[]
    for f,frame in enumerate(a):
        pts=skin(frame)
        z.append([float(pts[i:i+n,2].min()) for _,i,n in shape['regions'][:-1]])
    pose['floor_by_part_cm']=dict(zip([row[0] for row in shape['regions'][:-1]],np.min(z,axis=0).tolist()))
    pose['peak_joint_delta_cm']=float(max(distance(loc(a,k)-loc(expected,k)).max() for k in ['head','hand_r','hand_l','foot_r','foot_l','pelvis']))
    result[tag]=pose
    print(tag,'tip delta',pose['grip_max_deviation_cm'],'drift',pose['drift_last_10_cm'],'minima',pose['floor_by_part_cm'])
    print('angles',pose['knee_l'],pose['elbow_r'])
    assert pose['grip_max_deviation_cm']<.2 and pose['floor_cm']>=-.2 and pose['peak_joint_delta_cm']<.15
for file in sorted(review.glob('*.mp4')):
    with av.open(str(file)) as src:
        st=src.streams.video[0]
        st.codec_context.thread_count=2
        pts=[f.time for f in src.decode(video=0)]
        fps=float(st.average_rate)
        assert len(pts)==(259 if file.stem=='ground' else 206)
        assert max(abs(np.diff(pts)-1./fps))<.0001
        result[file.name]=dict(count=len(pts),fps=fps,width=st.width,height=st.height)
for file in sorted(review.glob('*.gif')):
    with Image.open(file) as im:
        delay=[]
        for i in range(im.n_frames):
            im.seek(i);delay.append(im.info['duration'])
        result[file.name]=dict(count=len(delay),ms=sum(delay),width=im.width,height=im.height)
        print(file.name,im.size,len(delay),sum(delay))
(batch/'contact.json').write_text(json.dumps(result,indent=2))
