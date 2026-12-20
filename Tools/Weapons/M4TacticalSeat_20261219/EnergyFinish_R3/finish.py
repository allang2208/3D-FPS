"""Synthesize texture fields in the 3D surface basis, then transfer to the three 4K UV layouts.
Texture rows are in positive V until serialization. Micro relief is in mm.
"""
import sys,cv2,numpy as np,time,gc
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
dest,tmp=map(lambda p:Path(p).resolve(),sys.argv[1:3])
N=4096
cv2.setNumThreads(4)
# linear base, metallic, roughness, height amplitude
palette=np.array([
[0,0,0,0,.5,0],
[.425,.463,.498,.978,.362,.0019],
[.590,.621,.660,1,.253,.0011],
[.143,.172,.205,.974,.398,.0016],
[.027,.036,.047,.950,.461,.0020],
[.052,.064,.080,.975,.39,.0018],
[.125,.136,.152,1,.326,.0016],
[.668,.275,.112,.977,.298,.0018],
[.142,.043,.012,1,.410,.0017],
[.008,.009,.012,0,.643,.0038],
[.003,.004,.006,0,.80,.0021],
[.47,.47,.46,0,.5,.0016]
],dtype='f')
def noise(x,y,seed):
    i=np.floor(x);j=np.floor(y)
    a=x-i;b=y-j
    a=a*a*(3.-2.*a);b=b*b*(3.-2.*b)
    ix=i.astype('i');iy=j.astype('i')
    return (field[(iy+seed)%512,ix%512]*(1-a)+field[(iy+seed)%512,(ix+1)%512]*a)*(1-b)+(field[(iy+1+seed)%512,ix%512]*(1-a)+field[(iy+1+seed)%512,(ix+1)%512]*a)*b
def clip(v):return np.clip(v,0.,1.)
def srgb(a):return np.where(a<=.0031308,a*12.92,1.055*np.maximum(a,0.)**(1./2.4)-.055)
def u8(x):return (clip(x)*255.+.5).astype('uint8')
font=ImageFont.truetype('bahnschrift.ttf',144)
def textmask(word,spacing=14):
    chars=[]
    for ch in word:
        bbox=font.getbbox(ch);chars.append((ch,bbox[2]-bbox[0],bbox[0]))
    w=sum(i[1] for i in chars)+(len(chars)-1)*spacing
    plate=Image.new('L',(w+10,210))
    pen=ImageDraw.Draw(plate);x=5
    for ch,c,l in chars:
        pen.text((x-l,0),ch,font=font,fill=255,stroke_width=2,stroke_fill=255);x+=c+spacing
    m=np.array(plate.crop(plate.getbbox()),dtype='f')/255
    return cv2.GaussianBlur(m,(7,7),1.8)
def stencil():
    # A clipped-corner companion to the BL-01 engraving.
    mat=np.zeros((148,560),'f')
    def path(x,points,val=1):
        cv2.fillPoly(mat,[np.array([[x+a,146-b] for a,b in points],'i')],val)
    path(0,[(0,0),(96,0),(96,26),(28,26),(28,61),(85,61),(85,85),(28,85),(28,119),(96,119),(96,145),(0,145)])
    path(119,[(0,0),(0,104),(34,145),(105,145),(105,0),(76,0),(76,48),(29,48),(29,0)])
    path(119,[(29,73),(76,73),(76,118),(47,118),(29,96)],0)
    path(250,[(0,60),(73,60),(73,85),(0,85)])
    for i in [0,1]:
        P=[(0,20),(20,0),(46,0),(46,26),(35,26),(29,32),(29,113),(35,119),(46,119),(46,145),(20,145),(0,125)]
        path(347,[(104-x,y) if i else (x,y) for x,y in P])
    path(468,[(0,38),(0,145),(26,145),(26,63),(60,63),(60,113),(87,113),(87,0),(60,0),(60,38)])
    return cv2.GaussianBlur(mat,(7,7),1.39)
