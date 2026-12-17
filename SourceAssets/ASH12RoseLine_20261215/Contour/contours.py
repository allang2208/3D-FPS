"""Flat QA plot of projected mesh envelopes overlaid with the illustrated paths. No bitmap from the concept is incorporated."""
from pathlib import Path
import json
from PIL import Image,ImageDraw,ImageFont
from silhouette import *
W=Path(__file__).resolve().parents[3]/'Work/ASH12RoseLine_20261215_R3'
data=json.loads((W/'projection.json').read_text())
ink='#24252b'; slate='#6b6e78';accent='#be4265';pale='#d8d6d4'
K=3
sheet=Image.new('RGB',(1840*K,1040*K),'#f6f5f2')
pen=ImageDraw.Draw(sheet)
def font(x,y,t,sz,col=ink,bold=False,anchor='lm'):
 f=ImageFont.truetype('C:/Windows/Fonts/'+('msyhbd.ttc' if bold else 'msyh.ttc'),int(sz*K))
 pen.text((x*K,y*K),t,font=f,anchor=anchor,fill=col)
def line(points,col,width=1):
 pen.line([(round(x*K),round(y*K)) for x,y in points],fill=col,width=int(width*K),joint='curve')
def area(points,col):
 pen.polygon([(round(x*K),round(y*K)) for x,y in points],fill=col)
font(72,58,'ROSELINE     /     03',23,accent,True)
font(72,120,'侧视剪影对照',48,ink,True)
font(1765,61,'BLENDER     /     ORTHOGRAPHIC',19,slate,True,'rm')
line([(1161,124),(1231,124)],accent,3);font(1253,122,'参考图描线',25)
area([(1485,112),(1535,112),(1535,135),(1485,135)],ink);font(1559,122,'模型投影',25)
line([(72,182),(1768,182)],pale,2);line([(779,211),(779,911)],pale,2)
font(72,235,'01    后托外弧',30,ink,True);font(841,235,'02    握把轮廓',30,ink,True)
errors={}
for j,tag in enumerate(('R2','R3')):
 col='#42444a' if not j else ink
 name='R2    上一版' if not j else 'R3    本次'
 x=[226,561][j]
 font(x,861,name,25,slate if not j else ink,True,'mm')
 yy,low,high=np.array(data[tag]['tail']).T
 sel=(yy>=282.05)&(yy<485.16)&(high>1286.)
 y=yy[sel];u=high[sel]
 def tail(ux,uy):return np.column_stack([x+(np.array(ux)-1300)*4.36,310+(np.array(uy)-282)*2.45])
 # Use identical X and Y magnifications in each pair. Exaggerate horizontal curvature for the tail only.
 area(tail(np.r_[1281,u,1281],np.r_[y[0],y,y[-1]]),col)
 for b in range(310,808,13):line([(x+87,b),(x+87,b+6)],'#a8a6a4',1)
 yr=np.linspace(282.06,485.16,900);line(tail(rear(yr),yr),accent,3.0)
 def err(a,b,f,lo,hi):
  ok=(a>=lo)&(a<=hi);d=np.abs(b[ok]-f(a[ok]))
  return dict(mean=float(np.mean(d)),p95=float(np.percentile(d,95)),n=len(d))
 errors[tag]={'back':err(y,u,rear,285,483)}
 x=[1067,1535][j]
 font(x,861,name,25,slate if not j else ink,True,'mm')
 yy,low,high=np.array(data[tag]['grip']).T
 def hold(ux,uy):return np.column_stack([x+(np.array(ux)-848)*3.95,310+(np.array(uy)-400.5)*3.95])
 area(hold(np.r_[low,high[::-1]],np.r_[yy,yy[::-1]]),col)
 for fn,start,end in [(left,439,525.5),(right,402.4,513.8)]:
  t=np.linspace(start,end,500);line(hold(fn(t),t),accent,3.0)
 line(hold([829.03,831.3,840,850,870,890.17],[525.5,526.7,525.08,523.19,518.85,513.8]),accent,3.)
 errors[tag]['left']=err(yy,low,left,441,524);errors[tag]['right']=err(yy,high,right,404,512)
font(72,921,'横向放大至 1.78 倍，便于观察内收。',21,slate)
font(841,921,'两版等比例叠放。描线仅覆盖参考图中可见的边缘。',21,slate)
line([(72,956),(1768,956)],pale,2)
font(72,993,'参考取自用户提供的侧视图，深色剪影由 Blender 网格正投影计算。',20,slate)
font(1765,993,'ASH-12    /    ROSELINE',19,slate,True,'rm')
sheet.resize((1840,1040),Image.Resampling.LANCZOS).save(W/'Gallery/00_Contour.png')
(W/'envelope-error.json').write_text(json.dumps(dict(unit='Illustration px, 1344 wide. Sampled exposed paths vs hand-traced spline, not the bitmap.',edges=errors),indent=2))
