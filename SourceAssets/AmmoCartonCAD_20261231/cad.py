"""Editable millimetre elevations for the Cold Steel prop cartons.

ASCII DXF AC1009 with native entity layers. The technical PDF is drawn from
the same entity list as the model-space files, at 1:1 on A3 landscape.
"""
from pathlib import Path
from contextlib import contextmanager
import math
import cartons as art

ROOT=art.OUT
DXF=ROOT/'DXF'
DXF.mkdir(exist_ok=True)
LAYERS={
'01_BOARD':(7,art.INK,.34),'02_CREASE':(8,'#748990',.18),
'03_TRAY':(5,'#3b7084',.22),'04_VISIBLE':(30,'#985724',.26),
'05_PRINT':(7,'#2c3b43',.22),'06_BADGE':(7,'#334950',.23),
'07_GREEN':(3,'#28634b',.26),'08_BLUE':(151,'#2c668e',.26),'09_RED':(1,'#a53d2c',.26),
'10_DIM':(4,art.TEAL,.19),'11_ANNOTATION':(8,art.SUB,.19),
'12_BORDER':(8,'#7d898b',.19),'13_AXIS':(8,'#9ca7a9',.13)}
BOARD,CREASE,TRAY,ROUND,INK,STAMP,G,B,R,DIM,NOTE,BORDER,AXIS=LAYERS

def wire(d,layer,P,loop=False):
    for a,b in zip(P,P[1:]+([P[0]] if loop else [])):
        if a!=b:d.append(('LINE',layer,*a,*b))

def line(d,layer,x,y,u,v):
    wire(d,layer,[(x,y),(u,v)])
def frame(d,layer,x,y,w,h):
    wire(d,layer,[(x,y),(x+w,y),(x+w,y+h),(x,y+h)],True)
def circ(d,layer,x,y,r):d.append(('CIRCLE',layer,x,y,r))
def label(d,layer,x,y,s,h=3,angle=0):d.append(('TEXT',layer,x,y,s,h,angle))
def dash(d,l,x,y,u,v):
    n=max(1,round(math.hypot(x-u,y-v)/4))
    for k in range(n):
        x1=k/n;x2=(k+.65)/n
        line(d,l,x+(u-x)*x1,y+(v-y)*x1,x+(u-x)*x2,y+(v-y)*x2)
def dim_h(d,x,y,w,delta):
    y1=y+delta
    for a,z in [(x,1),(x+w,-1)]:
        line(d,DIM,a,y,a,y1+math.copysign(1.6,delta))
        wire(d,DIM,[(a+z*2.2,y1-.47),(a,y1),(a+z*2.2,y1+.47)])
    line(d,DIM,x,y1,x+w,y1)
    s=art.fmt(w);label(d,DIM,x+w*.5-len(s),y1-1.35,s,3.1)
def dim_v(d,x,y,h,delta):
    x1=x+delta
    for a,z in [(y,1),(y+h,-1)]:
        line(d,DIM,x,a,x1+math.copysign(1.6,delta),a)
        wire(d,DIM,[(x1-.47,a+z*2.2),(x1,a),(x1+.47,a+z*2.2)])
    line(d,DIM,x1,y,x1,y+h)
    s=art.fmt(h);label(d,DIM,x1-1.35,y+h*.5+len(s),s,3.1,90)

def badge(d,a,x,y,s):
    # Project the original artwork outlines onto a CAD plotting plane.
    original={k:getattr(art,k) for k in ('poly','L','line','circle','local')}
    tr=[(x-s/2,y-s/2,s/100,s/100)]
    def localpt(x,y):
        X,Y,S,T=tr[-1]
        return X+S*x,Y+T*y
    @contextmanager
    def push(o,v,k,t=None):
        X,Y,S,T=tr[-1]
        tr.append((*localpt(o,v),S*k,T*(k if t is None else t)))
        try:yield
        finally:tr.pop()
    def lines(p,*args):wire(d,STAMP,[localpt(*q) for q in p])
    def poly(p,*args):wire(d,STAMP,[localpt(*q) for q in p],True)
    def L(x,y,r,t,*args):line(d,STAMP,*localpt(x,y),*localpt(r,t))
    def circle(x,y,r,*args):circ(d,STAMP,*localpt(x,y),abs(r*tr[-1][2]))
    art.local=push;art.poly=poly;art.L=L;art.line=lines;art.circle=circle
    try:art.crest(a,50,50,100,art.INK,art.WHITE)
    finally:
        for key,val in original.items():setattr(art,key,val)

