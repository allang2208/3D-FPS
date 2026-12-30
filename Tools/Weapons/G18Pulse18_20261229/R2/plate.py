"""Orthographic CAD plotter. Uses the same pre-fillet solids as the Blender source.
DXF keeps clean, visible profiles in independent model-space layers. Type is outlined.
"""
import os
from paths import out,WORK
os.environ['MPLCONFIGDIR']=str(WORK/'Matplotlib')
from design import *
from paint import graphic,word
from PIL import Image,ImageDraw,ImageFont
from html import escape
from functools import lru_cache
from shapely.ops import unary_union
from shapely.affinity import affine_transform as at
dst=out('CAD')
ink='#1a2930';muted='#516267';subtle='#8b9b9d';grid='#d4dedc'; paper='#f4f6f3'
cyan='#007983';yellow='#efb81c';white='#ffffff';panel='#e8eeec'
sw={k:'#'+v[0] for k,v in MAT.items()}
sw.update(steel='#3e3f41',black='#242628',core='#28292b',graphite='#323236',slate='#505b5e',elastomer='#28292c',glass='#b6d9da',led='#10272f',void='#111b22')
def projection(p,view):
    v=np.array(p['v']);x,y,d=v.T
    axis=p['axis']
    dep={'L':d,'R':-d,'T':-y,'F':-x,'B':x}[view].max()
    if view in 'LR':
        if axis=='side':g=Polygon(p['shape'][0],p['shape'][1:])
        elif axis=='loft':
            if p['name']=='Palm contour':g=Polygon([(l,y) for y,l,r,w in stations]+[(r,y) for y,l,r,w in stations[::-1]])
            else:g=sh.MultiPoint(v[:,:2]).convex_hull
        else:g=sh.MultiPoint(v[:,:2]).convex_hull
        if p['name']=='Beavertail':dep=56.8
        if p['name']=='Palm contour':dep=56.3
        if p['name'].startswith(('Stipple ','Edge recess ')):dep=64.15 if p['name'].startswith('Stipple ') else 63.9
        if p['name'].startswith('OLED'):dep=57.03 if p['name'].startswith('OLED rim') else 54
        if p['name'] in ('Upper bevel','Upper shoe'):dep=55.93
    elif view=='T':
        if axis=='top':g=Polygon(p['shape'][0],p['shape'][1:])
        else:g=sh.MultiPoint(np.c_[x,d]).convex_hull
    else:
        if axis=='end':g=Polygon(p['shape'][0],p['shape'][1:])
        elif p['name']=='Palm contour':g=Polygon([(-w,y)for y,l,r,w in stations]+[(w,y)for y,l,r,w in stations[::-1]])
        else:g=sh.MultiPoint(np.c_[d,y]).convex_hull
        if view=='B':g=scale(g,-1,1,origin=(0,0))
    return dep,g
def project(view):
    draw=[]
    for p in PARTS:
        dep,g=projection(p,view)
        if g.area<.04:continue
        if view=='L' and dep<-1:continue
        if view=='R' and dep<-1:continue
        # Break long projections where a curved receiver eases into the grip.
        if view in 'FB' and p['name']=='Beavertail':g=box(-57,221,57,282)
        if view in 'FB' and p['name']=='Guard':g=box(-31.5,276,31.5,399)
        draw.append((dep,g,p['material'],p['group'],p['name'],p['bevel']))
    if view in 'LR':
        for shape,m,region in graphic(1 if view=='L' else -1):
            if region=='rail':shape=shape.intersection(box(365,221,447,279))
            if region=='slide':
                shape=shape.intersection(box(224,119.5,1071,217))-R(807,159,90,46,9)
            draw.append((57.08 if region!='display' else 57.32,shape,m,'14_Graphics','Stencil',0))
        # Section changes at the slide and front trim, plus a polished film on the shoulder.
        for x,x2 in [(229,357),(361,808),(997,1067)]:
            draw.append((57.1,box(x,142,x2,143.3),'edge','01_Slide','Etch',0))
        draw.append((57.1,box(362,119.5,808,121),'white','01_Slide','Etch',0))

    if view=='T':
        for x,x2,m in [(360,423,'white'),(428,444,'signal')]:
            draw.append((-115,box(x,-54,x2,54),m,'14_Graphics','Stencil',0))
        for s in [-1,1]:
            draw.append((-114,box(360,s*33,808,s*34),'edge','01_Slide','Etch',0))
    # Hidden-line removal in model coordinates. Warped forms have an analytic envelope.
    mask=Polygon();visible=[]
    for z,g,m,grp,name,b in sorted(draw,key=lambda a:a[0],reverse=True):
        g=sh.set_precision(g,.003)
        if g.is_empty:continue
        v=g.difference(mask)
        if v.is_empty or v.area<.008:continue
        stencil=name in ('Stencil','Etch')
        visible.append((v,m,grp,0 if stencil else 1 if b>=1 else .65))
        if b>.85 and not stencil:
            rim=g-g.buffer(-min(b*1.3,5))
            line=rim.intersection(v)
            if line.area>.02:visible.insert(len(visible)-1,(line,'__rim'+m,grp,0))
        if not stencil:mask=mask.union(g)
    return visible[::-1],mask
