from common11 import *
from pads9 import gaps
from depth import depth,crosscheck,triR,idsL
from PIL import Image
import soundfile as sf,av
from scipy.signal import correlate
from encode11 import gif
def evaluate():
    data={}
    v=np.load(root11/'lever.npz')
    for n in ('empty','equip'):
        a=np.load(root11/(n+'.npz'))
        b=a['bones'];m=a['m']
        p=np.load(root11/n/'evaluated.npy','r')
        r=np.load(root11/(n+'_pairs.npz'));h=r['hits']
        k=np.flatnonzero(h[:,0])
        d=depth(p,triR,idsL,k,crosscheck(p[k],triR,idsL))
        q=dict(samples=len(p),non_neighbor_self_frames=int(h[:,1:3].any(1).sum()),hand_prop_frames=int(h[:,3:].any(1).sum()),both_magazines=int((r['paircounts']>0).sum()),lever_slide=int((r['lever_crown']>0).sum()),hand_hand_frames=len(k),max_sample_inset_mm=float(d[:,0].max()*10))
        data[n]=q
        if n!='empty':continue
        before=np.load(w9/'empty.npz')
        ref=inv(before['m'][:,0])@before['m'][:,3]
        pose=inv(m[:,0])@m[:,3]
        pads=np.array([gaps(xform(p[i],inv(m[i,3])))[:3] for i in range(107,161)])
        tip=np.minimum(r['gap'],r['clear'])[186:220]*10
        angle=np.degrees(Rotation.from_matrix((b[139:244,51,:3,:3]@b[138:243,51,:3,:3].transpose(0,2,1))).magnitude())
        lengths=norm(np.diff(b[150:239,THUMB][:,:,:3,3],axis=1))
        delta=(inv(m[:,0])@m[:,1])[:,1,3]
        q.update(thumb_contact_gap_samples_mm=np.percentile(tip,[0,50,100]).tolist(),right_thumb_max_angular_step_degrees=float(angle.max()),right_thumb_bone_span=np.ptp(lengths,axis=0).tolist(),
                magazine_first_seated_sample=186,magazine_before_seat_max_matrix_error=float(abs(m[:187,3]-before['m'][:187,3]).max()),
                magazine_seated_reference_position_error_mm=float(norm(pose[186:,:3,3]-ref[186:,:3,3]).max()*10),held_pad_gaps_mm_min_median_max=np.percentile(pads*10,[0,50,100],axis=0).tolist(),
                slide_relative_positions={str(i):float(delta[i]) for i in [0,186,196,206,207,210,214,217,219,240,408]})
        print('geometry',q)
    for path in (root11/'Show').glob('*.gif'):
        with Image.open(path) as img:
            ms=0
            for i in range(img.n_frames):
                img.seek(i);img.load();ms+=img.info['duration']
            data[path.name]=dict(frames=img.n_frames,size=img.size,duration_ms=ms)
            print(path.name,data[path.name])
    for path in (root11/'Show').glob('*.mp4'):
        with av.open(str(path)) as f:
            v=f.streams.video[0]
            if not len(f.streams.audio):continue
            y=np.concatenate([a.to_ndarray().T for a in f.decode(audio=0)])
            wav=('Channels_' if '_LR' in path.name else 'Compare_')+('3' if 'Slow' in path.name else '1')+'.wav'
            x,_=sf.read(root11/'Audio'/wav,dtype='float32',always_2d=True)
            lag=[int(correlate(y[:,k],x[:,k],method='fft').argmax()-len(x)+1) for k in (0,1)]
            data[path.name]=dict(peak=float(abs(y).max()),lag_samples=lag,video_frames=v.frames)
            print(path.name,lag,v.frames)
    (root11/'Project'/'Validation.json').write_text(json.dumps(data,indent=2))
if __name__=='__main__':
    gif('Release_Slow','Release_Slow_Compact',768,20)
    evaluate()
