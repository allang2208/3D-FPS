"""Material-space bake for the Confluence obelisk. Linear scalars, sRGB base and emission.
Positions and occlusion come from the Blender casting. All visible grain uses physical cm.
"""
from pathlib import Path
import sys,json,math,os
import numpy as np, cv2
from numba import njit,prange,set_num_threads
from math import sqrt,sin,cos,exp,floor,pi,atan2
set_num_threads(min(5,os.cpu_count() or 2))
cv2.setNumThreads(2)
cache=Path(sys.argv[1]);out=Path(sys.argv[2])/'Textures'
info=json.loads((cache/'layout.json').read_text(encoding='utf8'))
a=np.load(cache/'surface.npz')
P=a['P'];UV=a['UV'];AO=a['AO']
skin_loss=a['loss'];nz=a['N'][:,2]
S=info['resolution'];pad=info['gutter']
# All noise volumes are material-coordinate fields shared by the differently oriented charts.
noise=np.random.default_rng(731123).random((128,128,128),dtype=np.float32)
@njit(inline='always')
def sat(v):return min(max(v,0.),1.)
@njit(inline='always')
def sm(a,b,x):
    f=sat((x-a)/(b-a));return f*f*(3.-2.*f)
@njit(inline='always')
def lerp(a,b,t):return a+(b-a)*t
@njit(inline='always')
def frac(t):return t-floor(t)
@njit
def val(x,y,z):
    i=floor(x);j=floor(y);k=floor(z)
    f=x-i;g=y-j;h=z-k
    f=f*f*(3.-2*f);g=g*g*(3.-2*g);h=h*h*(3.-2*h)
    i0=i&127;i1=(i+1)&127;j0=j&127;j1=(j+1)&127;k0=k&127;k1=(k+1)&127
    x0=lerp(noise[k0,j0,i0],noise[k0,j0,i1],f)
    x1=lerp(noise[k0,j1,i0],noise[k0,j1,i1],f)
    x2=lerp(noise[k1,j0,i0],noise[k1,j0,i1],f)
    x3=lerp(noise[k1,j1,i0],noise[k1,j1,i1],f)
    return 2.*lerp(lerp(x0,x1,g),lerp(x2,x3,g),h)-1.
@njit
def fissure(x,y,z):
    ix=floor(x);iy=floor(y);iz=floor(z);d1=100.;d2=100.
    for i in range(ix-1,ix+2):
        for j in range(iy-1,iy+2):
            for k in range(iz-1,iz+2):
                dx=i+.1+.80*noise[i&127,j&127,k&127]-x
                dy=j+.1+.80*noise[(j+5)&127,(k+23)&127,i&127]-y
                dz=k+.1+.80*noise[(k+61)&127,i&127,(j+4)&127]-z
                d=dx*dx+dy*dy+dz*dz
                if d<d1:d2=d1;d1=d
                elif d<d2:d2=d
    return sqrt(d2)-sqrt(d1)
