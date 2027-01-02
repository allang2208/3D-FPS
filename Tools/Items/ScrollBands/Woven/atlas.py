"""Parchment, twisted yarn, brass and cut edges on one UV atlas, coordinates in bottom-up px."""
from pathlib import Path
import sys
import cv2
import numpy as np

def workspace(folder):
    root = folder.resolve()
    project = Path(__file__).resolve().parents[4]
    for data in (project/'Content', project/'SourceAssets', project/'Tools',
                 Path('F:/FPSGAMEData/ArtProduction/SourceAssets')):
        if root.is_relative_to(data.resolve()):
            raise ValueError('Select an empty, independent work directory')
    return root


out=workspace(Path(sys.argv[1]))/'Textures'
out.mkdir(parents=True,exist_ok=False)
N=2048
rand=np.random.default_rng(242662)
bc=np.zeros((N,N,4),dtype='uint8')
orm=np.zeros_like(bc)
normal=np.zeros((N,N,3),dtype='uint8')

def noise(stride,aspect=1.0):
    rows,cols=x.shape
    small=rand.standard_normal((max(3,round(rows/stride/aspect)),max(3,round(cols/stride)))).astype('f')
    return cv2.resize(small,(cols,rows),interpolation=cv2.INTER_CUBIC)

def saturate(t):
    return np.clip(t,0,1)

def bell(t):
    return np.exp(-t*t)

def ramp(t):
    t=saturate(t)
    return t*t*(3-2*t)

def section(x0,x1,y0=0,y1=N):
    global region,x,y
    region=np.s_[y0:y1,x0:x1]
    y,x=np.mgrid[y0:y1,x0:x1].astype('f')

def material(color,height,ao,rough,metal=0,ink=0,yarn=0):
    bc[region][:,:,:3]=np.clip(color,7,216)
    # Alpha is packed data. A non-zero pedestal avoids transparent-colour dilation on PNG import.
    bc[region][:,:,3]=1+yarn*254
    orm[region]=saturate(np.stack(np.broadcast_arrays(ao,rough,metal,ink),axis=-1))*255
    orm[region][:,:,3]=np.maximum(1,orm[region][:,:,3])
    gy,gx=np.gradient(height)
    mult=127./np.sqrt(1+gx*gx+gy*gy)
    normal[region]=np.stack((128-gx*mult,128-gy*mult,128+mult),axis=-1)

def design():
    # Arc length from the free edge, aligned to the outer surface of the new paper.
    dx=(x-226)/86.4
    dy=(y-1490)/84.
    r=np.hypot(dx,dy)
    theta=np.arctan2(dy,dx)
    def stroke(v,w):
        return ramp((w-abs(v))/.022+.5)
    def segment(x1,y1,x2,y2,w):
        a,b=x2-x1,y2-y1
        t=saturate(((dx-x1)*a+(dy-y1)*b)/(a*a+b*b))
        return stroke(np.hypot(dx-x1-a*t,dy-y1-b*t),w)
    a=(theta+np.pi/12)%(np.pi/6)-np.pi/12
    outer=np.maximum(1.25-r,np.minimum(1.52-r*np.cos(a),.162-abs(r*np.sin(a))))
    gear=ramp(np.minimum(outer,r-1.02)/.021+.5)
    axle=np.hypot(dx,dy-.54)
    compass=np.maximum.reduce([stroke(axle-.179,.077),segment(0,.54,.565,-.634,.089),
              segment(0,.54,-.565,-.634,.089),segment(-.596,-.18,.596,-.18,.041)])
    ring=np.maximum.reduce([stroke(r-1.81,.02),stroke(r-1.69,.03)*(np.cos(theta*36)>.27),
           segment(0,-2.05,0,2.05,.015),segment(-2.05,0,2.05,0,.015)])
    return np.maximum.reduce([gear,compass*ramp((axle-.09)/.025),ring*.76*(r>1.12)])