def legend(d,a,t,x,y,closed=False):
    w,f=a.w,a.front; col=(None,G,B,R,B)[t]
    line(d,INK,x+w*.258,y,x+w*.258,y+f)
    line(d,INK,x+w*.267,y,x+w*.267,y+f)
    badge(d,a,x+w*.128,y+f*.446,min(w*.206,f*.64))
    label(d,INK,x+.055*w,y+f*.89,a.en,min(f*.06,w*.022))
    line(d,col,x+.30*w,y+f*.248,x+.95*w,y+f*.248)
    line(d,col,x+.30*w,y+f*.733,x+.95*w,y+f*.733)
    name=a.cal.replace('×','x')
    label(d,INK,x+.30*w,y+f*.62,name,min(f*.263,.49*w/(len(name)*.79)))
    label(d,INK,x+.30*w,y+f*.908,art.sku(a,t),min(f*.11,.28*w/(len(art.sku(a,t))*.8)))
    frame(d,col,x+.832*w,y+.316*f,w*.12,.343*f)
    label(d,col,x+.855*w,y+.55*f,art.ROMAN[t],min(w*.032,f*.145))
    if not closed:label(d,INK,x+.681*w,y+.164*f,a.key+' '+a.typecode,min(f*.061,.018*w))
    label(d,INK,x+w*.779,y+f*.905,'LOT '+str(2400+17*a.num+t),min(f*.072,w*.021))
    n=2 if t==4 else t
    sw=.025*w
    for i in range(n):
        u=x+.60*w+sw*i*1.45
        wire(d,col,[(u,y+f*.91),(u+sw*.6,y+.8*f),(u+sw*1.6,y+.8*f),(u+sw,y+f*.91)],True)

