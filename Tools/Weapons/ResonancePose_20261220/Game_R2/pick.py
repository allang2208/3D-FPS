from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from seat import *
for n in ['m870_0','lmg201_0']:
 for key in ['K0','K1','held']:
    T=np.load(tmp/(n+'_'+key+'.npz'))['T'];r={};plate(n,T,r);print(key,r[n]['gloves']['selfpairs'],r[n]['skin']['selfpairs'],r[n]['gloves']['gun_area'],r[n]['gloves']['grip_area'])