@njit
def lime(x,y,z,ao,w,u,v,seed,k):
    # The grey cell scale follows T2 limestone, with the exposed hero face one value step lighter.
    mass=val(x*.017,y*.017,z*.017)
    cloud=val(x*.048+2,y*.048,z*.048+11)
    sediment=val(x*.12+16,y*.125,z*.15)
    veins=val(x*.225,y*.225,z*.36-8)
    grains=val(x*.89,y*.89,z*.89)
    pits=val(x*1.96+3,y*1.96,z*1.96)
    dust=val(x*3.93,y*3.93,z*3.93)
    fine=val(x*9.22,y*9.22,z*9.22)
    lam=val(x*.024+11,y*.043,z*.626+x*.124+y*.153+.46*sediment)
    runoff=.61*val(x*.177+11,y*.21,z*.013+13)+.39*val(x*.57,y*.74,z*.024)
    pores=sm(.51,.94,pits*.81+.32*dust+grains*.24)
    freckle=sm(.56,.89,grains+.25*veins)
    rim=sm(.55,.91,w)
    sheltered=sat(1.17*(1-ao)+.51*(1.-sm(.10,.49,w)))
    tide=1.-sm(2.,52.,z+16.*sediment+7*veins+25*mass)
    shelf=1.-sm(56.,108.,z+21*cloud+7*grains)
    moss=sm(.52,1.06,.50*tide+.28*shelf+.62*sheltered+.32*cloud+.29*sediment+.21*grains+.17*dust-.14*rim)
    if k==3:moss*=.45
    scale=59. if k<=3 else 28.
    warp=3.2*sediment+1.27*veins+.54*grains+.33*pits
    gap=fissure((x+warp)/scale,(y+2.*cloud-.47*warp)/scale,(z+2*mass+.35*warp)/scale)*scale
    broken=sm(-.09,.46,.35*mass-.71*cloud+.4*sediment+.22*veins+.12*sheltered)
    width=.145+.13*(1.+grains)+.16*sheltered
    split=(1.-sm(.025,width,gap))*broken
    scar=(1.-sm(.06,2.45*width,gap))*broken
    # Asymmetric stepped fracture with fine offshoots, designed across the front jamb.
    if k<=3:
        q=z-(213.-.65*x+6.27*sin(.081*x)+2.8*sin(.23*x)+.72*warp)
        line=(1.-sm(.023,.52,abs(q)))*sm(-4.,52.,-x)*sm(16.,48.,-y)
        bq=abs(z-(177.-1.29*x+2.57*sin(.17*x)+.69*warp))
        line=max(line,(1.-sm(.015,.35,bq))*sm(54.,77.,-x)*sm(9.,44.,-y))
        line=max(line,(1.-sm(.03,.34,abs(z-537.+.53*x-2.4*sin(.21*x)-warp)))*sm(-27.,-3.,x)*sm(5.,19.,-y))
        split=max(split,line);scar=max(scar,line*.64)
    mineral=sm(.28,.82,runoff+.24*cloud+.23*sediment)*(.50+.44*sheltered)
    h=.092*sediment+.075*veins+.057*grains+.033*pits+.019*dust+.008*fine+.032*lam
    h+=.067*moss-.105*pores-.048*freckle-.201*split-.075*scar
    l=111. if k==1 else (109. if k==2 else (89. if k==3 else (94. if k==4 else (101. if k==5 else 58.))))
    l+=10.*mass+9.*cloud+7.*sediment+6.*veins+8.6*grains+7.4*pits+6.7*dust+4.1*fine+3.7*lam+9.*rim-9.*sheltered
    l-=(26.*pores+10.*freckle+19*mineral+43*split+14*scar+15*tide)
    stain=runoff*2.+4.*cloud+3.1*veins
    l=max(23.,l)
    r=lerp(l*1.047+stain,.39*l+9.*grains,moss)
    g=lerp(l*1.007+.6*stain,.51*l+10.*grains,moss)
    b=lerp(l*.942-.55*stain,.30*l+6.*grains,moss)
    rough=sat(.687+.043*grains+.057*lam+.044*pits+.06*pores-.098*rim+.085*moss-.102*tide+.047*split)
    occ=sat(ao*(1.-.33*pores-.47*split-.14*scar-.10*freckle))
    return r,g,b,h,rough,0.,occ,0.,0.,0.,1.,0.,0.