def elevations(a):
    d=[];w,h,f,b=a.w,a.h,a.front,a.d
    vx=26;bottom=156;tip=bottom-h;front=bottom-f
    # Open front; the stack height and all silhouettes are external prop cues.
    lidtop=tip-b*art.SN;tt=lidtop-a.flap*art.CS
    frame(d,BOARD,vx,tt,w,bottom-tt)
    line(d,BOARD,vx,lidtop,vx+w,lidtop)
    line(d,BOARD,vx,tip,vx+w,tip)
    dash(d,CREASE,vx,tip+1,vx+w,tip+1)
    for side,k in ((vx,1),(vx+w,-1)):
        wire(d,CREASE,[(side,tip),(side+2.5*k,lidtop+1.5),(side,lidtop)])
    label(d,INK,vx+3.2,lidtop-1.1,'COLD STEEL   /   '+a.cal.replace('×','x')+'   /   '+art.sku(a,3),min(a.flap*.152,3.05))
    label(d,NOTE,vx+4,tip-b*.42,'LOT  '+str(2403+a.num*17)+'     SERIES 03   /   '+a.en,2.3)
    # Only show the parts of the rounds visible over the carton lip.
    p=(w-3)/a.cols
    for i in range(a.cols):
        x=vx+1.5+p*(i+.5)
        y=tip+.067*h
        r=p*.419
        if a.kind=='S':
            shape=[(-r,front),(-r,y+1.1),(-.88*r,y),(.88*r,y),(r,y+1.1),(r,front)]
            for k in range(1,12):
                q=x-r+2*r*k/12
                line(d,ROUND,q,y+1.5,q,front)
        else:
            span=front-y
            short=a.kind in ('P','V')
            q=[(.15,.0),(.51,.063),(.77,.19),(.94,.35),(.96,.55),(1,.61),(1,1)] if short else [(.04,.0),(.25,.13),(.49,.34),(.625,.595),(.68,.81),(.73,.85),(.73,1.)]
            shape=[(-r*x0,y+span*y0) for x0,y0 in reversed(q)]+[(r*x0,y+span*y0) for x0,y0 in q]
            S=.56 if short else .825
            line(d,ROUND,x-r*(.95 if short else .68),y+span*S,x+r*(.95 if short else .68),y+span*S)
        wire(d,ROUND,[(x+xx,yy) for xx,yy in shape])
        if abs(x-(vx+w/2))<w*.083:
            extra=min(a.notch*.92,front-y)
            for k in (-1,1):line(d,ROUND,x+.7*k*r,front,x+k*r,front+extra)
    wire(d,BOARD,[(vx+x,front+y) for x,y in art.frontshape(a)],True)
    legend(d,a,3,vx,front)
    dim_h(d,vx,bottom,w,8)
    dim_v(d,vx+w,front,f,8)
    dim_v(d,vx,tip,h,-7)
    # Open side and lid, true panel lengths.
    sx=vx+w+14
    P=(sx+b,tip);U=(sx+b+b*art.CS,tip-b*art.SN);V=(U[0]-a.flap*art.SN,U[1]-a.flap*art.CS)
    wire(d,BOARD,[(sx,bottom),(sx+b,bottom),P,(sx+.70*b,tip),(sx,front)],True)
    wire(d,BOARD,[P,U,V])
    wire(d,CREASE,[(P[0]-.85,P[1]),(U[0]-.85,U[1]+.42),(V[0],V[1]+.9)])
    dash(d,CREASE,sx,tip,*P)
    dash(d,CREASE,sx,tip,sx,front)
    for j in range(a.rows):
        x=sx+b*(j+.5)/a.rows;dash(d,TRAY,x,tip+2,x,bottom-2)
    dim_h(d,sx,bottom,b,8)
    circ(d,CREASE,*P,1.1)
    wire(d,DIM,[(P[0]+b*.49*math.cos(math.radians(i)),P[1]-b*.49*math.sin(math.radians(i))) for i in range(68,181,4)])
    label(d,DIM,P[0]-6,tip-b*.59-2,'112 deg',2.7)
    # Plan view. Paper separator and individual recesses.
    yy=183
    frame(d,BOARD,vx,yy,w,b)
    frame(d,TRAY,vx+1,yy+1,w-2,b-2)
    for j in range(a.rows):
        cy=yy+1.5+(j+.5)*(b-3)/a.rows
        for i in range(a.cols):
            rx=vx+1.5+p*(i+.5);r=.422*min(p,(b-3)/a.rows)
            circ(d,TRAY,rx,cy,r+.26)
            circ(d,ROUND,rx,cy,r)
            circ(d,ROUND,rx,cy,r*.74)
            if a.kind=='S':
                for k in range(8):
                    line(d,ROUND,rx,cy,rx+math.cos(k*math.pi/4)*r*.74,cy+math.sin(k*math.pi/4)*r*.74)
            else:circ(d,ROUND,rx,cy,r*.19)
        if j:line(d,TRAY,vx+1,yy+1.5+j*(b-3)/a.rows,vx+w-1,yy+1.5+j*(b-3)/a.rows)
    dash(d,AXIS,vx+w*.5,yy-3,vx+w*.5,yy+b+3)
    dim_h(d,vx,yy+b,w,7)
    dim_v(d,vx,yy,b,-7)
    # Closed reverse panel
    xx=404-w;ry=255-h
    frame(d,BOARD,xx,ry,w,h)
    frame(d,INK,xx+w*.035,ry+h*.105,w*.93,h*.79)
    line(d,INK,xx+.065*w,ry+.415*h,xx+.93*w,ry+.415*h)
    label(d,INK,xx+.065*w,ry+h*.314,'COLD STEEL   /   '+a.typecode,min(.117*h,4.5))
    label(d,INK,xx+.065*w,ry+h*.68,a.cal.replace('×','x'),min(.22*h,w*.058))
    label(d,INK,xx+.55*w,ry+h*.68,art.sku(a,3),min(.129*h,3.6))
    label(d,INK,xx+.065*w,ry+h*.83,a.key+'    /    '+a.en,min(.08*h,3.1))
    for k in range(13):
        x=xx+w*(.77+.012*k);line(d,INK,x,ry+.50*h,x,ry+.785*h)
    # Print layer and closed flap
    xx=404-w;ty=56
    frame(d,BOARD,xx,ty,w,h)
    legend(d,a,3,xx,ty+h-f,True)
    wire(d,BOARD,[(xx+x,ty+y) for x,y in art.flapshape(a)],True)
    label(d,INK,xx+4,ty+a.flap*.62,'COLD STEEL    /    '+a.cal.replace('×','x')+'   '+art.sku(a,3),4.2)
    dim_h(d,xx,ty,w,-7)
    dim_v(d,xx,ty,h,-6)
    dash(d,CREASE,xx+1,ty+h-f,xx+w-1,ty+h-f)
    # Stable keys for native drafting and PDF.
    label(d,NOTE,16,21,'A    OPEN FRONT   /   '+a.key,3.45)
    label(d,NOTE,16,174,'C    TRAY   /   PLAN',3.45)
    label(d,NOTE,sx,173,'B    SIDE',3.15)
    label(d,NOTE,260,37,'D    CLOSED FRONT',3.45)
    label(d,NOTE,260,160,'E    REVERSE',3.45)
    label(d,NOTE,16,266,'CLOSED   '+art.fmt(w)+' x '+art.fmt(b)+' x '+art.fmt(h)+' mm    /    DISPLAY ONLY',3.15)
    return d

