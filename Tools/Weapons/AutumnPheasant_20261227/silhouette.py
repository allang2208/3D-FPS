"""Compare the newly lofted prop to the reference projections, without deforming either."""
from form import *
from PIL import Image,ImageDraw,ImageFont
import cv2, json
from pathlib import Path
ref=ROOT/'Work/Lockwood300_Ortho_20261227/R1/Views'
parts=pickle.load((WORK/'parts.pkl').open('rb'))
(WORK/'Review').mkdir(exist_ok=True)
results={}
board=Image.new('RGB',(3000,1100),(17,26,33))
def label(x,y,txt,s):
    ImageDraw.Draw(board).text((x,y),txt,font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',s),fill=(230,232,223))
label(61,39,'秋林飞雉    /    原厂轮廓对照',48)
label(1800,61,'银白    重合区域       青色    原厂外沿       金色    新作外沿',32)
for k,ax,y in [('side',[0,2],246),('top',[0,1],881),('front',[1,2],247)]:
    original=cv2.imread(str(ref/(k+'.png')),cv2.IMREAD_UNCHANGED)[:,:,3]>100
    h,w=original.shape
    img=np.zeros((h,w),np.uint8)
    for p in parts:
        q=(p['v']-[500,0,0])[:,ax]*[9.6,-9.6]+[w/2,h/2]
        if k=='front': q[:,0]=w-q[:,0]
        for tri in np.round(q[p['f']]).astype('i'):cv2.fillConvexPoly(img,tri,1)
    both=original&(img==1)
    vis=np.zeros((h,w,3),np.uint8);vis[:]=[17,26,33]
    vis[original]=[63,190,196];vis[img==1]=[240,172,78];vis[both]=[213,222,222]
    score=both.sum()/(original|(img==1)).sum()
    results[k]=float(score)
    loc=55 if k=='front' else 298
    label(loc,y-69,{'top':'俯视','side':'侧视','front':'前视'}[k]+f'    {score*100:.2f}%',32)
    board.paste(Image.fromarray(vis).resize((round(w*.273),round(h*.273)),Image.Resampling.LANCZOS),(loc,y))
print(results)
board.save(WORK/'Review/Profiles.png')
(BASE/'Profile_IoU.json').write_text(json.dumps(results,indent=2))