@njit
def bronze(x,y,z,ao,w,u,v,seed,k):
    # Dark oxidised channel, cast gold raised work, chisel beat and inlaid rose-vine.
    a=val(x*.039+54,y*.039,z*.039)
    b=val(x*.18,y*.18,z*.18)
    c=val(x*.58,y*.58,z*.58)
    d=val(x*1.76,y*1.76,z*1.76)
    e=val(x*5.22,y*5.22,z*5.22)
    f=val(x*11.7,y*11.7,z*11.7)
    streak=val(x*.81,y*.91,z*.085)
    pits=sm(.64,.94,d+.23*b+.28*e)
    flute=0.;cut=0.;engrave=0.
    if k==24:
        angle=atan2(z-432.,x)
        radius=sqrt((z-432.)**2+x*x)-164.
        t=angle*164.
        # Hand-scribed honeysuckle and calibrated half-degree fine marks across both faces.
        dent=abs(radius-1.28*sin(t*.617))
        band=1.-sm(.06,.22,dent)
        cusp=(1.-sm(.04,.26,abs(abs(radius)-2.43)))
        leaf=1.-sm(.08,.25,abs(abs(radius)-(1.92-.72*cos(t*1.234))))
        diamond=1.-sm(.03,.19,abs(abs(frac(t*.0984)-.5)*10.16+abs(radius-1.2)-1.37))
        ticks=(1.-sm(.031,.127,abs(frac(t*.71)-.5)*1.409))*sm(2.62,3.05,abs(radius))
        engrave=max(ticks,max(diamond*.76,max(cusp,band))) * sm(.53,1.28,abs(y))
        flute=leaf*.88*(1.-engrave)
    if k==21:
        engrave=.32*sm(.48,.7,cos(z*1.18))*sm(.45,.98,streak)
    if k==26:
        rows=frac(u*8.)
        mark=abs(abs(rows-.5)*2.+abs(v-.51)*2.9-.69)
        engrave=.88*(1.-sm(.014,.053,mark))
        flute=.71*(1.-sm(.03,.081,abs(abs(rows-.5)*2.+abs(v-.51)*2.9-.54)))
    pore=sm(.29,.91,.37*a+.63*b+.49*c+.26*d+.29*streak+1.01*(1.-ao)+.25*(1.-w))
    base=sat(.44+.18*a+.091*streak+.10*b+.08*c+.06*e+.39*(w-.43)-.22*pits)
    strength=.96 if k==24 else (1.08 if k in (22,25) else (.86 if k==26 else .77))
    if k==21:strength=.39+.63*sm(.43,.89,w)
    l=strength*(.62+base*.92)*(1.-.46*engrave+.262*flute-.24*pits)
    red=lerp((152.+18.*base)*l,44.+11.*c,pore*.82)
    green=lerp((99.+37.*base)*l,76.+16.*c,pore*.82)
    blue=lerp((47.+28.*base)*l,64.+13.*c,pore*.82)
    height=.038*b+.022*c+.011*d+.007*e+.004*f-.07*pits-.068*engrave+.036*flute+.024*pore
    rough=min(.89,max(.222,.452-.13*w+.27*pore+.108*engrave+.105*pits+.05*d+.042*streak))
    metal=sat(.93-.63*pore-.28*pits-.16*engrave-(.18 if k==21 else 0.))
    return red,green,blue,height,rough,metal,sat(ao*(1.-.31*pits-.31*engrave)),0.,0.,0.,1.,0.,0.

@njit
def pendant(x,y,z,ao,w,u,v,seed,k):
    if k==40:
        # Green-blue cast glass. Frosted edges, suspension bubbles and a deep luminous inclusion.
        a=val(.24*x+1,.24*y,z*.047)
        b=val(.58*x,.58*y,z*.156)
        c=val(x*1.53,y*1.53,z*.29)
        d=val(x*4.,y*4.,z*4.)
        tip=sm(194.,246.,z)*(1.-sm(286.,316.,z))
        cloud=sm(.015,.98,.49*a+.48*b+.3*c)
        facet=sm(.76,.94,w)
        vein=1.-sm(.004,.055,abs(.47*b+.38*a+.25*c+.065*d))
        spark=sm(.801,.95,d+.22*b)
        pulse=exp(-((z-254.)/12.)**2)
        value=.21+.46*tip+.14*a+.125*b+.09*c+.07*d+.26*cloud+.23*vein+.16*facet+.38*spark+.28*pulse
        rough=.112+.17*cloud+.072*facet+.016*b+.042*vein
        h=.0018*c+.001*d+.006*vein-.0034*spark
        em=max(.024,.31*tip+.46*pulse+.4*cloud+.68*vein*tip+.36*spark)
        return 14.+28.*value,52.+91.*value,50.+88.*value,h,rough,0.,.72+.28*ao,em*43.,em*163.,em*146.,1.,sat(.66-.27*cloud-.2*vein-.25*facet),sat(.84*v+.12)
    # Draped black silk. Frayed hem and a broken thin bronze border. Alpha follows the woven warp.
    q=val(x*.19,y*.19,z*.06);p=val(u*11.,seed*12.,v*12.)
    heave=val(41*u,v*6.2,seed*35);fleck=val(x*4.,y*3.,z*4.)
    end=sat((v-.37)/.63)
    border=.028+.026*(p+.69*heave)+.046*end
    tear=abs(u-.48-.07*sin(seed*17.+v*8.)-.017*q)
    slits=sm(.33,.83,heave*.87+p*.21+.23*q)*sm(.46,.81,v)
    warp=sin(u*2.*pi*74);weft=sin(v*2.*pi*474)
    fuzz=(.012*heave+.009*fleck+.008*warp)
    opacity=sm(border-.007,border+.004,min(u,1.-u)+fuzz)
    opacity*=sm(-.012,.012,.986-.093*p-.123*heave-v+.008*fleck)
    opacity*=sm(-.008,.009,tear-.112*sm(.59,.98,v)+fuzz)
    opacity*=1.-sm(.33,.68,slits+.15*fleck)
    hole=sm(.71,.95,.67*q+.44*p+.2*fleck)*sm(.13,.66,v)
    opacity*=1.-hole
    thread=sat(.79+.09*warp+.081*weft+.05*fleck+.09*heave)
    hem=(1.-sm(.003,.014,abs(abs(u-.5)-.394)))*(.68+.29*cos(v*734))*sat(1.-.7*end+.29*p)
    l=26.+5.6*p+3.*q+5.*heave+3.8*fleck+3.7*warp+2.9*weft
    h=.006*warp+.005*weft+.009*fleck+.017*hem+.017*p
    return l+76*hem,l*.97+56*hem,l*1.01+30*hem,h,.73+.08*q-.25*hem,hem*.75,ao*.98,0.,0.,0.,sat(opacity*thread),0.,.015
