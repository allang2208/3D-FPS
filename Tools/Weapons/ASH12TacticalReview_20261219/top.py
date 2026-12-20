from profiles import field
from common import *
p,t=geo(0);v=p[:,[2,1,0]];Y=np.arange(-98.,101,.1);Z=np.arange(-25.,25.,.2);D=field(v,t,Y,Z);w0=D[125]
print([(int(y),round(float(w0[int(10*(98+y))]),1)) for y in range(-95,98,5)])
v=D[:,980:1480].max(1)
print([(round(float(z),1),round(float(x),1)) for z,x in zip(Z[::10],v[::10])])
peak=w0[980:1450].max()
print(peak,[(round(float(Y[i]),2),round(float(Y[j-1]),2)) for i,j in np.flatnonzero(np.diff(np.r_[0,(w0>peak-.24).astype(int),0])).reshape(-1,2)])
for a,b in [(-50,14),(30,58)]:
    m=D[:,(Y>a)&(Y<b)]
    print(a,b,'z',round(float(m.max()),3),[(round(float(z),1),round(float(x),1)) for z,x in zip(Z[58:201:12],m.max(1)[58:201:12])])
    r=D[125];mask=((Y>a)&(Y<b)&(r>33.3))
    print('teeth at',[(round(float(Y[i]),2),round(float(Y[j-1]),2)) for i,j in np.flatnonzero(np.diff(np.r_[0,mask.astype(int),0])).reshape(-1,2)])
