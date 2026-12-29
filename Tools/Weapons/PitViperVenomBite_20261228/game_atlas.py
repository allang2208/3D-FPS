"""Bake the authored R5 palette and R4 phase fields into one streaming surface set."""
from pathlib import Path
import numpy as np, json, sys, struct
from math import floor
S=2048
# u/v below are in the original scene axes. Padding prevents colour leakage at distance.
fields={
 'R4 / engraving_left':(0,1152,512,448,(-62,1,32,16),'engraving_left'),
 'R4 / engraving_right':(512,1152,512,448,(-62,1,32,16),'engraving_right'),
 'R4 / broken light':(0,1600,512,448,(-55,5,16,8),'stripe'),
 'R4 / sweep':(512,1600,512,448,(-29,-1,40,16),'paddle'),
 'Micrograin':(1024,1152,1024,896,(6,-93,71,67),'grip')}
def uv(name,p,n,palette):
    x,y,z=p
    if name in fields:
        a,b,w,h,(yl,zl,dy,dz),_=fields[name]
        u=max(0.,min(1.,(y-yl)/dy));v=max(0.,min(1.,(z-zl)/dz))
        return ((a+12+(w-24)*u)/S,(b+12+(h-24)*v)/S)
    i=palette[name];a=i%8*256;b=i//8*192
    # Oriented brushed grain with continuous projection across the long side panels.
    if abs(n[0])>=max(abs(n[1]),abs(n[2])):u,v=(y+180)/276,(z+119)/170
    elif abs(n[1])>abs(n[2]):u,v=(x+24)/48,(z+119)/170
    else:u,v=(y+180)/276,(x+24)/48
    return ((a+10+236*u)/S,(b+10+172*v)/S)
def bake(base):
    import bpy
    palette=json.loads((base/'art.json').read_text())['mats']
    ids={k:i for i,k in enumerate(sorted(palette))}
    grid=np.zeros((S,S,9),np.uint8)
    rng=np.random.default_rng(551)
    def paint(name,a,b,w,h,ao=1,gain=1,r=None,normal=None):
        col,rough,metal=palette[name]
        noise=rng.standard_normal((h,w),dtype=np.float32)
        brush=rng.standard_normal((h,1),dtype=np.float32)
        tex=1+noise*.023+brush*.038
        tile=grid[b:b+h,a:a+w]
        rgb=np.clip((np.array(col)*1.18)*(gain*tex)[...,None],0,1)
        tile[:,:,:3]=np.rint(255*np.where(rgb<.0031308,12.92*rgb,1.055*rgb**(1/2.4)-.055))
        tile[:,:,3]=np.rint(np.clip(ao,0,1)*255)
        tile[:,:,4]=np.rint(np.clip((rough if r is None else r)+brush*.019+noise*.016,.08,1)*255)
        tile[:,:,5]=round(metal*255)
        if normal is None:nx,ny=noise*.008,brush*.013
        else:nx,ny=normal
        ns=np.stack(np.broadcast_arrays(nx,ny,1.),axis=2)
        tile[:,:,6:]=np.rint(127.5+127.5*ns/np.linalg.norm(ns,axis=2,keepdims=True))
    for name,i in ids.items():paint(name,i%8*256,i//8*192,256,192)
    for name,(a,b,w,h,rect,tag) in fields.items():
        U,V=np.meshgrid(np.clip((np.arange(w)-11.5)/(w-24),0,1),np.clip((np.arange(h)-11.5)/(h-24),0,1))
        if tag=='grip':
            Y=6+U*71;Z=-93+V*67
            u=(Y-40+.34*(Z+59))/(1+.34*.224);v=Z-.224*u
            row=np.round((-v-27.8)/1.695)
            dx=(u/2.05+.5*row+.5)%1-.5;dy=(v+27.8+row*1.695)/1.695
            d=(dx**2+(dy*.925)**2)**.5
            relief=np.clip((.49-d)*7,0,1)
            H=(relief*.142+.036*dy)*relief
            ao=.70+.30*relief;rough=.61-.16*relief;gain=.44+.62*relief
            name='Scute 1.0'
        else:
            image=bpy.data.images['R4_'+tag];iw,ih=image.size
            table=np.empty(iw*ih*4,dtype=np.float32)
            image.pixels.foreach_get(table)
            raw=table.reshape(ih,iw,4)
            sample=raw[np.rint(V*(ih-1)).astype(int),np.rint(U*(iw-1)).astype(int)]
            H,ao,rough,gain=sample.transpose(2,0,1)
            H=H*(.13 if tag=='stripe' else .213);gain=gain*4
        dz,dy=np.gradient(H,rect[3]/(h-24),rect[2]/(w-24))
        paint(name,a,b,w,h,ao,gain,rough,(-dy,dz))
    dest=base/'Textures';dest.mkdir(exist_ok=True)
    for i,suffix in enumerate(['BC','ORM','N']):
        with (dest/('T_VB05_'+suffix+'.tga')).open('wb') as f:
            f.write(struct.pack('<BBB5xHHHHBB',0,0,2,0,0,S,S,24,0))
            f.write(grid[:,:,i*3:i*3+3][:,:,::-1].tobytes())
    return ids
