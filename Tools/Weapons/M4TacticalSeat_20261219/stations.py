from source_rails import *
for i in range(3):
    points,faces=raw(rails/f'ue_m4a1__{i}_1/receiver.bin')
    for side in [1,-1]:
        y=np.arange(260,398,.1);z=np.arange(42,98,.1)
        a=surface(points,faces,y,z,side)
        best=np.where((z>=65)&(z<=80))[0];f=a[best].max(0);h=(f>25.6)
        ranges=[]
        for group in np.split(y[h],np.where(np.diff(y[h])>.16)[0]+1):
            if len(group)>4:ranges.append((round(float(group[0]),1),round(float(group[-1]),1)))
        print(i,side,'Y',ranges)
        for Y in ([301.7,314.1,325.7,340.7,353.9] if i!=2 else [275.,300.,317.,328.,336.,343.,353.,368.]):
            ix=np.argmin(abs(y-Y));z0=z[(a[:,ix]>25.6)&(z<90)]
            print(Y,'mid', np.round(a[np.searchsorted(z,[63,66,69,71.8,74,77,80]),ix],2),'height',np.round([z0.min(),z0.max()],1) if len(z0)>0 else '-')
