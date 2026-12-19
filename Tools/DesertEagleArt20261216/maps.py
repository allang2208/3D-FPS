import cv2, numpy as np, json
from pathlib import Path
out=Path(__file__).resolve().parents[2]/'Work'/Path(__file__).parent.name
folder=out/'Art'/'Maps'
cv2.setNumThreads(5)
def write(name,data):
    if data.ndim==3:data=data[:,:,::-1]
    assert data.shape[:2]==(4096,4096)
    assert cv2.imwrite(str(folder/name),data[::-1],[cv2.IMWRITE_PNG_COMPRESSION,3])
def one(a):
    raw=np.fromfile(out/(a+'.raw'),dtype='u1').reshape(4096,4096,12)
    mask=raw[:,:,9]
    valid=mask!=0
    print(a,'covered',valid.mean(),flush=True)
    # Propagate the nearest painted surface into padding, leaving no black borders.
    distance,idx=cv2.distanceTransformWithLabels(255-mask,cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
    pad=~valid
    lookup=idx[pad]-1
    def padmap(arr):
        arr[pad]=arr[valid][lookup]
        return arr
    def save(ch,arr):
        print(ch,arr.dtype,int(arr.min()),int(arr.max()),flush=True)
        write('T_ArgentWing_'+a+'_'+ch+'.png',arr)
    ao=raw[::2,::2,8].copy()
    _,near=cv2.distanceTransformWithLabels((ao==0).astype('u1'),cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
    ao=ao[ao>0][near-1]
    ao=cv2.bilateralFilter(ao,7,40,2.5)
    ao=cv2.GaussianBlur(ao,(5,5),.82)
    ao=padmap(cv2.resize(ao,(4096,4096),interpolation=cv2.INTER_CUBIC))
    base=padmap(raw[:,:,:3].copy())
    rough=padmap(raw[:,:,3].copy())
    metal=padmap(raw[:,:,4].copy())
    nrm=padmap(raw[:,:,5:8].copy())
    height=padmap(raw[:,:,10:].copy().view('<u2').reshape(4096,4096))
    save('BaseColor',base)
    save('Roughness',rough)
    save('Metallic',metal)
    save('NormalGL',nrm)
    ndx=nrm.copy();ndx[:,:,1]=255-ndx[:,:,1]
    save('NormalDX',ndx)
    save('AO',ao)
    save('Height16',height)
    save('ORM',np.stack([ao,rough,metal],axis=-1))
    samples=[base,nrm,np.stack([ao,rough,metal],axis=-1),cv2.cvtColor(ao,cv2.COLOR_GRAY2RGB)]
    inspection=np.hstack([cv2.resize(m,(500,500),interpolation=cv2.INTER_AREA) for m in samples])
    cv2.imwrite(str(out/'Review'/('Maps_'+a+'.png')),inspection[::-1,:,::-1])
for a in 'AB':one(a)
