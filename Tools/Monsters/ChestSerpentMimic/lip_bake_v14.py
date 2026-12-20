import numpy as np,cv2
from pathlib import Path
from PIL import Image
from make_chest_serpent_textures import TEX_DIR
root=TEX_DIR.parent
out=root/'V14_20261219'
triangles=np.load(out/'cheek_uv.npy')
for kind in ('BC','ORM'):
    name='T_ChestSerpent_Chest_'+kind+'.png'
    data=np.array(Image.open(root/'V5_20261219/Textures'/name).convert('RGB'))
    h,w=data.shape[:2]
    mask=np.zeros((h,w),np.uint8)
    for tri in sorted(triangles,key=lambda t:t[:,2].mean()):
        xy=tri[:,:2]*[w,-h]+[0,h]
        cv2.fillConvexPoly(mask,np.rint(xy).astype('int32'),int(255*tri[:,2].mean()),cv2.LINE_AA)
    mask=cv2.GaussianBlur(cv2.dilate(mask,np.ones((5,5),np.uint8)),(0,0),2.7)
    ids=mask>0
    strength=mask[ids,None].astype('f')/255
    src=data[ids].astype('f')
    if kind=='BC':
        # Compress the pre-lit edge of the gum while preserving pores and colour variation.
        target=np.array([94,39,36])+.31*(src-[121,68,60])
        target[:,0]=np.minimum(118,target[:,0])
        target[:,1:]=np.minimum(target[:,1:],53)
    else:
        target=np.stack((src[:,0],np.maximum(src[:,1],182),np.zeros(len(src))),axis=-1)
    data[ids]=np.clip(src+strength*(target-src),0,255).astype('uint8')
    Image.fromarray(data).save(out/'Textures'/name)
