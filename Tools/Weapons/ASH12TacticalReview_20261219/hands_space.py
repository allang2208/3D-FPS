from hands import *
for i,n in enumerate(names):
    print(n)
    for side in (1,2):
        v,f=surface(i,'base')
        sg=1 if side==1 else -1
        q=v[(sg*v[:,0]>22.)&(sg*v[:,0]<87.)]
        print(side,'finger tops @ y',[(u,round(float(m[:,2].max()),2)) for u in range(-65,93,10) if len(m:=q[(q[:,1]>=u-5)&(q[:,1]<u+5)])])
    v,f=surface(i,'base'); print('under hand',v[abs(v[:,0])<21].max(0).round(2))
if True:
 data=np.load(w/'bottom_2.npz')
 grid=data['R'];Y=data['Y'];Z=data['Z']
 v=grid[140,:];idx=np.flatnonzero(np.diff(np.r_[0,((v>54.5)&(Y>74)).astype(int),0]))
 print('Rose track',(Y[idx]-0.).round(1))
 for y in [75,90,106,115,136,154,170,180,190]:
    z=grid[:,round((y+65)*5)]
    print(y,' '.join('%.1f'%a for a in z[40:241:20]))
