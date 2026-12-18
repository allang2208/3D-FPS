from fitdata import *
from layouts import variant
from contact import depth
stage=sys.argv[1] if len(sys.argv)>1 else 'Draft'
source='Baseline' if stage=='Draft' else stage
cache=w/(stage+'_geo');cache.mkdir(exist_ok=True)
sheets={}
levels={}
for i,(k,(body,stock,m,b)) in enumerate(cells(source)):
 label=variant(k)
 if stage=='Draft' and label!='QBZ191':
  a=np.load(w/(label+'.npz'))
  stock=(local(k,a['p']),a['f'])
 host=depth(*body,385,46.,1)
 face=depth(*stock,385,46.,-1)
 coords=np.mgrid[-192:193,-192:193]/46.
 near=(abs(coords[1])<2.1)&(abs(coords[0])<2.6)&(face<8.)&(host>-25)
 touch=(host-face)[near]
 if not len(touch):raise ValueError(k)
 lead=stock[0][:,0].min()
 print(k, label, 'delta',round(touch.max(),3), 'cover',round((touch>=0).mean(),3),flush=True)
 levels[k]=dict(profile=label,leading=float(lead),bearing=float((touch>=0).mean()),projected=float(touch.max()))
 np.savez(cache/(k+'.npz'),v=body[0],f=body[1],p=stock[0],t=stock[1])
 page=sheets.setdefault(i//8,Image.new('RGB',(1792,1256),(39,40,43)))
 x,y=(i%2)*896,(i%8//2)*314
 ImageDraw.Draw(page).text((x+9,y+7),k,fill='white',font=ImageFont.truetype('C:/Windows/Fonts/consola.ttf',20))
 for h in range(2):
  page.paste(render_pair(body,stock,h,lead+1.,12.,442,266),(x+4+h*446,y+37))
for i,im in sheets.items():im.save(w/(stage+'J'+str(i)+'.png'))
(w/(stage+'_contact.json')).write_text(json.dumps(levels,indent=2))