weather=Path(__file__).with_name('weather_fields.py')
exec(compile(weather.read_text(encoding='utf8'),str(weather),'exec'))
@njit
def pixel(t):return max(0,min(255,int(t+.5)))
@njit(parallel=True)
def shade(pos,field,idx,start,end,bc,orm,hh,ex,patina):
    for j in prange(pos.shape[0]):
        for i in range(S):
            k=idx[j,i]
            if k==0:continue
            x,y,z=pos[j,i]
            u,v,w,ao,seed,up,loss=field[j,i]
            if k<40:
                if k<10:
                    orig=lime(x,y,z,ao,w,u,v,seed,k)
                    aged=mineral_weather(x,y,z,u,v,w,ao,seed,k,up,loss,orig)
                else:
                    orig=bronze(x,y,z,ao,w,u,v,seed,k)
                    aged=metal_weather(x,y,z,u,v,w,ao,seed,k,up,loss,orig)
                r,g,b,h,rough,metal,a,er,eg,eb,o,t,th,crust,damp,worn=aged
                patina[j,i,0]=pixel(worn*255);patina[j,i,1]=pixel(damp*255);patina[j,i,2]=pixel(crust*255)
            else:
                r,g,b,h,rough,metal,a,er,eg,eb,o,t,th=pendant(x,y,z,ao,w,u,v,seed,k)
            bc[j,i,0]=pixel(b);bc[j,i,1]=pixel(g);bc[j,i,2]=pixel(r)
            orm[j,i,0]=pixel(metal*255);orm[j,i,1]=pixel(rough*255);orm[j,i,2]=pixel(a*255)
            hh[j,i]=h
            if k>=40:
                ex[j,i,0]=pixel(eb);ex[j,i,1]=pixel(eg);ex[j,i,2]=pixel(er)
                ex[j,i,3]=pixel(255*o);ex[j,i,4]=pixel(255*t);ex[j,i,5]=pixel(255*th)