def export_dxf(file,lst):
    output=[]
    def tag(code,value):
        if isinstance(value,float):value=f'{value:.5f}'
        output.extend([str(code),str(value)])
    def point(code,x,y):
        tag(code,x);tag(code+10,y);tag(code+20,0.)
    tag(0,'SECTION');tag(2,'HEADER');tag(9,'$ACADVER');tag(1,'AC1009')
    tag(9,'$MEASUREMENT');tag(70,1);tag(9,'$LUNITS');tag(70,2);tag(9,'$LUPREC');tag(70,1)
    tag(9,'$EXTMIN');point(10,0.,0.);tag(9,'$EXTMAX');point(10,605.,297.)
    tag(0,'ENDSEC')
    tag(0,'SECTION');tag(2,'TABLES')
    tag(0,'TABLE');tag(2,'LTYPE');tag(70,1);tag(0,'LTYPE');tag(2,'CONTINUOUS')
    tag(70,0);tag(3,'Solid line');tag(72,65);tag(73,0);tag(40,0.);tag(0,'ENDTAB')
    tag(0,'TABLE');tag(2,'LAYER');tag(70,len(LAYERS)+1)
    for layer,(idx,_,_) in [('0',(7,'',0)),*LAYERS.items()]:
        tag(0,'LAYER');tag(2,layer);tag(70,0);tag(62,idx);tag(6,'CONTINUOUS')
    tag(0,'ENDTAB')
    tag(0,'TABLE');tag(2,'STYLE');tag(70,1);tag(0,'STYLE');tag(2,'STANDARD');tag(70,0)
    tag(40,0.);tag(41,1.);tag(50,0.);tag(71,0);tag(42,2.5);tag(3,'txt');tag(4,'');tag(0,'ENDTAB')
    tag(0,'ENDSEC');tag(0,'SECTION');tag(2,'BLOCKS');tag(0,'ENDSEC')
    tag(0,'SECTION');tag(2,'ENTITIES')
    for typ,l,x,y,*spec in lst:
        tag(0,typ);tag(8,l);point(10,x,297.-y)
        if typ=='LINE':point(11,spec[0],297.-spec[1])
        if typ=='CIRCLE':tag(40,spec[0])
        if typ=='TEXT':
            s,h,angle=spec;tag(40,h*.79);tag(1,s);tag(50,float(angle));tag(7,'STANDARD')
    tag(0,'ENDSEC');tag(0,'EOF')
    file.write_bytes(('\r\n'.join(output)+'\r\n').encode('ascii'))

def plot(a,d):
    c=art.c
    c.bookmarkPage(a.key);c.addOutlineEntry(a.key+'  /  '+a.cal,a.key)
    c.saveState();c.translate(0,297*art.mm);c.scale(art.mm,-art.mm);c.setLineCap(1);c.setLineJoin(1)
    art.box(0,0,420,297,art.WHITE)
    for typ,l,x,y,*spec in d:
        _,col,lw=LAYERS[l]
        if typ=='LINE':art.L(x,y,*spec,col,lw)
        if typ=='CIRCLE':art.circle(x,y,spec[0],None,col,lw)
        if typ=='TEXT':
            s,h,ang=spec
            if ang==90:
                with art.field((x,y),(0,-1),(1,0)):art.txt(0,0,s,h,col,'mb')
            else:art.txt(x,y,s,h,col,'mb')
    c.restoreState();c.showPage()

def main():
    art.startpdf('CS_Orthographic_1to1_R1.pdf','冷钢弹药纸盒  /  正投影 1:1')
    for a in art.ALL:
        d=elevations(a)
        frame(d,BORDER,8,8,404,281)
        line(d,BORDER,8,272,412,272)
        line(d,BORDER,228,177,228,272)
        label(d,INK,14,282.5,'FPSGAME   /   COLD STEEL      '+a.key+'     '+a.cal.replace('×','x')+'     '+a.en,4.6)
        label(d,NOTE,236,282,'GAME PROP    /    A3    /    1:1    /    mm    /    R1',3.8)
        for j,(name,col) in enumerate([('BOARD',BOARD),('VISIBLE',ROUND),('TRAY',TRAY),('DIM',DIM)]):
            x=266+j*35;line(d,col,x,16,x+7,16)
            label(d,col,x+9,17,name,2.78)
        if not a.variants()[3][1]:label(d,NOTE,260,26,'SERIES III  /  PROPOSED ARTWORK',3.0)
        plot(a,d)
        # Additional flat labels sit outside the A3 drawing border, in model space.
        for j,t in enumerate(a.variants()):
            x=440;y=14+j*(a.front+16)
            label(d,(None,G,B,R,B)[t],x,y-4,'ART  '+art.CAP[t]+'   /   '+art.sku(a,t),3.35)
            wire(d,BOARD,[(x+dx,y+dy) for dx,dy in art.frontshape(a)],True)
            legend(d,a,t,x,y)
        export_dxf(DXF/(a.key+'_'+a.en+'.dxf'),d)
    art.c.save()

if __name__=='__main__':main()
