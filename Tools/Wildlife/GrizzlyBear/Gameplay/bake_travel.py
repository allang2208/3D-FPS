"""Bake only the approved forward displacement tracks, sampled at 60 Hz."""
from pathlib import Path
import sys,numpy as np
pounce,claws,out=map(Path,sys.argv[1:4])
tracks=[('Pounce',pounce,'travel_m'),('Sweep',claws,'AttackSingleSweep_m')]
code=['#pragma once','// Baked from R6 ground-root channels, centimetres at 60 Hz.','namespace GrizzlyTravel','{']
for role,folder,key in tracks:
    distance=np.load(folder/'Rig/BearMotion.npz')[key]*100.
    code.append('    inline constexpr float '+role+'[] = {')
    for k in range(0,len(distance),10):
        code.append('        '+', '.join('%.4ff'%v for v in distance[k:k+10])+',')
    code.append('    };')
code.append('}')
out.write_text('\n'.join(code)+'\n',encoding='utf8')
