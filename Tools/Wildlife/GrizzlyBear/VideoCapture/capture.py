"""Batch the ComfyUI-MoCapAnything-V2 engine in the offline environment.
Run in a private staging workspace, independent of the user's ComfyUI session.
"""
import os, sys, json, time, gc, shutil
from pathlib import Path
repo=Path(sys.argv[1])
stage=Path(sys.argv[2])
sys.path.insert(0,str(repo))
os.chdir(repo)
import wincompat
from win.engine import MocapEngine
import torch

start=time.perf_counter()
engine=MocapEngine(log=lambda msg: print(msg,flush=True))
print('Device',torch.cuda.get_device_name(0), 'Load seconds',time.perf_counter()-start,flush=True)
for name in sys.argv[3:]:
    target=stage/'raw'/(name+'.bvh')
    if target.exists():
        continue
    t0=time.perf_counter()
    torch.cuda.reset_peak_memory_stats()
    print('Processing',name,flush=True)
    capture=engine.run(str(stage/'inputs'/(name+'.mp4')), 'Grizzly', str(target),
                       fmt='bvh', work_root=str(stage/'take'/name), use_sam=False,
                       start=0., seconds=8., keep_work=True, stabilize='off',
                       foot_lock=False, in_place=False)
    work=Path(capture['work_dir'])
    for suffix in ('_pose_pred.npy','_rot6d_pred.npy'):
        source=next((work/'out').rglob('*'+suffix))
        shutil.copy2(source,stage/'raw'/(name+suffix))
    receipt={'input':name,'device':torch.cuda.get_device_name(0),'frames':capture['frames'],
             'elapsed_s':round(time.perf_counter()-t0,2),
             'max_torch_allocated_mib':round(torch.cuda.max_memory_allocated()/2**20),
             'max_torch_reserved_mib':round(torch.cuda.max_memory_reserved()/2**20),
             'clip_fps':30,'sample_rate_source':24,'stabilize':'off','SAM2':False,
             'background':'BiRefNet','target':'Grizzly','work_dir':str(work)}
    (stage/'raw'/(name+'.json')).write_text(json.dumps(receipt,indent=2),encoding='utf8')
    print('WROTE',receipt,flush=True)
    gc.collect()
    torch.cuda.empty_cache()
