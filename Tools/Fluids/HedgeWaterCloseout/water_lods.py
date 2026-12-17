"""Use the source parameterization, including exact octagonal rim and outflow UV phase."""
from pathlib import Path
import bpy,math,sys
import numpy as np
sys.path.insert(0,str(Path(__file__).parent))
from paths import project,src
from mathutils import Vector
from math import sin,cos,pi,sqrt
folder=src/'Meshes'
folder.mkdir(exist_ok=True,parents=True)
for level in (1,2):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.unit_settings.system='METRIC'
    kit={}
    recipe=(project/'Tools/WorldGeneration/HedgeMaze/PlanA40/export.py').read_text(encoding='utf8')
    emit_fn=recipe[recipe.index('def emit('):recipe.index('def flatten(')]
    # FBX LOD import matches by material slot name. Never append the LOD suffix to Spring_Pool/Bowl.
    emit_fn=emit_fn.replace("'Spring_'+part","'Spring_'+part.split('_L')[0]")
    exec(emit_fn)
    for key,res,r in [('Pool',160>>level,3.80),('Bowl',56>>level,.988)]:
        t=np.linspace(-r,r,res+1,dtype='f')
        x,y=np.meshgrid(t,t)
        if key=='Bowl':
            divisor=np.maximum(1.,(abs(x)+abs(y))/np.maximum(np.maximum(abs(x),abs(y)),.00001)/math.sqrt(2.))
            x=x/divisor;y=y/divisor
        p=np.stack((x.ravel(),y.ravel(),np.zeros(x.size)),axis=1)
        a=np.arange(x.size).reshape(x.shape)[:-1,:-1].ravel()
        tri=np.stack([a,a+1,a+res+2,a,a+res+2,a+res+1],axis=1).reshape(-1,3)
        emit(key+'_L'+str(level),p,tri,p[tri.ravel(),:2]/(r*2)+.5,np.zeros((tri.size,4)),np.ones(len(tri)))
    # T3 jet foam and beads have already faded at these distances.
    # Only reduce the transverse and longitudinal sampling, never collapse
    # phase, motion family or terminal coordinates into a generic decimator.
    import random
    code=(project/'Tools/Fluids/ClearwaterV2/jets.py').read_text(encoding='utf8')
    ns=dict(bpy=bpy,src=src,Vector=Vector,random=random,sin=sin,cos=cos,pi=pi,sqrt=sqrt,math=math)
    body=code[code.index('bpy.ops.wm.read_factory_settings'):code.index('    o=vec(angle,1.7124')]
    body=body.replace('range(49)','range(%d)'%(1+(48>>level))).replace('.407*i/48','.407*i/%d'%(48>>level)).replace('[0,-1,1]','[0]').replace('13 if not lane else 5',str(9 if level==1 else 6))
    body+=code[code.index('for k in range(22):'):code.index('bpy.ops.wm.save_as_mainfile')].replace('range(22)','range(%d)'%(12 if level==1 else 5)).replace("name='SM_CW2_Outflow'","name='SM_CW2_Outflow_L%d'"%level)
    exec(body,ns)
    print("CLOSEOUT jet triangles",level,len(ns['faces'])*2)
