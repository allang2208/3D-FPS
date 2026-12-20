from profiles import field
from common import *
Y=np.arange(-65,210.05,.1);Z=np.arange(-55,57.05,.1)
for i in (1,2):
    v,f=fetch(f'assembly_{i}___angled')
    for sign in (1,-1):
        if sign<0 and i==2:continue
        a=field(v*[sign,1,1],f,Y,Z)
        np.savez(w/f'RailRevision/d{i}_{sign}.npz',x=a,Y=Y,Z=Z)
        print(i,sign,'Y',*range(-20,201 if i==2 else 91,10))
        for z in range(40,-37,-4):
            row=a[(z+55)*10];print(z,' '.join('  - ' if x<0 else ('%4.1f'%x) for x in row[450:(2651 if i==2 else 1551):100]))
