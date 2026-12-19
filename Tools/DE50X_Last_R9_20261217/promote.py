from setup9 import *
import shutil
work=here.parents[1]/'Work'/here.name
for key in sys.argv[1:]:
    n,src=key.split('=')
    if src=='R8':
        shutil.copyfile(w8/'fire.npz',work/'fire.npz')
        shutil.copyfile(w8/'fire/trigger.npz',work/'fire/trigger.npz')
    elif src=='R7':
        shutil.copyfile(w7/(n+'.npz'),work/(n+'.npz'))
    else:shutil.copyfile(work/(n+src+'.npz'),work/(n+'.npz'))
