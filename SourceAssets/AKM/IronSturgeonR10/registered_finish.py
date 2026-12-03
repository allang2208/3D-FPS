"""Bake the R10 plate and its continuous handoff into free space in the existing atlas."""
import argparse
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image

from finish_layout import CROWN, JOIN, NOSE, SIDE


WIDTH, HEIGHT = 4096, 2048
HERE = Path(__file__).resolve().parent
CONCEPT = HERE.parent / 'Concepts/IronSturgeon/AKM_IronSturgeon_RedRidge_R10_UniformExterior.png'
ROLES = ('BaseColor', 'ORM', 'NormalGL', 'Coat', 'Height16')


def ease(a, b, value):
    f = np.clip((value-a)/(b-a), 0., 1.)
    return f*f*(3-2*f)


def box(rect):
    u0,u1,v0,v1 = rect
    # Paint past the UV chart so trilinear filtering cannot pick up unused art.
    x0,x1 = int(u0*WIDTH)-10,int(u1*WIDTH)+11
    y0,y1 = int((1-v1)*HEIGHT)-10,int((1-v0)*HEIGHT)+11
    gy,gx = np.mgrid[y0:y1,x0:x1].astype('float32')
    s = np.clip(((gx+.5)/WIDTH-u0)/(u1-u0),0,1)
    t = np.clip((1-(gy+.5)/HEIGHT-v0)/(v1-v0),0,1)
    return (x0,y0,x1,y1),s,t


def sample(arr, x, y):
    return cv.remap(arr,x.astype('float32'),y.astype('float32'),cv.INTER_LINEAR,
                    borderMode=cv.BORDER_REPLICATE)


def stack(*channels):
    return np.stack(np.broadcast_arrays(*channels),axis=2)


def rgb8(array):
    return np.rint(np.clip(array,0,255)).astype('uint8')


def flats(s,t,color,height,rough,metal,coat,coat_rough):
    # Blender/UE import use the same tangents; positive green is increasing V.
    dy,dx=np.gradient(height)
    nx,ny=-dx*13.,dy*7.
    length=np.sqrt(1+nx*nx+ny*ny)
    return dict(BaseColor=rgb8(color),ORM=rgb8(255*stack(.99-.12*np.maximum(0,-height),rough,metal)),
                NormalGL=rgb8(127.5*(stack(nx/length,ny/length,1/length)+1)),
                Coat=rgb8(255*stack(coat,coat_rough,.5+height)),
                Height16=np.rint(65535*np.clip(.5+height,0,1)).astype('uint16'))


def side_art(plate,s,t):
    y=NOSE+(JOIN-NOSE)*s
    joint_y=-.361+.046*t
    joint_x=436+106*t
    x=np.where(y<joint_y,42+(joint_x-42)*(y-NOSE)/(joint_y-NOSE),
               joint_x+(1270-joint_x)*(y-joint_y)/(JOIN-joint_y))
    py=307-135*t
    paint=sample(plate,x,py).astype('float32')
    red,green,blue=paint.transpose(2,0,1)
    value=.24*red+.57*green+.19*blue
    fine=value-cv.GaussianBlur(value,(0,0),2)
    tooth=np.random.default_rng(6851).normal(0,1,s.shape).astype('float32')
    cap=1-ease(-.0006,.0006,y-joint_y)
    # The red channel is a narrow enamel insert in the lower graphite face.
    groove=1-ease(.025,.040,np.abs(t-.470))
    thread=1-ease(.006,.012,np.abs(t-.470))
    raised=ease(12,34,red-np.maximum(green,blue))
    copper=raised*ease(.25,.49,green/(red+1))*ease(65,135,red)
    carbon=(1-cap)*(1-raised)
    garnet=raised*(1-copper)
    neutral=np.clip(23+.74*value+.18*fine,23,120)
    graphite=stack(48+.33*value,48+.32*value,50+.31*value)+tooth[:,:,None]*1.25
    graphite*=1-.59*groove[:,:,None]
    graphite=graphite*(1-thread[:,:,None])+np.asarray([112,12,26])*thread[:,:,None]
    red_tone=stack(42+.72*red,7+.44*green,15+.47*blue)
    metal_tone=stack(80+.55*red,32+.64*green,12+.62*blue)
    dye=(stack(neutral,neutral*.985,neutral*1.005)*(1-raised[:,:,None])
         +red_tone*garnet[:,:,None]+metal_tone*copper[:,:,None])
    color=graphite*cap[:,:,None]+dye*(1-cap[:,:,None])
    fold=np.clip((red-cv.GaussianBlur(red,(0,0),5))/185,-.38,.38)
    height=cap*(-.080*groove+.040*thread+.0016*tooth)
    height+=(1-cap)*(carbon*.064*np.tanh(fine/16)+garnet*(.012+.11*fold)+.050*copper)
    rough=cap*(.385+.009*tooth-.15*thread)+(1-cap)*(.395*carbon+.24*garnet+.32*copper)
    metal=cap*(.55-.19*thread)+(1-cap)*(.15*carbon+.40*garnet+.77*copper)
    coat=cap*(.16+.43*thread)+(1-cap)*(.24*carbon+.68*garnet+.24*copper)
    cr=cap*.25+(1-cap)*(.25*carbon+.14*garnet+.21*copper)
    return flats(s,t,color,height,rough,metal,coat,cr)


