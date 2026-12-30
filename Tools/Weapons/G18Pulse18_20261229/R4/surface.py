"""Recesses, polished die edges, controlled enamel wear and rubber islands in model space."""
import numpy as np
import cv2
from R2.finish_detail import speckle
def scratch_field():
    seed=np.random.default_rng(1804)
    board=np.zeros((1500,5050),dtype='uint8')
    for i in range(375):
        x=seed.uniform(224,1071);y=seed.uniform(121,397)
        if 808<x<897 and 159<y<206:continue
        angle=seed.uniform(-1.48,1.48);L=seed.uniform(1.1,8.4)
        if i%19==0:L*=2.75
        x2=x+np.cos(angle)*L;y2=y+np.sin(angle)*L
        def point(u,v):return round((u-175)*5),round((v-110)*5)
        cv2.line(board,point(x,y),point(x2,y2),int(seed.uniform(44,136)),1 if i%8 else 2,cv2.LINE_AA)
    for j in range(610):
        x=seed.uniform(231,1068);y=seed.choice([144,217,220,247,305,338,350])+seed.normal(0,1.5)
        if y>255 and x>530:continue
        cv2.ellipse(board,point(x,y),(int(seed.uniform(1,8)),int(seed.uniform(1,3))),float(seed.uniform(-40,40)),0,360,int(seed.uniform(62,210)),-1,cv2.LINE_AA)
    return cv2.GaussianBlur(board,(3,3),.395).astype('f')/255
SCR=scratch_field()
def finish(X,Y,D,norm,mid,base,keys,idx,reg,ink,tags,ao,g,f,p):
    # Return albedo, roughness, metal, small-scale physical height and polished edge weight.
    rgb=base[:,:3].copy();r=base[:,3].copy();met=base[:,4].copy();grain=base[:,5]
    def ismat(*ks):return np.isin(mid,[keys.index(k) for k in ks])
    rubber=ismat('elastomer');poly=ismat('graphite','core','cast','pad','shadow')
    painted=ismat('slate','beadblast','white','signal','gold','WornPVD')
    optic=ismat('blackglass','prism','vapor','lensdot','light','led')
    steel=(met>250)&~optic
    stamp=(ink!=0)
    f0=norm[:,0];f1=norm[:,1];f2=norm[:,2]
    top=abs(f2)>.86
    u=X+np.where(abs(f0)>.81,D,0)
    v=np.where(top,D,Y)
    # Tiny, broken milling striations follow the long axis. Keep the flat faces quiet.
    stria=np.sin(v*3.11+.05*u)*.42+np.sin(v*5.89-.013*u)*.35+np.sin(v*9.43+.007*u)*.23
    variation=np.sin(.105*X+.15*Y)*np.sin(.093*Y-.047*D)
    quiet=.52*g+.43*f+.166*p
    # Angular bevel and sparse edge wear. The overmould stays entirely nonmetallic.
    ax=np.max(np.abs(norm),axis=1)
    ed=np.clip((.997-ax)*6,0,1)
    bevel=ed*(~poly&~rubber&~optic)*(.25+.75*(abs(f1)>.18))
    limited=np.clip((abs(D)-27.)/19,0,1)
    xx=np.clip((X-175)*5,0,5048).astype('i')
    yy=np.clip((Y-110)*5,0,1498).astype('i')
    cut=SCR[yy,xx]*limited*(~rubber&~poly&~optic&~stamp)*(Y<405)
    grit=np.maximum(0,quiet-1.15)*bevel
    edge=bevel*(.74+.2*variation)
    lum=quiet*grain*1.6+stria*steel*.94+variation*.64+edge*7.3+grit*7.4+cut*24
    r+=quiet*4.1+stria*steel*3.3+variation*2.9-(grit*8+edge*14)-cut*19
    height=.5+g*.00102+f*.00058+steel*(stria*.00075)-cut*.008
    height+=poly*(f*.00205+p*.00081+g*.002)
    height+=painted*(f*.00055+g*.00058)
    # Model the leather-like injection grain; no photo projection.
    if rubber.any():
        x=X[rubber];y=Y[rubber]
        h=speckle(x*.88,y*.88)
        grain2=speckle(x*1.52+31,y*1.52+11)
        pressure=np.exp(-((x-918.)/57)**2-((y-313.)/20.)**2)
        r[rubber]+=h*13+grain2*5-pressure*28+quiet[rubber]*5
        lum[rubber]+=h*7.9+grain2*2.7+2.8+pressure*1.4
        height[rubber]=.5+h*.073+grain2*.036+quiet[rubber]*.024
    # The flat display gets a faint cold edge, a clean dark polariser and no speckle.
    if optic.any():
        height[optic]=.5
        lum[optic]=0
        r[optic]=base[optic,3]
        screen=ismat('blackglass')
        fres=np.exp(-((Y-166.)/5.1)**2)*8+np.maximum(0,(843-X)/52)*2.5
        rgb[screen]+=fres[screen,None]*np.array([.24,.74,.9])
    printed=ismat('stencil','white','aqua')&stamp
    height[printed]+=.0012
    # Tight occlusion in recessed interfaces; preserve the independent linear AO map.
    rgb+=lum[:,None]
    rgb*=np.clip(1.-(1.-ao[:,None])*.41,.69,1.)
    # The fine bevel bordering the powder coat is brighter than the field.
    slide=(reg==1)&(abs(D)>48)
    crest=slide.astype('f')*np.exp(-((Y-145.4)/.72)**2)
    rgb+=crest[:,None]*21
    # Avoid projection noise in the large satin planes.
    height[steel]=.5+(height[steel]-.5)*.46
    r[steel]=base[steel,3]+(r[steel]-base[steel,3])*.47
    return rgb,r,met,height,np.clip(edge+cut,0,1)
