"""Isolated UV1 projection charts. UV0 never participates in packing."""
import sys,os,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths_r import *
sys.path.insert(0,str(W/'deps'))
import xatlas,numpy as np
for key in sys.argv[1:]:
    d=np.load(W/(key+'-lo.npz'));v=d['v'];f=d['f']
    c=xatlas.ChartOptions();c.max_iterations=1;c.normal_deviation_weight=2.8;c.fix_winding=True
    p=xatlas.PackOptions();p.resolution=4096;p.padding=5;p.rotate_charts=True;p.bilinear=True
    a=xatlas.Atlas();a.add_mesh(v*1000.,f.astype(np.uint32))
    print('start',key,len(f),flush=True)
    a.generate(c,p)
    mapping,idx,uv=a[0]
    assert (mapping[idx]==f).all()
    uv=uv[idx].astype('f')
    np.save(W/(key+'-atlas.npy'),uv)
    print(key,a.width,a.height,a.chart_count,a.utilization,flush=True)
    write(W/(key+'-atlas.json'),dict(charts=a.chart_count,size=[a.width,a.height],packing=a.utilization))