views={v:project(v)for v in 'LRTFB'}
def contours(g):
    for a in sh.get_parts(g):
        if a.geom_type=='Polygon':
            for r in [a.exterior,*a.interiors]:yield list(r.coords)[:-1]
        elif a.geom_type=='MultiPolygon':yield from contours(a)
def shade(c,ratio):
    rgb=bytes.fromhex(c[1:])
    return '#'+''.join('%02x'%int(v*(1-ratio)+255*ratio)for v in rgb)
def fmt(x):return ('%.3f'%x).rstrip('0').rstrip('.')
# AC1009 DXF / POLYLINE with true independent profiles per visible part; no external font dependency.
def dxf():
    ents=[];layers={}
    def emit(layer,pts,closed=True,aci=7):
        layers[layer]=aci
        if len(pts)<2:return
        ents.extend([0,'POLYLINE',8,layer,66,1,70,int(closed),10,0,20,0,30,0])
        for x,y in pts:ents.extend([0,'VERTEX',8,layer,10,fmt(x),20,fmt(y),30,0])
        ents.extend([0,'SEQEND',8,layer])
    for view,tx,ty,sgn,nm in [('L',0,0,1,'A LEFT'),('R',2460,0,-1,'B RIGHT'),('T',0,930,1,'C TOP'),('F',-30,0,1,'D FRONT'),('B',2610,0,1,'E REAR')]:
        data,outline=views[view]
        for g,m,grp,w in [*data,(outline,'outline','00_Silhouette',1)]:
            if m.startswith('__rim'):continue
            layer=view+'_'+grp; idx={'signal':2,'aqua':4,'light':4,'ochre':2,'outline':7,'white':7}.get(m,8)
            for a in contours(g):
                emit(layer,[(tx+sgn*x,-ty-y)for x,y in a],True,idx)
        xc={'L':217,'R':1330,'F':-108,'B':2528,'T':217}[view]
        for a in contours(word(nm,xc,ty+(4 if view!='T' else -116),len(nm)*10,15,'consolab')):
            emit('VIEW_LABELS',[(x,-y) for x,y in a],True,4)
    l,t,r,b=views['L'][1].bounds
    for x in (l,r):
        emit('DATUM',[(x,-b-8),(x,-b-70)],False,4)
        emit('DATUM',[(x-6,-b-56),(x+6,-b-44)],False,4)
    emit('DATUM',[(l,-b-50),(r,-b-50)],False,4)
    for a in contours(word('PULSE-18   /   %.1f U   /   GAME ART'%(r-l),415,b+23,398,18,'consolab')):
        emit('DATUM',[(x,-y) for x,y in a],True,4)
    seq=[0,'SECTION',2,'HEADER',9,'$ACADVER',1,'AC1009',9,'$EXTMIN',10,-150,20,-1060,9,'$EXTMAX',10,2750,20,50,0,'ENDSEC',0,'SECTION',2,'TABLES',0,'TABLE',2,'LTYPE',70,1,0,'LTYPE',2,'CONTINUOUS',70,0,3,'Solid line',72,65,73,0,40,0.0,0,'ENDTAB',0,'TABLE',2,'LAYER',70,len(layers)+1]
    for name,col in {'0':7,**layers}.items():seq.extend([0,'LAYER',2,name,70,0,62,col,6,'CONTINUOUS'])
    seq.extend([0,'ENDTAB',0,'ENDSEC',0,'SECTION',2,'BLOCKS',0,'ENDSEC',0,'SECTION',2,'ENTITIES',*ents,0,'ENDSEC',0,'EOF'])
    (dst/'P18_5V.dxf').write_text('\n'.join(str(p) for p in seq)+'\n',encoding='ascii')
dxf()
W,H=2240,1584
S=3
im=Image.new('RGB',(W*S,H*S),paper);pen=ImageDraw.Draw(im)
svg=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="420mm" height="297mm">',f'<rect width="100%" height="100%" fill="{paper}"/>']
def pts(p):return [(round(x*S),round(y*S))for x,y in p]
def line(p,c=ink,w=1):
    pen.line(pts(p),fill=c,width=max(1,round(S*w)),joint='curve')
    svg.append('<polyline points="'+' '.join(f'{fmt(x)},{fmt(y)}' for x,y in p)+f'" stroke="{c}" fill="none" stroke-width="{w}" stroke-linejoin="round"/>')
