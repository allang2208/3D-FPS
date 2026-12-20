from kin import *
import shutil
for n in ('lmg201_0','svch_0'):
    shutil.copy2(tmp/(n+'_first.npz'),tmp/(n+'_held.npz'))
