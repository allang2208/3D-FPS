from common_batch import *
sys.path.append(str(root/'Tools/Weapons/QBZ191TacticalReview_20261219'))
from project import project
from PIL import Image
from registration import axis
names=['m4a1_0','akm_0','a762_0','lmg201_0','m249_0','saiga12k_0']
img=Image.new('RGB',(1320,680))
for i,name in enumerate(names):
    path=tmp/(name+'_shape.npz')
    if not path.exists():continue
    a=np.load(path);p=a['v']@axis(name).T;t=a['t']
    eye=[-1,-.09,-.15];orig=(p.max(0)+p.min(0))*.5
    img.paste(project([(p,t,[222,157,78])],435,334,2.0,orig,eye,[0,0,1],1),((i%3)*440,i//3*340))
img.save(tmp/'sections.png')
