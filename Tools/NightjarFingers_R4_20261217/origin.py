"""Read the selected inspection takes from the supplied unmodified archive. Motion only."""
from library import *
from ingest import reader,arc,script
import runpy
from scipy.spatial import cKDTree
def coupled():
    get,entries=reader()
    loc='lua/weapons/mg_iw9_mike2011/'
    config=script(get(loc+'animations.lua'))
    study=here4.parent/'GModMotion'/'study.py'
    sys.argv=[str(study),'--gma',str(arc),'--class-id','mg_iw9_mike2011','--out',str(work/'Reference')]
    for k in inspects:sys.argv.extend(['--sequence',k])
    d=runpy.run_path(str(study))
    if d['meta']['model_sha256']!=sdata['sha256']:raise RuntimeError('Upstream model has changed')
    I=d['I'];H=d['H'];source_names=[n.lower() for n in d['names']]
    tracked=['j_thumb_le_'+str(v)for v in range(1,5)]+['valvebiped.bip01_l_finger0'+z for z in ('','1','2')]+['j_index_ri_'+str(v)for v in range(1,5)]+['valvebiped.bip01_r_finger1'+z for z in ('','1','2')]+['j_wrist_le','j_wrist_ri','j_mag1','j_mag2','tag_pistol_offset','j_slide','tag_camera']
    keys=[source_names.index(n) for n in tracked]
    for k in inspects:
        seq=d['seq'][k];rec=H(seq+I(seq+60))
        pp=[];rr=[]
        def save(p,r):pp.append(p);rr.append(r)
        row=d['aggregate'](I(184)+rec*100,observe_local=save)
        clip=Clip(np.array(pp),quat(np.array(rr)),row['fps'])
        timeline=oldclip(k)['t']
        world=basis(clip.sample(timeline))[:,keys]
        print(k,rec,clip.playback,len(pp),flush=True)
        z=inv(world[:,tracked.index('j_mag1')])[:,None]@world
        np.savez(work/'Reference'/(k+'.npz'),pose=world,names=tracked,rec=rec,t=timeline)
    # Derive the dimensions of the source visual magazine in the animation bone's own frame.
    for name in ('mag','xmag','xmaglrg'):
        path='models/kyo/att_vm_p55_pi_mike2011_'+name+'_v0_lod0'
        b=get(path+'.mdl');v=get(path+'.vvd')
        import struct
        word=lambda a:struct.unpack_from('<i',b,a)[0]
        def path_at(i):a=i+word(i);return b[a:b.index(b'\0',a)].decode()
        j=next(j for j in range(word(156)) if path_at(word(160)+216*j)=='j_mag1')
        M=np.eye(4);M[:3,:]=np.frombuffer(b,'<f4',12,word(160)+216*j+96).reshape(3,4)
        n=struct.unpack_from('<i',v,16)[0];begin=struct.unpack_from('<i',v,56)[0]
        pts=np.ndarray((n,3),dtype='<f4',buffer=v,offset=begin+16,strides=(48,4))
        ids=np.ndarray((n,),dtype='u1',buffer=v,offset=begin+12,strides=(48,))
        surface=xform(pts[ids==j].astype('d'),M)*S
        print(name,surface.min(0).round(2),surface.max(0).round(2))
        np.save(work/'Reference'/(name+'_pts.npy'),surface.astype('f'))
if __name__=='__main__':coupled()
