from focus import *
from solve import *
from PIL import Image,ImageDraw
cams=[('inspect',156,.495,.40,.335),('inspect_empty',124,.48,.39,.328),('inspect_empty',320,.326,.64,.333),('inspect_empty',344,.30,.626,.343)]
s=Detail(1752,1.10)
W=376;H=244
tab=Image.new('RGB',(W*4,H*6))
modes=[({},{}),({'dz':.81,'curl':.38,'tip':.27,'drop':.22},{'damp':.04,'stem':.06,'ratio':.9}),({'dz':1.05,'curl':.32,'tip':.21,'drop':.22,'dy':.02},{'damp':.08,'ratio':1.,'stem':.02,'roll':-15}),({'dz':.65,'curl':.59,'tip':.22,'drop':.17,'dy':.3},{'damp':.18,'ratio':.66,'bias':[-.12,-.02,.0]})]
for i in range(6):
    for j,(k,f,x,y,w) in enumerate(cams):
        a=oldclip(k) if i==0 else lastclip(k) if i==1 else corrected(k,*modes[i-2])
        v=s.crop(k,f,a,(x,y),(w,w*16/9*H/W))
        im=Image.fromarray(cv2.resize(v,(W,H),interpolation=cv2.INTER_AREA))
        ImageDraw.Draw(im).text((8,8),['R2','R3','A','B','C','D'][i],fill='white')
        tab.paste(im,(j*W,i*H))
tab.save(work/'views.jpg',quality=97)