def bake(sheet):
    folder=out/sheet;folder.mkdir(parents=True,exist_ok=True)
    print('Baking',sheet,flush=True)
    is_relic=sheet=='Relic'
    base=np.zeros((S,S,3),'u1');orm=np.zeros_like(base);orm[:]=[0,168,255]
    height=np.full((S,S),32768,'uint16')
    normals=np.zeros_like(base);normals[:]=[255,128,128]
    extra=np.zeros((S,S,6),'u1') if is_relic else None
    span={'Shaft':1.26,'Plinth':1.26,'Bronze':.45,'Relic':.205}[sheet]
    aging=np.zeros_like(base)
    panels=[]
    for c in info['charts']:
        if c['sheet']!=sheet:continue
        dims=(c['nv'],c['nu'])
        sel=slice(c['p'],c['p']+c['n'])
        channels=np.column_stack((P[sel],UV[sel],AO[sel],nz[sel],skin_loss[sel])).reshape(*dims,9)
        panels.append((c,channels))
    active=0
    for start in range(0,S,128):
        end=min(S,start+128);lo=max(0,start-2);hi=min(S,end+2)
        shp=(hi-lo,S)
        pos=np.zeros((*shp,3),'f');field=np.zeros((*shp,7),'f');kind=np.zeros(shp,np.int16)
        for c,rect in panels:
            x,y,w,h=c['x'],c['y'],c['width'],c['height']
            y1=max(lo,y-pad);y2=min(hi,y+h+pad)
            if y1>=y2:continue
            cols=np.clip((np.arange(x-pad,x+w+pad,dtype='f')-x+.5)/w,0.,1.)
            rows=np.clip((np.arange(y1,y2,dtype='f')-y+.5)/h,0.,1.)
            s,t=(rows,1-cols) if c['rotate'] else (cols,rows)
            si=np.interp(s,rect[0,:,3],np.arange(c['nu']));ti=np.interp(t,rect[:,0,4],np.arange(c['nv']))
            i=np.minimum(si.astype('i'),c['nu']-2);j=np.minimum(ti.astype('i'),c['nv']-2)
            a=(si-i).astype('f')[:,None];b=(ti-j).astype('f')[:,None,None]
            # Linear interpolation in both parameters, including clamped chart gutters.
            u=rect[:,i]*(1-a)+rect[:,i+1]*a
            g=u[j]*(1.-b)+u[j+1]*b
            if c['rotate']:g=g.transpose(1,0,2)
            sl=np.s_[y1-lo:y2-lo,x-pad:x+w+pad]
            pos[sl]=g[:,:,:3]
            field[sl][:,:,:4]=g[:,:,3:7]
            field[sl][:,:,5:7]=g[:,:,7:]
            field[sl][:,:,4]=c['seed']
            kind[sl]=c['k']
        bc=np.zeros((*shp,3),'u1')
        packed=np.zeros_like(bc);packed[:]=[0,170,255]
        hfield=np.zeros(shp,'f')
        ex=np.zeros((*shp,6),'u1') if is_relic else np.zeros((1,1,6),'u1')
        patina=np.zeros_like(bc)
        shade(pos,field,kind,start,end,bc,packed,hfield,ex,patina)
        dy,dx=np.gradient(hfield)
        # Account for rectangular UV scaling per axis, use metric slopes instead of a global gain.
        dr=1.12 if sheet!='Relic' else .84
        sx=np.maximum(.042,np.linalg.norm(np.gradient(pos,axis=1),axis=2))
        sy=np.maximum(.042,np.linalg.norm(np.gradient(pos,axis=0),axis=2))
        tx=np.clip(-dx*dr/sx,-1.22,1.22)
        ty=np.clip(dy*dr/sy,-1.22,1.22)
        inv=127.5/np.sqrt(1.+tx*tx+ty*ty)
        nn=np.stack([inv,ty*inv,tx*inv],axis=2)+128.
        sl=slice(start-lo,end-lo);dest=slice(start,end)
        normals[dest]=np.uint8(np.clip(nn[sl],0,255))
        height[dest]=np.uint16(np.clip((.5+hfield[sl]/span)*65535.,0,65535))
        base[dest]=bc[sl];orm[dest]=packed[sl];aging[dest]=patina[sl]
        if is_relic:extra[dest]=ex[sl]
        active+=np.count_nonzero(kind[sl])
    def save(s,a):
        f=folder/('T_HC_'+sheet+'_'+s+'.png')
        if not cv2.imwrite(str(f),a,[cv2.IMWRITE_PNG_COMPRESSION,2]):raise RuntimeError(f)
    save('BaseColor',base);save('Height16',height);save('NormalGL',normals)
    normals[:,:,1]=255-normals[:,:,1];save('NormalDX',normals)
    save('ORM',orm);save('AO',orm[:,:,2]);save('Roughness',orm[:,:,1]);save('Metallic',orm[:,:,0])
    if not is_relic:save('WeatherMask',aging)
    if is_relic:
        save('Emissive',extra[:,:,:3]);save('Opacity',extra[:,:,3]);save('Transmission',extra[:,:,4]);save('Thickness',extra[:,:,5])
    print('Baked',sheet,'range_cm',span,'allocated texels incl. dilation',active,flush=True)
for s in info['sheets']:bake(s)
