from kin import *
sys.path.append(str(root/'Tools/Weapons/QBZ191TacticalReview_20261219'))
from PIL import Image
from project import project
def view(n,T,eye=(-1.,-.12,-.19),skin='gloves',W=400,H=300,center=np.array([20,178,-53.])):
    g,f=shape_in_frame(n);p=Hand(n,skin)
    a,t=raw(work/n/'body.bin')
    R,O=grip_frame(n)
    v,b=trim((a-O)@R,t,center-185,center+185)
    return project([(v,b,[119,146,156]),(g,f,[217,156,83]),(p.skin(T),p.f,[119,193,187])],W,H,min(W/235,H/176),center,eye,[0,0,1],1)
if __name__=='__main__':
    items=sys.argv[1:]
    fig=Image.new('RGB',(400*len(items),600))
    for i,n in enumerate(items):
        T=np.load(tmp/f'{n}_held.npz')['T']
        for j,eye in enumerate([[-1,-.12,-.15],[.95,-.12,-.35]]):fig.paste(view(n,T,eye),(400*i,j*300))
    fig.save(tmp/'align.png')
