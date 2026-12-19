"""Compare actual evaluated skin in gun space and the supplied corrective channel in wrist space."""
from angles12 import *
from depth import depth,triR,idsL,crosscheck
import av,soundfile as sf,hashlib
from scipy.signal import correlate
from PIL import Image
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def geometry():
    data=np.load(root12/'empty.npz')
    poses=np.load(root12/'empty/evaluated.npy','r')
    old=np.load(root11/'empty/evaluated.npy','r')
    r=np.load(root12/'empty_pairs.npz');h0=r['hits']
    t=np.where(h0[:,0])[0]
    d=depth(poses,triR,idsL,t,crosscheck(poses[t],triR,idsL))
    region=wts[:,THUMB].sum(1)>.035
    contact=np.minimum(r['clear'],r['gap'])[186:220]
    geom=dict(samples=len(poses),non_adjacent_self=int(h0[:,1:3].any(1).sum()),hand_object=int(h0[:,3:].any(1).sum()),
        hand_hand_frames=len(t),max_sample_overlap_mm=float(d[:,0].max()*10),thumb_control_nearest_mm=np.percentile(contact*10,[0,50,100]).tolist(),
        control_crown_frames=int((r['lever_crown']>0).sum()),other_vertex_max_error_cm=float(abs(poses[:,~region]-old[:,~region]).max()),
        object_curve_max_delta=float(abs(data['m']-M).max()),edges_max_delta=float(abs(poses[[0,-1]]-old[[0,-1]]).max()),
        audio_unchanged=digest(root12/'Project/Audio/empty.wav')==digest(root11/'Project/Audio/empty.wav'))
    print(geom)
    record=dict(R11=measure(old,B),R12=measure(poses,data['bones']),geometry=geom)
    print('R11',record['R11']);print('R12',record['R12'])
    return record
def film():
    info={}
    for f in sorted(film12.glob('*.gif')):
        tm=0
        with Image.open(f) as img:
            for i in range(img.n_frames):
                img.seek(i);img.load();tm+=img.info['duration']
            info[f.name]=dict(size=img.size,count=img.n_frames,duration_ms=tm)
            print(f.name,info[f.name])
    for f in sorted(film12.glob('*.mp4')):
        with av.open(str(f)) as movie:
            s=movie.streams.video[0]
            row=dict(frames=s.frames,rate=float(s.average_rate))
            if len(movie.streams.audio):
                y=np.vstack([f0.to_ndarray().T for f0 in movie.decode(audio=0)])
                wav='Compare_3.wav' if 'Slow' in f.name else 'Compare_1.wav'
                x,_=sf.read(root12/'Audio'/wav,dtype='float32',always_2d=True)
                row['lag_samples']=[int(correlate(y[:,i],x[:,i],method='fft').argmax()-len(x)+1) for i in range(2)]
                row['peak']=float(abs(y).max())
            info[f.name]=row
            print(f.name,row)
    return info
if __name__=='__main__':
    record=geometry();record['media']=film()
    (source12/'ThumbReport.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf8')
