"""Geometry and atlas checks on the same arrays imported into Blender."""
from pathlib import Path
import pickle,json,struct,math
from PIL import Image,ImageDraw,ImageFont
import trimesh,numpy as np,cv2,shapely as shp
tool=Path(__file__).resolve().parents[1]
wk=tool.parents[1]/'Work'/tool.name/'V5'
pk,ch,labels,pal,groups=pickle.load(open(wk/'uv.pkl','rb'))
N=4096
result={'objects':[],'textures':{},'uv':[]}
for ob in pk:
 t=trimesh.Trimesh(ob['p'],ob['f'],process=False)
 result['objects'].append(dict(name=ob['label'],group=ob['part'],binding=ob['bone'],verts=len(t.vertices),triangles=len(t.faces),
    degenerate=int((t.area_faces<=1e-10).sum()),closed=bool(t.is_watertight),consistent=bool(t.is_winding_consistent),
    bounds=t.bounds.round(4).tolist()))
m=np.concatenate([o['p'] for o in pk]); result['triangles']=sum(o['triangles'] for o in result['objects'])
result['all_closed']=all(o['closed'] and o['consistent'] and not o['degenerate'] for o in result['objects'])
print('Triangles',result['triangles'],'closed meshes',result['all_closed'],flush=True)
board=Image.new('RGB',(2116,2310),(23,26,33));canvas=ImageDraw.Draw(board)
font=lambda n:ImageFont.truetype('C:/Windows/Fonts/bahnschrift.ttf',n)
canvas.text((28,21),'191    /    OBSIDIAN     +     UV ATLAS',font=font(42),fill='#e9eced')
canvas.text((2091,29),'4 SETS   /   4,096  x  4,096',font=font(30),fill='#ee8945',anchor='ra')
for k in range(4):
 uv=np.concatenate([o['packed'] for o in pk if groups[o['part']]==k]).astype('d')*N
 chart=np.concatenate([o['ch'] for o in pk if groups[o['part']]==k])
 polygons=shp.polygons(uv)
 areas=shp.area(polygons)
 i,j=shp.STRtree(polygons).query(polygons,predicate='intersects');q=i<j
 i=i[q];j=j[q]
 q=((uv[i].min(1)<uv[j].max(1)).all(1))&((uv[j].min(1)<uv[i].max(1)).all(1))
 depth=shp.area(shp.intersection(polygons[i[q]],polygons[j[q]]))
 area=float(areas.sum()/N/N)
 rec=dict(atlas=chr(k+65),coverage=area,triangles=len(uv),islands=len(np.unique(chart)),overlap_pairs=int((depth>1e-6).sum()),zero_uv=int((areas<1e-10).sum()),border_px=float(min(uv.min(),N-uv.max())))
 print('UV',rec,flush=True); result['uv'].append(rec)
 # UV coordinates, not an albedo manipulation. Build a separate chart diagram.
 layer=np.zeros((N,N,3),np.uint8)+np.array([11,15,21],np.uint8)
 for a in np.unique(chart):
  col=[(79,124,137),(135,153,161),(106,117,130),(134,95,64),(75,95,108),(86,110,127),(65,79,91),(181,125,73)][int(a*427)%8]
  cv2.fillPoly(layer,list(np.rint(uv[chart==a]).astype('i')),col)
 im=Image.fromarray(layer).resize((1024,1024),Image.Resampling.LANCZOS)
 x=24+1046*(k%2);y=97+1101*(k//2)
 board.paste(im,(x,y+46));canvas.text((x,y),chr(k+65)+'     '+['HOUSING','FOREBODY','MAG  +  GRIP','STOCK  +  PAD'][k],font=font(27),fill='#ece6df')
 canvas.text((x+1024,y),f'{area*100:.2f}%   /   {rec["islands"]} ISLANDS',font=font(26),fill='#efa66d',anchor='ra')
board.save(wk/'UV_Atlas.png')
for tex in sorted((wk/'PBR').glob('*.png')):
 with Image.open(tex) as im: result['textures'][tex.name]=[im.width,im.height,im.mode]
print('files',len(result['textures']),set(tuple(a[:2]) for a in result['textures'].values()))
(wk/'QA.json').write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8')
