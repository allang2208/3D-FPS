"""Compose the presentation drawing and unitless external linework for reference planes."""
from pathlib import Path
from collections import defaultdict
from functools import lru_cache
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from source import WORK, PARTS
from zipfile import ZipFile, ZIP_DEFLATED

W,H=5400,2730
SCALE=4420
VIEWS={'top':(3000,540), 'front':(394,1240),'side':(3000,1240)}
FOLDER=WORK/"Views"
SHEET=WORK/"Review"
CAD=WORK/"CAD"
TINT='#f9f8f4'
INK='#182e39'
AQUA='#16685f'
MUTED='#546b73'
EDGE='#91a5a6'
GOLD='#9b592c'
PAPER='#eeefea'
STYLES=[(INK,3.45),('#334d56',2.30),('#647b82',1.47)]
TYPES=('PROFILE','SEAM','RIDGE')
LAYERS={'barrel':5,'forend':34,'receiver':7,'stock':32}
LABELS={'top':'俯视', 'side':'侧视','front':'前视'}
ZOOM=2


def vector_data(views):
    """Paper space for view offsets, fixed graphics scale for every path; no drawing dimensions."""
    data=defaultdict(list)
    for key,(cx,cy) in VIEWS.items():
        for name,style,x0,y0,x1,y1 in views[key]:
            data[key,name,style].append((x0*SCALE+cx,y0*SCALE+cy,x1*SCALE+cx,y1*SCALE+cy))
    return data


def dxf(data):
    # AC1009 LINE entities keep each part and stroke category separately selectable.
    out=[]
    def rec(*seq):
        out.extend(str(x) for x in seq)
    rec(0,"SECTION",2,"HEADER",9,"$ACADVER",1,"AC1009",0,"ENDSEC")
    rec(0,"SECTION",2,"TABLES",0,"TABLE",2,"LTYPE",70,1,0,"LTYPE",2,"CONTINUOUS",70,0,3,
        "Solid",72,65,73,0,40,0.0,0,"ENDTAB")
    keys=sorted(data)
    layer=lambda k:"_".join([k[0],k[1],TYPES[k[2]]]).upper()
    rec(0,"TABLE",2,"LAYER",70,len(keys)+1,0,"LAYER",2,0,70,0,62,7,6,"CONTINUOUS")
    for k in keys:
        rec(0,"LAYER",2,layer(k),70,0,62,LAYERS[k[1]],6,"CONTINUOUS")
    rec(0,"ENDTAB",0,"ENDSEC",0,"SECTION",2,"ENTITIES")
    def q(x):return f'{x*1000/SCALE:.6f}'
    for k in keys:
        for x,y,u,v in data[k]:
            rec(0,"LINE",8,layer(k),10,q(x-790),20,q(1240-y),30,'0.0',11,q(u-790),21,q(1240-v),31,'0.0')
    rec(0,"ENDSEC",0,"EOF")
    (CAD/'LW300_R1.dxf').write_text('\n'.join(out)+'\n',encoding='ascii')


def svg(data):
    for key in ('all',*VIEWS):
        box={'all':(140,370,5180,1370),'top':(720,370,4560,340),'front':(224,784,340,912),'side':(720,784,4560,912)}[key]
        txt=['<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" '
             f'width="{box[2]}" height="{box[3]}" viewBox="{" ".join(map(str,box))}" fill="none" stroke-linecap="round">',
             '<title>Lockwood 300 / R1 / Orthographic exterior</title>']
        for view in VIEWS:
            if key not in ('all',view):continue
            txt.append(f'<g id="{view}" inkscape:groupmode="layer" inkscape:label="{view.upper()}">')
            for p in PARTS:
                txt.append(f'<g id="{view}_{p}" inkscape:groupmode="layer" inkscape:label="{p}">')
                for style in (2,1,0):
                    segments=data.get((view,p,style),[])
                    if not segments:continue
                    color,w=STYLES[style]
                    path=' '.join(f'M{x:.4f},{y:.4f}L{u:.4f},{v:.4f}' for x,y,u,v in segments)
                    txt.append(f'<path id="{view}_{p}_{TYPES[style]}" stroke="{color}" stroke-width="{w*.61:.3f}" d="{path}"/>')
                txt.append('</g>')
            txt.append('</g>')
        txt.append('</svg>')
        (CAD/f'LW300_{key}.svg').write_text('\n'.join(txt),encoding='utf8')


