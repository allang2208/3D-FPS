from pathlib import Path
import os,sys,json,numpy as np,runpy
Z=Path(__file__).resolve().parent;O=Path(os.environ['S12K_WORK']);A=Path(os.environ['S12K_ART'])
sys.path.insert(0,str(Z.parent))
import field as sdf
sdf.O=O
from hand import *

import grasp,escape,shutil
from scipy.optimize import minimize
for f in families[1:]+['drum']:
 for kind in ['contact','exit']:shutil.copy2(O.parent/(kind+'_'+f+'.npz'),O/(kind+'_'+f+'.npz'))
for q in (O.parent/'R1').glob('*.bin'):
 (O/'R1').mkdir(exist_ok=True);shutil.copy2(q,O/'R1'/q.name)
grasp.optimize('base')
escape.build('base')