def rect(x,y,w,h,c):
    pen.rectangle(pts([(x,y),(x+w,y+h)]),fill=c)
    svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}"/>')
def poly(g,c=None,edge=None,width=.8):
    # Flatten regions with interiors into trapezoids only for the paper plot. Keep the SVG curves closed.
    for a in sh.get_parts(g):
        if a.geom_type=='MultiPolygon':poly(a,c,edge,width);continue
        if a.geom_type!='Polygon':continue
        rs=list(contours(a))
        if c:
            if a.interiors:
                for t in sh.constrained_delaunay_triangles(a).geoms:pen.polygon(pts(t.exterior.coords),fill=c)
            else:pen.polygon(pts(rs[0]),fill=c)
        for r in rs:
            if edge:pen.line(pts(r+[r[0]]),fill=edge,width=max(1,round(width*S)),joint='curve')
        path=''.join('M'+' '.join(f'{fmt(x)},{fmt(y)}' for x,y in r)+'Z' for r in rs)
        svg.append(f'<path d="{path}" fill="{c or "none"}" fill-rule="evenodd" stroke="{edge or "none"}" stroke-width="{width}" stroke-linejoin="round"/>')
@lru_cache(None)
def font(ft,sz):return ImageFont.truetype('C:/Windows/Fonts/'+ft,round(sz*S))
def tx(x,y,s,size=20,c=ink,f='consola.ttf',align='l'):
    fn=font(f,size);a={'l':'start','m':'middle','r':'end'}[align]
    pen.text((round(x*S),round(y*S)),s,fill=c,font=fn,anchor=align+'s')
    face='Microsoft YaHei' if 'msyh' in f else ('Arial' if 'arial' in f else 'Consolas')
    weight='bold' if 'bd' in f or 'consolab' in f else 'normal'
    svg.append(f'<text x="{x}" y="{y}" fill="{c}" text-anchor="{a}" font-family="{face}" font-weight="{weight}" font-size="{size}">{escape(s)}</text>')
def zh(x,y,s,sz=20,c=ink,b=False,align='l'):tx(x,y,s,sz,c,'msyhbd.ttc' if b else 'msyh.ttc',align)
def gridbox(x,y,w,h,step=40):
    for a in range(x,x+w+1,step):
        for b in range(y,y+h+1,step):
            rect(a,b,1.42,1.42,'#bbcaca')
def plot(v,x,y,k,clip=None):
    data,outline=views[v]
    svg.append(f'<g id="View_{v}_{x}_{y}">')
    for g,m,grp,w in data:
        if clip:g=g.intersection(box(*clip))
        if g.is_empty:continue
        shape=at(g,[k,0,0,k,x,y])
        if m.startswith('__rim'):poly(shape,shade(sw[m[5:]],.19))
        else:poly(shape,sw[m],ink if w else None,.73*k**.45*w)
    if not clip:poly(at(outline,[k,0,0,k,x,y]),None,ink,1.95)
    svg.append('</g>')
def tick(x,y):
    line([(x-5,y+5),(x+5,y-5)],cyan,1.7)
def dim(x1,x2,y,s):
    line([(x1-6,y),(x2+6,y)],cyan,.9)
    for x in (x1,x2):tick(x,y)
    mid=(x1+x2)/2
    rect(mid-53,y-13,106,26,paper);tx(mid,y+6,s,18,cyan,'consolab.ttf','m')
# A3 sheet. Directed left view at large scale, with clearance for the thumb, muzzle and shoe.
rect(48,43,16,68,yellow)
tx(84,98,'PULSE-18',66,ink,'arialbd.ttf')
zh(449,91,'脉冲  /  G18 传说枪身',27,ink,True)
tx(451,114,'LEGENDARY RECEIVER     +     FINISH STUDY',15,muted)
line([(1450,46),(1450,111)],grid,2)
tx(1480,65,'COLD STEEL     /     WEAPON DESIGN',18,muted,'consolab.ttf')
tx(1480,102,'CS  ·  G18  ·  P18  —  01',29,ink,'consolab.ttf')
rect(2011,45,179,65,ink)
tx(2101,86,'MODEL   '+dst.parent.name.removeprefix('Model_'),23,white,'consolab.ttf','m')
line([(48,137),(2190,137)],ink,2.3)
line([(1450,138),(1450,1481)],subtle,.9)
gridbox(87,230,1310,890)
tx(57,177,'A',21,cyan,'consolab.ttf');zh(86,177,'左视图',18,ink,True)
tx(181,177,'PORT ELEVATION',16,muted)
l,t,r,b=views['L'][1].bounds
k=1.34;X=122-l*k;Y=234-t*k
plot('L',X,Y,k)
xl=X+l*k;xr=X+r*k;yt=Y+t*k;yb=Y+b*k
dim(xl,xr,201,'%.1f U'%(r-l))
line([(xl,192),(xl,Y+130*k)],cyan,.85)
line([(xr,192),(xr,Y+574*k)],cyan,.85)
line([(76,yt),(X+796*k,yt)],grid,.8)
line([(76,yb),(X+928*k,yb)],grid,.8)
line([(79,yt-5),(79,yb+5)],cyan,.85);tick(79,yt);tick(79,yb)
rect(51,656,57,44,paper);tx(79,673,'%.1f'%(b-t),17,cyan,'consolab.ttf','m');tx(79,694,'U',16,cyan,'consolab.ttf','m')

