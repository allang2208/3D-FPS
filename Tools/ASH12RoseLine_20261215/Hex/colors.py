from pathlib import Path
import numpy as np,cv2,json
base='F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ASH12RoseLine_20261215/R3/Textures/C_Medallion/T_RL_C_Medallion_'
work=Path(__file__).resolve().parents[3]/'Work/ASH12RoseLine_Hex_20261216'
rgb=cv2.imread(base+'BaseColor.png')[:,:,::-1]
orm=cv2.imread(base+'ORM.png')[:,:,::-1]
palette=json.load(open(work.parent/'ASH12RoseLine_20261215_R3/palette.json'))
values={}
for label in ['petal','rose','blush','pearl','rosemetal','copper','steel','graphite','rim','gun','silver','body','black','wine','roselight','magenta','satin']:
 if label not in palette:continue
 col,metal,rough=palette[label]
 c=np.frombuffer(bytes.fromhex(col),np.uint8)
 u=cv2.inRange(np.ascontiguousarray(rgb),np.maximum(0,c.astype(float)-22),np.minimum(255,c.astype(float)+22))
 u[(orm[:,:,0]<84)|(abs(orm[:,:,2].astype(float)-metal*255)>46)]=0
 u[0]=u[-1]=0;u[:,0]=u[:,-1]=0
 d=cv2.distanceTransform(u,cv2.DIST_L2,5)
 m,yx=cv2.minMaxLoc(d)[1::2];x,y=yx
 if m<1:continue
 print(label,int(m),x,y,rgb[y,x],orm[y,x])
 values[label]=[x,y,m]
(work/'swatches.json').write_text(json.dumps(values,indent=2))
