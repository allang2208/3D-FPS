"""Calibrate shoulder webbing on measured left/right shoulder forms. Preserve the original game straps."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from carry import *
import numpy as np
out=cache/'Cloth'
out.mkdir(parents=True,exist_ok=True)
def measure():
    from surface import shape,red
    forms={};native=contact_map('Before')
    for sex in rigs:
        for hand,sign in [('L',-1),('R',1)]:
            samples=[]
            for g in sets:
                for item in bags:
                    ref=native[sex,item,g['pieces'][1]]['harness']
                    v=shape(ref)[1]['v'];valid=(red(ref)<.3)&(v[:,0]*sign>5.)&(v[:,0]*sign<18.)&(abs(v[:,1]+.5)<9)
                    if not valid.any():continue
                    high=v[valid,2].max()
                    arch=v[valid&(v[:,2]>high-7)]
                    if len(arch)<15:continue
                    w=np.ptp(np.percentile(arch[:,0],[4,96]))
                    # Sagitta fit of the webbing arch in the sagittal plane.
                    r=np.sum((arch[:,1]+.5)**2)/(2.*np.maximum(high-arch[:,2]-.23,.15).sum())
                    samples.append([w,r])
            width,radius=np.median(samples,axis=0)
            width=float(np.clip(width,3.,6.8));radius=float(np.clip(radius,4.5,9.5))
            forms[sex+hand]=dict(drop=np.linspace(0.,width,5).tolist(),outer=(radius*np.array([.97,1.,1.02,1.,.97])).tolist(),
                bend=.00034,gsm=420,stretch=960,ease=1.007,samples=np.array(samples).tolist())
    save(out/'measure.json',forms)
def solve(mode):
    # Share the approved GarmentCode -> FashionCraft -> Newton pipeline, isolate the cutting board by run.
    code=(tools.parent/(mode+'.py')).read_text(encoding='utf-8-sig')
    code=code.replace("work/'SleeveR1/","out/'").replace("work/'SleeveR1'","out").replace('ArmourLining','CarrySaddle').replace('Armour | fitted linings R1','Carry | shoulder webbing')
    code=code.replace('target_edge_m=.011','target_edge_m=.005').replace('radius_cm=1.65','radius_cm=.72')
    code=code.replace('rows=37;n=36','rows=13;n=56').replace('Sleeve.fcraft','Saddle.fcraft')
    code=code.replace('return np.stack([i*.36+rad*np.cos(s*2*np.pi),rad*np.sin(s*2*np.pi),z],axis=-1)','return np.stack([i*.36+z,rad*np.cos(s*2*np.pi),rad*np.sin(s*2*np.pi)],axis=-1)')
    code=code.replace("source/'SurfaceR2/Maps'","author/'Cloth/Maps'")
    if mode=='lining_maps':
        code=code[:code.index('palette=dict(')]+"palette=dict(Webbing=([51.,35.],[.11,.107,.095],2))\n"+code[code.index('for name,(warp,'):]
    exec(compile(code,str(tools.parent/(mode+'.py')),'exec'),dict(globals(),out=out))
if __name__=='__main__':
    if sys.argv[1]=='measure':measure()
    else:solve(sys.argv[1])