def crown_art(plate,s,t):
    # A graphite crown picks up the diagonal weave as the top turns into the rear skin.
    physical=NOSE+(JOIN-NOSE)*s
    grain=sample(plate,555+np.mod(1100*s,196),180+60*t).astype('float32').mean(axis=2)
    wave=np.sin(3.15*t*140.+s*910)*np.sin(12.5*t+s*330)
    grain=np.clip(grain-cv.GaussianBlur(grain,(0,0),3),-18,18)
    mix=ease(-.294,-.144,physical)
    body=(63+grain*.19)*(1-mix)+(40+grain*.18+wave*6)*mix
    bevel=ease(.387,.435,np.abs(t-.5))
    value=body+bevel*9
    rough=.385+.022*mix-.045*bevel
    return flats(s,t,stack(value,value*.992,value*1.022),wave*.025*mix+grain*.00022,
                 rough,.57-.38*mix+.13*bevel,.17+.06*mix,.25)


def old_uv(s,t,side):
    y=NOSE+(JOIN-NOSE)*s
    px=39+(y+.515)*2092/.665
    if side:
        # Undo the original rear artwork projection in the overlap region.
        ease_z=np.interp(px,[1020,1270,1700],[.0055,.0030,.0013]).astype('float32')
        top=np.interp(px,[1006,1170,1362,1710],[266,261,259,260])
        bottom=np.interp(px,[960,1210,1595],[488,490,490])
        z=-.001029876+.085582332*t
        py=(.169+ease_z+ease_z*.46*top/(bottom-top)-z)/(.00035+ease_z*.46/(bottom-top))
        v=1-(py-240.)/1086.
    else:
        v=.5+.5*(.409+(t-.5)*.063515*2.56)
    return px/2172.*WIDTH-.5,(1-v)*HEIGHT-.5


def bake(old,dest,concept):
    dest.mkdir(parents=True,exist_ok=True)
    plate=np.asarray(Image.open(concept).convert('RGB'))
    charts=[]
    for rect,baker in ((SIDE,side_art),(CROWN,crown_art)):
        bounds,s,t=box(rect)
        finish=baker(plate,s,t)
        ox,oy=old_uv(s,t,rect==SIDE)
        # The panel interface follows a long oblique line; it has no vertical paint break.
        blend=ease(.74+.065*t,.972+.019*t,s).astype('float32')
        charts.append((bounds,finish,ox,oy,blend))
    for role in ROLES:
        source=np.array(Image.open(old/('RR_'+role+'.png')))
        output=source.copy()
        for (x0,y0,x1,y1),finish,ox,oy,blend in charts:
            old_color=sample(source,ox,oy)
            alpha=blend[:,:,None] if source.ndim==3 else blend
            new=finish[role]
            layers=old_color.shape[2] if old_color.ndim==3 else 1
            if layers==4 and new.shape[2]==3:
                new=np.dstack((new,np.full(new.shape[:2],255,dtype='uint8')))
            combined=new*(1-alpha)+old_color*alpha
            output[y0:y1,x0:x1]=np.rint(combined).astype(source.dtype)
        Image.fromarray(output).save(dest/('RR_'+role+'.png'),compress_level=3)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('old',type=Path)
    p.add_argument('dest',type=Path)
    p.add_argument('--concept',type=Path,default=CONCEPT)
    args=p.parse_args()
    bake(args.old,args.dest,args.concept)