def paper():
    section(0,1460)
    pulp,cloud,patch= noise(3.8),noise(108),noise(25)
    fibre=noise(1.15,7)*.58+noise(8,.165)*.42
    grain=noise(1.0)
    # Real short fibres of varying orientation, distributed through the sheet.
    lint=np.zeros_like(x)
    for _ in range(28900):
        a,b=rand.integers([0,0],lint.shape[::-1])
        angle=rand.uniform(0,2*np.pi)
        length=rand.uniform(2.4,17)
        cv2.line(lint,(int(a),int(b)),(int(a+length*np.cos(angle)),int(b+length*np.sin(angle))),
                 float(rand.uniform(-1.3,1.8)),1)
    lint=cv2.GaussianBlur(lint,(3,3),.52)
    # Processed collagen, flaked sizing, smoky edge deposits and a few foxing spots.
    day=np.minimum.reduce([x-20,1420-x,y-21,2027-y])
    worn=np.maximum(0,day+3*patch+9*noise(28))
    edge=np.exp(-worn/57)
    deckle=np.exp(-worn/10)
    crease=bell((noise(70,.54)+noise(15)*.16+noise(5)*.042)/.054)*ramp(.44+.37*cloud)
    water=bell((day-48-21*noise(112)-4*noise(17))/3.1)*ramp(.58+.41*noise(73))
    speck=ramp((noise(2.4)+noise(8)*.51+cloud*.19-1.75)*1.86)
    stain=ramp((noise(13)+.6*patch+.45*cloud-1.62)*.76)
    line=bell((y-1047)/94)
    # Muted tanned vellum. Deep mottling is local so the drawing is legible in a small icon.
    wear=.65*edge+.36*deckle+.4*water+.22*speck+.24*stain
    light=7.6*cloud+4.1*patch+4.65*pulp+4.8*grain+4.6*fibre+11*lint+7*crease
    color=np.array([184,148,104],'f') + light[...,None]
    color-=wear[...,None]*np.array([53,70,71],'f')
    color+=np.maximum(0,lint)[...,None]*np.array([2,5,8],'f')
    color=np.minimum(color,204)
    height=.077*grain+.133*pulp+.088*fibre+.184*lint+.42*patch+.86*cloud
    height+=.47*crease-.18*speck-.27*stain-.30*deckle
    ink=design()*saturate(.986-.09*pulp-.10*lint-.25*speck-.11*grain)
    material(color,height,.984-.064*deckle-.055*speck-.195*line,
             .69+.043*patch+.032*pulp+.033*grain+.03*wear,ink=ink)

def cord():
    section(1460,1770)
    # One UV turn around a ply. Counter-twist fine yarns against the geometric lay.
    a=(x-1480)/269
    b=y/N
    fibre=noise(1.4,5)
    grain=noise(1.2)
    phase=2*np.pi*(a*10+b*28+.02*noise(12))
    yarn=np.cos(phase)
    grooves=(.5-.5*yarn)**4
    wisps=np.cos(phase*3+.4*np.cos(phase)+.44*fibre)
    rough=noise(18,2.4)
    tiny=noise(1.15,3)
    selvage=bell((noise(4,5.5)-.98)/.26)*ramp(.73*noise(29))
    # Neutral base is dyed in linear light by one material parameter.
    value=189+12*yarn-37*grooves+8*wisps+6.7*rough+6*fibre+6*grain+15*selvage
    color=np.repeat(value[...,None],3,axis=-1)
    height=.82*yarn-.41*grooves+.18*wisps+.095*tiny+.22*selvage+.10*grain
    material(color,height,.963-.27*grooves+.028*grain,.65+.047*rough-.055*yarn+.04*fibre,yarn=1)

def bead():
    section(1770,N,0,1070)
    grit,polish,age=noise(2),noise(20),noise(71)
    ox=ramp((.24+age*.35+polish*.3+grit*.15))
    hammer=bell((noise(23)+.09*noise(5))/.29)
    color=np.array([177,126,63],'f')+(7.8*grit+6.7*polish+9*hammer)[...,None]
    color+=ox[...,None]*np.array([-99,-53,-19],'f')
    material(color,.24*hammer+.06*grit+.22*polish,.98-.13*ox,
             .29+.22*ox+.041*grit-.048*hammer,.92-.39*ox)

def rim():
    section(1770,N,1070,N)
    d=abs((x-1903)/108)
    paper=6*noise(2)+6.5*noise(26)+8*noise(1,7)
    color=np.array([163,121,72],'f')+(paper-28*d)[...,None]
    material(color,.19*noise(1.5,8),.92-.14*d,.78+.04*noise(8))

paper()
cord()
bead()
rim()
for token,m in [('BC',bc),('ORM',orm),('N',normal)]:
    path=out/f'T_WovenScroll_{token}.png'
    pixels=cv2.cvtColor(m[::-1],cv2.COLOR_RGBA2BGRA if m.shape[2]==4 else cv2.COLOR_RGB2BGR)
    if not cv2.imwrite(str(path),pixels):
        raise OSError(path)
    print(path,flush=True)