@lru_cache(None)
def font(n,kind):
    face={'hd':'bahnschrift.ttf','bold':'msyhbd.ttc','zh':'msyh.ttc','mono':'consola.ttf','id':'consolab.ttf','title':'georgiab.ttf'}[kind]
    return ImageFont.truetype('C:/Windows/Fonts/'+face,round(n*ZOOM))


def compose(data,scale,finish=False):
    height_out=1890 if finish else H
    im=Image.new('RGB',(W*ZOOM,height_out*ZOOM),TINT)
    d=ImageDraw.Draw(im)
    def coords(*xy):return tuple(round(x*ZOOM) for x in xy)
    def label(x,y,s,n=34,kind='zh',color=INK,anchor='lm'):
        d.text(coords(x,y),s,fill=color,font=font(n,kind),anchor=anchor)
    def line(x,y,x2,y2,color=EDGE,w=1.7):
        d.line(coords(x,y,x2,y2),fill=color,width=round(w*ZOOM))
    def rect(x,y,X,Y,c):
        d.rectangle(coords(x,y,X,Y),fill=c)
    def dash(x,y,X,Y,step=24):
        delta=np.array((X-x,Y-y))
        length=np.linalg.norm(delta)
        for off in np.arange(0,length,step):
            pt1=np.array((x,y))+delta*off/length
            pt2=np.array((x,y))+delta*min(1.,(off+step*.47)/length)
            line(*pt1,*pt2,'#afc0c0',1.3)
    def view_label(x,y,no,cn,en):
        label(x,y,no,32,'id',AQUA)
        line(x+62,y-14,x+62,y+17,EDGE,2)
        label(x+88,y,cn,40,'bold')
        label(x+197,y+2,en,31,'mono',MUTED)
    rect(0,0,W,20,AQUA)
    label(162,99,'FPSGAME   /   WEAPONS      +      MW22     /     3582884045',32,'id',AQUA)
    label(155,210,'LOCKWOOD 300',111,'title')
    label(1290,217,'上下双管猎枪',62,'bold')
    label(5235,109,'LW–300     /     '+('FINISH' if finish else 'ORTHO')+'     /     R1',42,'id',INK,'rm')
    label(5235,213,('原包色贴图' if finish else '原厂外观')+'     ·     第三角投影     ·     三视图同尺度',40,'zh',MUTED,'rm')
    line(162,302,5238,302,INK,3)
    # Registration lines on the sheet are deliberately separate from the CAD curves.
    for xx in (790,3000+.05983*SCALE,3000+.13177*SCALE,5210):
        dash(xx,397,xx,1638)
    for yy in (1240-SCALE*.087462,1240+SCALE*.087462):
        dash(195,yy,5260,yy)
    dash(164,540,5260,540)
    dash(394,809,394,1675)
    line(670,348,670,1684,'#bac8c6',1.6)
    line(165,688,5238,688,'#bac8c6',1.6)
    view_label(790,369,'01','俯视','TOP')
    view_label(173,751,'02','前视','FRONT')
    view_label(790,751,'03','侧视','SIDE')
    label(170,391,'源模型',33,'bold',INK)
    label(170,454,'mg_iw9_charlie725',33,'mono',MUTED)
    label(170,622,'32,781   TRIANGLES',34,'id',AQUA)
    for key,(cx,cy) in VIEWS.items():
        with Image.open(FOLDER/(key+'.png')) as opened:
            pix=opened.convert('RGBA')
            # Pale surface wash under the lines keeps overlapping and curved forms readable.
            reduced=pix.resize(tuple(round(v*SCALE*ZOOM/scale) for v in pix.size),Image.Resampling.LANCZOS)
            mask=reduced.getchannel('A')
            px,py=coords(cx,cy)
            if finish:
                im.paste(reduced,(px-reduced.width//2,py-reduced.height//2),mask)
                continue
            shade=np.asarray(reduced.convert('L'),np.float32)/255
            wash=np.clip(np.array([212.,224.,224.])+shade[:,:,None]*np.array([37.,27.,24.]),0,255)
            im.paste(Image.fromarray(wash.astype(np.uint8)),(px-reduced.width//2,py-reduced.height//2),mask)
    if finish:
        line(162,1737,5238,1737,INK,3)
        label(167,1816,'原厂部件    /    统一棚光示意    /    游戏美术建模参考',32,'zh',MUTED)
        label(5235,1816,'SOURCE  MDL 49    /    LOD 0      •      02   /   02',32,'mono',MUTED,'rm')
        return im.resize((W,height_out),Image.Resampling.LANCZOS)
    for st in (2,1,0):
        for (_,_,style),lines in data.items():
            if style!=st:continue
            for seg in lines:line(*seg,*STYLES[style])
    # Three external finish samples from the exact same side view and UVs.
    line(162,1737,5238,1737,INK,3)
    label(168,1816,'原包材质局部',43,'bold')
    label(502,1820,'SURFACE STUDIES',34,'mono',MUTED)
    label(5236,1817,'原始色贴图    /    统一棚光    /    局部放大',35,'zh',MUTED,'rm')
    details=[('A','双管与护木','BARREL   +   FOREND',-.134,-.051),
             ('B','机匣与木托接缝','RECEIVER',.124,-.042),
             ('C','握颈与菱格纹','STOCK',.241,-.016)]
    with Image.open(FOLDER/'side.png') as side:
        for j,(letter,name,en,u,v) in enumerate(details):
            x=163+j*1712
            y=1894
            width,height=1650,579
            cx=side.width*.5+u*scale
            cy=side.height*.5+v*scale
            rx=.0825*scale
            ry=rx*height/width
            detail=side.crop((round(cx-rx),round(cy-ry),round(cx+rx),round(cy+ry)))
            tile=detail.resize(coords(width,height),Image.Resampling.LANCZOS)
            rect(x,y,x+width,y+height,'#e5e7e2')
            im.paste(tile,coords(x,y),tile.getchannel('A'))
            line(x,y,x+width,y,EDGE,1.5)
            line(x,y+height,x+width,y+height,EDGE,1.5)
            label(x+1,2548,letter,41,'id',AQUA)
            label(x+67,2544,name,38,'bold')
            label(x+width,2547,en,32,'mono',MUTED,'rm')
    line(162,2624,5238,2624,EDGE,1.6)
    label(167,2675,'游戏美术建模参考    /    仅外形比例，未标实物尺寸',29,'zh',MUTED)
    label(5235,2676,'SOURCE  MDL 49    /    LOD 0      •      01   /   02',29,'mono',MUTED,'rm')
    return im.resize((W,H),Image.Resampling.LANCZOS)


if __name__=='__main__':
    for folder in (SHEET,CAD):folder.mkdir(exist_ok=True,parents=True)
    receipt=json.loads((WORK/'assembly.json').read_text(encoding='utf8'))
    pts=vector_data({key:json.loads((FOLDER/(key+".json")).read_text()) for key in VIEWS})
    svg(pts)
    dxf(pts)
    sheet=compose(pts,receipt['scale'])
    sheet.save(SHEET/'LW300_Ortho_R1.png')
    sheet.resize((2000,round(2000*H/W)),Image.Resampling.LANCZOS).save(SHEET/'LW300_Preview_R1.png')
    compose(pts,receipt['scale'],True).save(SHEET/'LW300_Finish_R1.png')
    with ZipFile(CAD/'LW300_Reference_R1.zip','w',compression=ZIP_DEFLATED) as z:
        for p in [*CAD.glob("*.dxf"),*CAD.glob("*.svg"),*FOLDER.glob("*.png"), WORK/'assembly.json',SHEET/'LW300_Ortho_R1.png',SHEET/'LW300_Finish_R1.png']:
            z.write(p,p.relative_to(WORK))