# Upper and lower callouts occupy the negative space rather than the projected contours.
def leftcall(a,b,c,d,e,n,s):
    line([(a,b),(c,d),(e,d)],cyan,1.15);poly(C(a,b,4.3),paper,cyan,1.3)
    tx(e,d-8,n,16,cyan,'consolab.ttf');zh(e+29,d-8,s,16,ink,True)
leftcall(X+827*k,Y+79*k,866,282,699,'01','可拆微型反射镜')
leftcall(X+517*k,Y+366*k,437,782,177,'02','双窗光学模块')
leftcall(X+1000*k,Y+511*k,939,964,741,'03','分区防滑贴片')
tx(150,878,'CMF    /    01 – 05',19,cyan,'consolab.ttf')
zh(150,916,'材质与分色',25,ink,True)
for j,(m,s) in enumerate([('signal','脉冲黄'),('white','陶瓷白'),('slate','钛灰'),('elastomer','防滑黑'),('aqua','冷青')]):
    x=151+j*109
    rect(x,949,99,48,'#'+MAT[m][0]);zh(x,1028,s,17,ink,True);tx(x,1054,'#'+MAT[m][0].upper(),16,muted)
line([(50,1171),(1450,1171)],subtle,.8)
tx(58,1216,'B',21,cyan,'consolab.ttf');zh(86,1216,'俯视图',18,ink,True)
tx(181,1216,'TOP PLAN',16,muted)
gridbox(87,1256,1310,180)
plot('T',X,1345,k)
for x in (76,1355):line([(x,1345),(x+34,1345)],cyan,1.1)
# Orthographic end profiles, centred on the same centreline as the main optic.
for x,title,letter,en,view in [(1491,'前视图','C','FRONT','F'),(1861,'后视图','D','REAR','B')]:
    tx(x,181,letter,21,cyan,'consolab.ttf');zh(x+29,181,title,18,ink,True)
    tx(x+122,181,en,16,muted)
    gridbox(x,230,270,590)
    cx=x+161
    line([(cx,214),(cx,844)],grid,1.2)
    plot(view,cx,182,.89)
    line([(cx-104,845),(cx+104,845)],subtle,.9)
line([(1450,879),(2190,879)],subtle,.9)
tx(1491,922,'E',21,cyan,'consolab.ttf');zh(1520,922,'侧屏与拨片',18,ink,True);tx(1703,922,'DETAIL  /  01',16,muted)
rect(1490,947,659,188,panel)
plot('L',1490-760*2.15,947-136*2.15,2.15,(760,136,1066.5,223.4))
line([(1450,1171),(2190,1171)],subtle,.8)
tx(1491,1216,'F',21,cyan,'consolab.ttf');zh(1520,1216,'下挂模块',18,ink,True);tx(1703,1216,'DETAIL  /  02',16,muted)
rect(1490,1232,659,235,panel)
plot('L',1492-205*1.32,1232-249*1.32,1.32,(205,249,684,427))
line([(48,1482),(2190,1482)],ink,2.1)
zh(55,1527,'游戏外观模型',19,ink,True)
zh(231,1527,'U 为相对设计单位。左视依照概念图，其他视角按游戏骨架和分件补全。',17,muted)
tx(1599,1528,'FPSGAME     /     2026.12.29',18,muted)
tx(2188,1528,'02   /   02',20,ink,'consolab.ttf','r')
svg.append('</svg>')
(dst/'P18_A3.svg').write_text('\n'.join(svg),encoding='utf8')
im.resize((4480,3168),Image.Resampling.LANCZOS).save(dst/'P18_A3.png',dpi=(271,271))
im.resize((1792,1267),Image.Resampling.LANCZOS).save(dst/'P18_sheet.png')
print('CAD',dst)