masks={w:textmask(w) for w in ['ENERGY','M4A1','ACCELERATOR','03','02','01','10','20','30','40','50','60','70','80','90','A','S','E']}
masks['EA-04']=stencil()
def markings(key,x,y,z,nx,ny,nz,m):
    result=np.zeros_like(z)
    side=np.abs(nx)>.90
    def print_at(mask,word,u,v,w,h,alpha=1):
        rx=(y-u)*np.sign(x)/w+.5;ry=.5-(z-v)/h
        pick=mask&side&(rx>=0)&(rx<1)&(ry>=0)&(ry<1)
        if not pick.any():return
        glyph=masks[word];gh,gw=glyph.shape
        result[pick]=glyph[(ry[pick]*gh).astype('i'),(rx[pick]*gw).astype('i')]*alpha
    if key=='Receiver':
        silver=(m==1)
        cell=silver&(np.abs(x)>17.63)&(np.abs(x)<18.02)&(y>100)&(z<32)
        print_at(cell,'EA-04',120.66,23.73,25.6,6.13,.96)
        print_at(cell,'ENERGY',120.66,16.25,25.23,2.52,.73)
        print_at(silver,'M4A1',48,38.14,16.65,3.8,.79)
        print_at(silver,'S',20.8,46.17,2.06,2.91,.89)
        print_at(silver,'A',33.8,34.22,2.47,2.91,.89)
        print_at(silver,'E',9.61,40.06,2.14,2.91,.89)
        select=cell&(np.abs(z-19.16)<.2)&(np.abs(y-120.66)<12.62)
        result[select]=.69
        # Laser scribe following the panel perimeter.
        ink=silver&(np.abs(x)>18.24)&(np.abs(x)<18.49)&(np.abs(z-45.49)<4.1)
        result[ink&(y>96)&(y<108)&(abs(z-44.48)<.275)]=.65
    elif key=='Guard':
        # Identification on the left cooling cartridge and twin front marks.
        print_at((m==3)&(x<0),'ACCELERATOR',280.7,71.86,37.24,3.28,.95)
        for i,w in enumerate(['01','02','03']):
            print_at((m==1)&(np.abs(x)>19.2),w,221.9+i*12.9,63.05,3.53,1.73,.74)
        # fine turned lines are part of the copper finish
    else:
        for u,tag in zip((369.42,397.75,424.31),('01','02','03')):
            print_at((m==3)&(np.abs(x)>26.),tag,u,80.96,3.39,1.82,.96)
    return result
