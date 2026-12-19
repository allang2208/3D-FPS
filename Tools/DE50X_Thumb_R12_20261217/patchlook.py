from base12 import *
from view11 import Instrument,ReviewStage,change,Image
tool=Instrument();change(True)
st=ReviewStage(2400,1350,1.12,90.)
a=np.load(root12/'full.npz');p=a['p'];m=a['m']
b=np.load(root12/'new.npz')['p']
sample=[61,75,86,101,158,212,231,248]
img=Image.new('RGB',(1432,1048))
for j,i in enumerate(sample):
    tool.set(tool.track[i])
    x,y,z,_=inv(m[i,5])@m[i,0]@np.r_[[-2.7,33.8,-10.6],1]
    l=round(1200-900*x/z-179);t=round(675+900*y/z-131)
    for k,v in enumerate((p,b)):
        im=st.draw(v[i],m[i])
        img.paste(Image.fromarray(im[t:t+262,l:l+358]),((j%2*2+k)*358,(j//2)*262))
img.save(root12/'finalcheck.jpg',quality=96)
