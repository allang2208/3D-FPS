"""Read only the posed geometry exported by the UE weapon display studio."""
from fitdata import *
from layouts import specs,variant
import numba,shutil
@numba.njit(cache=True)
def draw(v,f,d,im,palette):
 H,W=d.shape
 for tri in f:
  a,b,c=v[int(tri[0])],v[int(tri[1])],v[int(tri[2])]
  x0=max(0,int(np.ceil(min(a[0],b[0],c[0]))));x1=min(W-1,int(max(a[0],b[0],c[0])))
  y0=max(0,int(np.ceil(min(a[1],b[1],c[1]))));y1=min(H-1,int(max(a[1],b[1],c[1])))
  if x0>x1 or y0>y1:continue
  dx=b[0]-a[0];dy=b[1]-a[1];dz=b[2]-a[2];ex=c[0]-a[0];ey=c[1]-a[1];ez=c[2]-a[2]
  D=dx*ey-dy*ex
  if abs(D)<1.e-8:continue
  xx=(dy*ez-dz*ey)/D;yy=(dz*ex-dx*ez)/D
  lit=1./np.sqrt(1.+xx*xx+yy*yy)
  shine=.46+.37*lit+.34*max(0.,(.55-.60*yy-.35*xx)*lit)
  for j in range(y0,y1+1):
   for i in range(x0,x1+1):
    u=((i-a[0])*ey-(j-a[1])*ex)/D
    z=((j-a[1])*dx-(i-a[0])*dy)/D
    if u>=-1.e-6 and z>=-1.e-6 and u+z<=1.000001:
     hit=a[2]+u*dz+z*ez
     if hit>d[j,i]:
      d[j,i]=hit
      for col in range(3):im[j,i,col]=min(255,int(palette[col]*shine))
def view(body,stock,cam,center,span,W,H):
 front=np.array(cam,dtype=float);front/=np.linalg.norm(front)
 side=np.cross(front,[0,0,1]);side/=np.linalg.norm(side)
 up=np.cross(side,front)
 R=np.stack([side,-up,front]).T
 d=np.full((H,W),-1e6)
 pic=np.full((H,W,3),[23,28,34],dtype='u1')
 for (p,f),color in zip((body,stock),[(114,164,194),(224,149,75)]):
  v=((p-center)@R)*(W/span)+[W*.5,H*.49,0]
  draw(v,f,d,pic,np.asarray(color))
 return Image.fromarray(pic)
def font(n):return ImageFont.truetype(str(root/'Content/UI/GunsmithWorkbench/Fonts/NotoSansSC-Medium.otf'),n)
def caption(k):
 home,skin=k.split('__');return names[home]+('   /   '+bodies[skin] if skin!='factory' else '   /   原厂')
catalog=json.loads((root/'Content/ColdSteelData/gunsmith.json').read_text(encoding='utf-8-sig'))
names={r['id']:r['name'] for r in catalog['weapons']}
bodies={b['id']:b['name'] for x in catalog['weapons'] for b in x['options'].get('body',[])}
profiles=json.loads((prod/'profiles.json').read_text())
stage=sys.argv[1] if len(sys.argv)>1 else 'Final'
source=w/stage
stats=json.loads((w/(stage+'_bvh.json')).read_text())
out=rev/'Views';out.mkdir(parents=True,exist_ok=True)
rev.mkdir(parents=True,exist_ok=True)
rows={};order=[]
for home,variants in families.items():
 for b in variants:order.append(home+'__'+('factory' if b=='false' else b))
for i,k in enumerate(order):
 data=stats[k];lab=variant(k)
 expected=profiles[lab]['mesh'] if lab!='QBZ191' else '/Game/Weapons/QBZ191/Skeleton20261218/SM_QBZ191_Skeleton_R2'
 details=(source/(k+'.txt')).read_text(encoding='utf8').splitlines()
 actual=next(z.split('|')[1].split('.')[0] for z in details if z.startswith('1|'))
 a=np.load(w/(stage+'_geo')/(k+'.npz'));body=(a['v'],a['f']);stock=(a['p'],a['t'])
 target=stock[0][:,0].min()
 if lab in ('M870','Super90'):span=20.5;mid=target+4.12
 else:span=13.;mid=target+1.62
 center=[mid,0.,-.27]
 sheet=Image.new('RGB',(1920,1070),'#10151b');dr=ImageDraw.Draw(sheet)
 dr.text((28,14),f'{i+1:02d}    /    '+caption(k),font=font(30),fill='#f7f3ee')
 dr.text((1890,21),'UE  ·  LOD 0      /      枪身与配件    蓝灰         骨架枪托    琥珀',anchor='ra',font=font(21),fill='#d8d6cb')
 for h,(tag,cam) in enumerate([('侧面',[0,1,0]),('斜上方',[.25,1,.73]),('斜下方',[-.27,-1,-.61])]):
  x=20+h*630;dr.text((x,82),tag,font=font(21),fill='#9fbed2')
  cut=view(body,stock,cam,center,span,1230,826).resize((615,413),Image.Resampling.LANCZOS)
  sheet.paste(cut,(x,122))
 dr.text((27,562),'整枪   /   UE 武器图标工作室',font=font(22),fill='#e0e3e6')
 raw=Image.open(source/(k+'.png')).convert('RGBA')
 def tinted(dim,crop=None):
  b=raw.crop(crop) if crop else raw
  plate=Image.new('RGBA',b.size,(102,111,119,255));plate.alpha_composite(b)
  plate=plate.convert('RGB')
  plate.thumbnail(dim,Image.Resampling.LANCZOS)
  return plate
 art=tinted((950,414));bx=21;by=613
 dr.rectangle((bx,by,bx+920,by+419),fill='#666f77')
 sheet.paste(art,(bx+(920-art.width)//2,by+(419-art.height)//2))
 lower=view(body,stock,[0,1,.25],[5.,0.,-3.],43.,1840,840).resize((920,420),Image.Resampling.LANCZOS)
 sheet.paste(lower,(979,613))
 dr.text((979,562),'比例与后缘   /   独立挂点坐标',font=font(22),fill='#e0e3e6')
 sheet.save(out/(k+'.jpg'),quality=96,subsampling=0)
 shutil.copy2(source/(k+'.png'),out/(k+'.png'))
 rows[k]=dict(title=caption(k),profile=lab,asset=actual,expected=expected,loaded=actual==expected,
              contact=data['crossings']>0,contactPairs=data['crossings'],triangles=len(stock[1]),
              separate=not any('AstralOrrery' in e for e in details if e.startswith('2|')) or 'astral_orrery' in k)
 print('CHECK',k,lab,rows[k]['loaded'],data['crossings'],rows[k]['separate'],flush=True)
(rev/'results.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf8')
for j in range(0,len(order),6):
 page=Image.new('RGB',(1600,3*310),'#10151b');dr=ImageDraw.Draw(page)
 for p,k in enumerate(order[j:j+6]):
  x=p%2*800;y=p//2*310
  sheet=Image.open(out/(k+'.jpg'));dr.text((x+15,y+8),caption(k),font=font(19),fill='#eff1ef')
  for col in range(2):
   ox=20+630*col
   patch=sheet.crop((ox,122,ox+615,535)).resize((382,256),Image.Resampling.LANCZOS)
   page.paste(patch,(x+14+col*390,y+42))
 page.save(w/('check'+str(j//6)+'.jpg'),quality=93)