def fill(key):
    surf=np.load(tmp/(key+'_surf.npy'),mmap_mode='r');ao=np.load(tmp/(key+'_ao.npy'))
    folder=dest/'Textures_4K'/key;folder.mkdir(exist_ok=True,parents=True)
    base=np.zeros((N,N,3),'uint8');orm=np.zeros_like(base);height=np.zeros((N,N),'f')
    rng=np.random.default_rng(201912+len(key))
    # Evaluate a narrow strip at a time. The grain is locked to the real part, not to the atlas.
    for start in range(0,N,96):
        sl=slice(start,min(start+96,N))
        data=surf[sl]
        x,y,z,nx,ny,nz,mt,part=np.moveaxis(data,2,0)
        m=mt.astype('i')
        metal=palette[m,3]
        rgb=palette[m,:3]
        rough=palette[m,4]
        # Tone break over a rounded edge. Broad flats remain even.
        edge=np.minimum(1.,np.maximum(0.,(1.-np.maximum(np.maximum(abs(nx),abs(ny)),abs(nz)))*5.))
        edge*=np.where((m==7)|(m==2),.19,.79)
        # The copper conductor is turned across the axial direction.
        u=y+.37*x*(abs(ny)>.86)
        v=np.where((abs(nz)>.75)|(abs(ny)>.88),x+.2*z,z)
        turned=(m==7)&(abs(nx)<1.01)&(abs(ny)<.94)
        a=np.where(turned,v,u);b=np.where(turned,u,v)
        brush=noise(a*.255+part*.43,b*8.24,19)
        brushed=noise(a*.082,b*3.62+part*.391,72)
        mottled=noise(u*.18,v*.19,203)
        tooth=noise(a*2.38,b*1.21,146)
        fine=rng.standard_normal(x.shape,dtype='f')
        wear=clip((np.abs(noise(a*.068,b*7.34,271))-1.87)*.93)*clip(.63*tooth+.66)
        swarf=clip((noise(a*.22+b*.16,b*11.52-a*.22,353)-2.19)*.57)
        milling=np.where(turned,np.sin(y*18.1)*.4+np.sin(y*7.2)*.30,0.)
        # A separate engraved layer changes value, gloss and height together.
        logo=markings(key,x,y,z,nx,ny,nz,m)
        edge=clip(edge*(.70+.12*mottled+.19*brush))
        cavity=clip(1.-ao[sl])
        tone=1.+(.018*brush+.014*fine+.019*brushed+.014*mottled+.007*tooth+.024*milling)+.087*edge+.095*wear+.151*swarf
        rgb*=tone[:,:,None]
        rgb+=((.032*edge+.053*wear+.045*swarf)*metal)[:,:,None]
        rgb*=1.-(.08*cavity)[:,:,None]
        rough=rough+.022*brush+.015*brushed+.022*fine+.018*mottled-.046*edge+.051*cavity-.056*wear+.04*swarf+.02*milling
        r=np.where(m==1,.036,.59)
        logo=np.minimum(logo,1.)
        rgb=rgb*(1-logo[:,:,None])+r[:,:,None]*logo[:,:,None]
        rough=rough*(1.-logo)+.505*logo
        metal=metal*(1.-.43*logo)
        height[sl]=(brush*.59+fine*.53+tooth*.21+brushed*.28+milling*.6)*palette[m,5]-.0034*wear-.0055*swarf-.024*logo
        base[sl]=u8(srgb(rgb))
        orm[sl,:,0]=u8(ao[sl]);orm[sl,:,1]=u8(np.clip(rough,.155,.873));orm[sl,:,2]=u8(metal)
    # Dilation uses the nearest covered texel across every seam, also on smooth islands.
    valid=(surf[:,:,6]>.5)
    dist,labels=cv2.distanceTransformWithLabels((~valid).astype('uint8'),cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
    lookup=np.zeros(int(labels.max())+1,'i');lookup[labels[valid]]=np.flatnonzero(valid).astype('i')
    idx=lookup[labels];del dist,labels,lookup
    def pad(buf):return buf.reshape((-1,)+buf.shape[2:])[idx]
    def write(tag,img):
        name=folder/('T_EA_'+key+'_'+tag+'.png')
        pic=np.flipud(img)
        if pic.ndim==3:pic=pic[:,:,::-1]
        if not cv2.imwrite(str(name),np.ascontiguousarray(pic),[cv2.IMWRITE_PNG_COMPRESSION,2]):raise IOError(name)
    write('BC',pad(base));del base
    orm=pad(orm)
    write('ORM',orm)
    for channel,tag in enumerate(['AO','Roughness','Metallic']):write(tag,orm[:,:,channel])
    del orm
    height=pad(height)
    write('Height16',(clip(.5+height/.08)*65535.+.5).astype('uint16'))
    # Geometric radii are present on the render mesh. Only surface relief belongs in tangent space.
    nrm=np.empty((N,N,3),'uint8')
    for start in range(0,N,128):
        j=np.arange(start,start+128)
        a=np.maximum(0,j-1);b=np.minimum(N-1,j+1)
        p=surf[j,:,:3]
        dx=np.linalg.norm(np.roll(p,-1,axis=1)-np.roll(p,1,axis=1),axis=2)
        dy=np.linalg.norm(surf[b,:,:3]-surf[a,:,:3],axis=2)
        du=(np.roll(height[j],1,axis=1)-np.roll(height[j],-1,axis=1))/np.clip(dx,.122,.58)
        dv=(height[a]-height[b])/np.clip(dy,.122,.58)
        du[dx>.84]=0;dv[dy>.84]=0
        inv=1./np.sqrt(1+du**2+dv**2)
        nrm[j]=u8(np.stack([du*inv,dv*inv,inv],axis=2)*.5+.5)
    nrm=pad(nrm);write('N_GL',nrm)
    nrm[:,:,1]=255-nrm[:,:,1];write('N_DX',nrm)
    print(key,'8 files saved',flush=True)
field=np.random.default_rng(1104).standard_normal((512,512),dtype='f')
for k in sys.argv[3:] or ['Guard','Receiver','Emitter']:
    print('Texture',k,flush=True)
    fill(k);gc.collect()
