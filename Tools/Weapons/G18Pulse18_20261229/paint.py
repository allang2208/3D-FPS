"""Vector paint paths. All lettering is legible in the intended view, including the reverse face."""
from functools import lru_cache
from matplotlib.textpath import TextPath
from matplotlib.font_manager import FontProperties
from shapely.geometry import Polygon,box
from shapely.affinity import scale,translate
from shapely.ops import unary_union
from design import P,C,R,slot
import numpy as np
@lru_cache(None)
def typeface(s,font):
    fp=FontProperties(fname='C:/Windows/Fonts/'+font+'.ttf')
    result=Polygon()
    for coords in TextPath((0,0),s,size=50,prop=fp).to_polygons():
        g=Polygon(coords).buffer(0)
        result=result.symmetric_difference(g)
    return result.simplify(.035)
def word(s,x,y,w,h,font='arialbd'):
    g=typeface(s,font);a,b,c,d=g.bounds
    return translate(scale(translate(g,-a,-d),w/(c-a),-h/(d-b),origin=(0,0)),x,y)
def graphic(side=1):
    paths=[]
    def add(g,col='white',surface='slide'):
        paths.append((g,col,surface))
    def label(t,x,y,w,h,color='white',surf='slide',font='arialbd'):
        g=word(t,x,y,w,h,font)
        if side<0:g=scale(g,-1,1,origin=(x+w/2,0))
        add(g,color,surf)
    add(P(359,115,424,115,421,222,359,222),'white')
    add(P(428,115,444,115,442,174,427,189),'signal')
    add(P(427,204,442,189,442,222,426,222),'signal')
    add(P(598,218,635,181,663,181,663,210,625,218) if side>0 else P(601,218,630,191,663,191,663,209,626,218),'white')
    bolt=P(669,181,738,181,794,123,861,123,847,144,835,146,803,146,803,160,842,160,842,186,806,218,706,218,705,210,669,210)
    if side<0:bolt=bolt-box(603,138,812,185)
    add(bolt,'signal')
    add(P(729,172,747,154,754,154,737,172),'aqua')
    add(P(782,210,800,192,805,192,788,210),'steel')
    add(P(337,152,348,152,348,161),'aqua')
    add(P(1060,152,1067,152,1067,160,1065,160,1065,154,1060,154),'aqua')
    add(P(356,209,365,209,365,201,367,201,367,211,356,211),'aqua')
    add(R(890,209,9,1.6,.6),'aqua')
    # Crisp stencil stamp and pulse train. Avoid the gibberish of the reference microtype.
    label('PULSE-18',452,153,137,21)
    label('AUTO  //  1200 RPM',453,178,83,7.6,'white','slide','arial')
    label('VECTOR MOTION   /   SERIES  01',453,194,112,5.1,'white','slide','consolab')
    label('P18   /   CS DIVISION',453,203,79,5.1,'white','slide','consolab')
    label('T25',885,151,12,4,'aqua')
    for i in range(21):
        h=3+(i*23%7)
        add(box(543+i*2.24,209-h,544+i*2.24,209))
        add(box(720+i*2.72,209-h,721.1+i*2.72,209),'core')
    for i in range(3):add(slot(651+i*3,193,655+i*3,187,1.4),'graphite')
    for i in range(4):
        a=box(373,152,379,153.6).union(box(373,152,374.6,158))
        from shapely.affinity import rotate
        add(rotate(a,i*90,(380,159)),'core')
    add(slot(375,154,385,164,1.2).union(slot(375,164,385,154,1.2)),'core')
    a=P(382,209,390,195,398,209);add(a-a.buffer(-1.35),'core')
    add(box(389.4,201,390.6,205),'core');add(C(390,206.5,.76,12),'core')
    for ox,oy,sz,col in [(402,195,14,'core'),(306,195,14,'fog')]:
        for i in range(10):
            for j in range(10):
                if (i**2+3*j+7*i*j)%11<5:
                    x=ox+i*sz/10;y=oy+j*sz/10
                    add(box(x,y,x+sz*.09,y+sz*.09),col)
    label('CS / 18.01',323,197,27,4,'fog','slide','consolab')
    label('SIGNAL',323,204,22,4,'fog','slide','consolab')
    # Lower receiver lines repeat the break at the slide seam.
    add(box(377,218,422,281),'white','rail')
    add(box(427,218,442,281),'signal','rail')
    label('1200',820 if side==1 else 849,175,39,14,'light','display','consola')
    label('// RPM',863 if side==1 else 816,182,23,6,'light','display','consolab')
    add(R(819,169,67,1,.45),'aqua','display')
    return paths
