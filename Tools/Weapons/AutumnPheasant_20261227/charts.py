from form import *
from PIL import Image,ImageFont,ImageDraw
from hashlib import sha256
import json,cv2
def f(n,b=False):return ImageFont.truetype('C:/Windows/Fonts/'+('msyhbd.ttc' if b else 'msyh.ttc'),n)
review=WORK/'Review';review.mkdir(exist_ok=True)
board=Image.new('RGB',(3456,1410),'#111b20')
pen=ImageDraw.Draw(board)
pen.text((72,42),'秋林飞雉     /     UV 0     •     4096 × 4096',font=f(53,True),fill='#f3f4ed')
pen.text((3380,67),'AUTUMN PHEASANT    /    R3',anchor='ra',font=f(32),fill='#9cbbb6')
palette=['#bf805a','#759baa','#d6b679']
parts=pickle.load((WORK/'parts.pkl').open('rb'))
info={}
for i,k in enumerate(SHEETS):
    x=72+i*1122
    uv=json.loads((WORK/f'uv{i}.json').read_text())
    uv.pop('islands')
    a=np.load(WORK/f'bake{i}.npz')['uv']
    q=a[:,1]-a[:,0];r=a[:,2]-a[:,0]
    uv['summed_area']=float(.5*np.abs(q[:,0]*r[:,1]-q[:,1]*r[:,0]).sum())
    uv['islands']=sum(len(p['charts']) for p in parts if p['sheet']==i)
    uv['ao_rays']=24
    uv['drawn_tris']=len(a)
    info[k]=uv
    graph=Image.new('RGB',(2160,2160),'#25383d')
    d=ImageDraw.Draw(graph)
    for p in parts:
        if p['sheet']!=i:continue
        for j,_ in enumerate(p['charts']):
            pts=p['uv'][p['chart']==j].reshape(-1,2)*2159
            pts[:,1]=2159-pts[:,1]
            hull=cv2.convexHull(pts.astype('f')).reshape(-1,2)
            d.polygon([tuple(v) for v in hull],fill=palette[i],outline='#172229',width=2)
    board.paste(graph.resize((1080,1080),Image.Resampling.LANCZOS),(x,172))
    pen.text((x,1280),['胡桃木','烤蓝与五金','雕花与镶嵌'][i],font=f(42,True),fill='#faf5ed')
    pen.text((x+1080,1282),f"{uv['coverage']*100:.2f}%     /     {uv['overlap']} 重叠像素",anchor='ra',font=f(34),fill=palette[i])
    print(k,uv)
board.save(review/'UV.png')
(BASE/'Charts.json').write_text(json.dumps(info,indent=2))
