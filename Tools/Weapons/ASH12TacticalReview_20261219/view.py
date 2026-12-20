from common import *
sys.path.append(str(Path(__file__).resolve().parent.parent/'QBZ191TacticalReview_20261219'))
from project import project
from PIL import Image
canvas=Image.new('RGB',(1640,1224))
for i in range(3):
    v,f=geo(i);v,f=crop(v,f,[-100,-245,-143],[122,300,140])
    q,t=geo(i,grips[0]);scene=[(v,f,[153,170,188])]
    for j,(eye,up) in enumerate([([1,-.1,.13],[0,0,1]),([-.06,.05,-1],[1.,0.,0.]),([-.07,0,1],[-1.,0.,0.])]):
        c=[0,13,1] if j else [0,13,-19]
        a=project(scene+([(q,t,[179,129,93])] if j==0 else []),820 if j!=2 else 410,294 if j!=2 else 118,1.89 if j!=2 else .95,c,eye,up)
        canvas.paste(a,(0 if j==0 else (820 if j==1 else 0),408*i+(294 if j==2 else 0)))
    canvas.paste(project(scene,820,400,1.87,[0,13,-9],[-1,.015,.05],[0,0,1]),(820,i*408))
canvas.save(w/'raw.png')
