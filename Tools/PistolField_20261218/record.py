"""Encode only real, consecutive game viewport frames. No motion generation or camera edits."""
from pathlib import Path
import subprocess as sp
import numpy as np, json,csv,os,sys
import imageio_ffmpeg
ff=imageio_ffmpeg.get_ffmpeg_exe()
tool=Path(__file__).resolve().parent;job=tool.parents[1]/'Work'/tool.name
base=Path(os.getenv('FPS_FIELD_REVIEW','F:/FPSGAMEData/ArtReviews'))/tool.name
def metrics(folder):
    data=list(csv.DictReader(open(folder/'samples.csv',encoding='utf8')))
    num=lambda name:np.array([float(x[name]) for x in data])
    xyz=lambda key:np.array([num(key+'_'+i) for i in 'xyz']).T
    t=num('time');s=num('alpha');running=num('running');speed=num('speed')
    fps=round(1./np.median(np.diff(t)))
    if not (np.diff(t)>0).all():raise ValueError(folder)
    frames=[i for i in range(len(t)) if (folder/('frame_%04d.png'%i)).is_file()]
    maxdelta=lambda arr:round(float(np.max(np.linalg.norm(arr-arr[0],axis=1)))*10,4)
    run=np.where((running>0)&(s>.90))[0]
    return dict(take=folder.name,fps=fps,frames=len(frames),expected=len(data),continuous=(frames==list(range(len(t)))),peak_speed=float(speed.max()),peak_blend=float(s.max()),active_frames=len(run),
        entered=float(t[run[0]]) if run.size else None,last=float(t[run[-1]]) if run.size else None,
        end=float(s[-1]),start=float(s[0]),grip_delta_mm=maxdelta(xyz('grip')),support_delta_mm=maxdelta(xyz('off')),scale_range=np.ptp(num('scale')),sight_distance_range_mm=np.ptp(num('gun_length'))*10)
def video(folder,m):
    dest=job/'Delivery';dest.mkdir(parents=True,exist_ok=True)
    args=[ff,'-loglevel','error','-y','-framerate',str(m['fps']),'-start_number','0','-i',str(folder/'frame_%04d.png')]
    sp.run(args+['-an','-c:v','libx264','-crf','16','-preset','fast','-pix_fmt','yuv420p','-movflags','+faststart',str(dest/(folder.name+'.mp4'))],check=True)
    sp.run(args+['-filter_complex','fps=20,scale=800:450:flags=lanczos,split[a][b];[a]palettegen=max_colors=255:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle','-loop','0',str(dest/(folder.name+'.gif'))],check=True)
if __name__=='__main__':
    root=base/sys.argv[1];results={}
    for folder in root.iterdir():
        if not (folder/'samples.csv').exists():continue
        m=metrics(folder);results[folder.name]=m
        print(folder.name,m['frames'],m['peak_speed'],m['peak_blend'],m['grip_delta_mm'],m['end'],flush=True)
        if folder.name in sys.argv[2:]:
            if not(m['continuous'] and m['active_frames']>=m['fps'] and m['end']<.03):raise RuntimeError(m)
            video(folder,m)
    (job/sys.argv[1]/'summary.json').write_text(json.dumps(results,indent=2))
