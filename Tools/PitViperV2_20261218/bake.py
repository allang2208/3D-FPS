from surface import *
def write(name,pixels):
    if pixels.ndim==3:
        pixels=cv2.cvtColor(pixels,cv2.COLOR_RGBA2BGRA if pixels.shape[2]==4 else cv2.COLOR_RGB2BGR)
    if not cv2.imwrite(str(out/name),pixels,[cv2.IMWRITE_PNG_COMPRESSION,2]):
        raise IOError(name)
    print('saved',name,flush=True)
def atlas(key,scratches,letters):
    tex,mat,ao=[np.load(job/(key+'_'+x+'.npy'),mmap_mode='r') for x in ('fields','mats','visibility')]
    ao=ao.astype('f')
    h,w=mat.shape[:2]
    base=np.zeros((h,w,3),np.uint8);orm=np.zeros_like(base);height=np.zeros((h,w),'f')
    print('Painting',key,flush=True)
    mask=np.zeros((h,w,4),np.uint8)
    ids=np.zeros(256,np.int32)
    for entry in parts.values():ids[entry['id']+1]=entry['component']
    paint(tex,mat,ao,base,orm,height,mask,grain,scratches,letters,palette,ids)
    outside=(mat[:,:,0]==0).astype('uint8')
    dist,label=cv2.distanceTransformWithLabels(outside,cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
    dest=np.where((outside>0)&(dist<=42))
    lookup=np.flatnonzero(outside==0).astype(np.int32)
    src=np.unravel_index(lookup[label[dest]-1],(h,w))
    del dist,label,lookup
    def bleed(image):
        image[dest]=image[src]
        return image
    prefix='T_PV2_'+key+'_'
    write(prefix+'BaseColor.png',bleed(base))
    write(prefix+'ORM.png',bleed(orm))
    write(prefix+'AO.png',orm[:,:,0])
    write(prefix+'Roughness.png',orm[:,:,1])
    write(prefix+'Metallic.png',orm[:,:,2])
    write(prefix+'WS1.png',bleed(mask))
    height=bleed(height)
    write(prefix+'Height.png',np.clip((height+.125)*262140.,0,65535).astype('uint16'))
    density=layout['groups'][key]['density_px_mm']
    dx=cv2.Scharr(height,cv2.CV_32F,1,0,scale=-density/32)
    dy=cv2.Scharr(height,cv2.CV_32F,0,1,scale=density/32)
    length=127.49/np.sqrt(dx*dx+dy*dy+1.)
    gl=np.stack([128+dx*length,128+dy*length,128+length],2).astype('uint8')
    write(prefix+'NormalGL.png',bleed(gl))
    gl[:,:,1]=255-gl[:,:,1]
    write(prefix+'NormalDX.png',gl)
if __name__=='__main__':
    scratches=make_scratches();text=stamp()
    for key in (sys.argv[1:] or layout['groups']):atlas(key,scratches,text)
