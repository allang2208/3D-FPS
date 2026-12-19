from focus import *
from solve import *
from PIL import Image,ImageDraw
cams=[('inspect',156,.495,.40,.335),('inspect_empty',124,.48,.39,.328),('inspect_empty',320,.326,.64,.333),('inspect_empty',344,.30,.626,.343)]
s=Detail(1752,1.10)
W=376;H=244
tab=Image.new('RGB',(W*4,H*6))
modes=[({},{}),({'dy':.19,'dz':.77,'curl':.29,'tip':.17,'drop':.146},{'pad':.35,'stem':.12,'ratio':1.,'rootmix':.05}),({'dy':.242,'dz':.71,'curl':.26,'tip':.184,'drop':.164},{'pad':.15,'rootmix':.13,'bias':(.14,.05,-.07),'ratio':1.}),({'dy':.23,'dz':.83,'curl':.19,'tip':.17,'drop':.209},{'pad':.66,'roll':12.,'rootmix':.34,'bias':(.05,0,.04)})]
unused=[({},{}),({'dz':.81,'curl':.38,'tip':.27,'drop':.22},{'damp':.04,'stem':.06,'ratio':.9}),({'dz':1.05,'curl':.32,'tip':.21,'drop':.22,'dy':.02},{'damp':.08,'ratio':1.,'stem':.02,'roll':-15}),({'dz':.65,'curl':.59,'tip':.22,'drop':.17,'dy':.3},{'damp':.18,'ratio':.66,'bias':[-.12,-.02,.0]})]
for i in range(6):
    for j,(k,f,x,y,w) in enumerate(cams):
        a=oldclip(k) if i==0 else lastclip(k) if i==1 else corrected(k,*modes[i-2])
        v=s.crop(k,f,a,(x,y),(w,w*16/9*H/W))
        im=Image.fromarray(cv2.resize(v,(W,H),interpolation=cv2.INTER_AREA))
        ImageDraw.Draw(im).text((8,8),['R2','R3','A','B','C','D'][i],fill='white')
        tab.paste(im,(j*W,i*H))
tab.save(work/'views2.jpg',quality=97)
