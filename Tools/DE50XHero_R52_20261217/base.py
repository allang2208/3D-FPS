from pathlib import Path
import sys,os,time
here=Path(__file__).resolve().parent
out=here.parents[1]/'Work'/here.name
sys.path.append(str(here.parent/'DE50XReview_R51_20261217'))
from core import *
src=w
before=np.load(src/'final.npy','r')
cam0=np.load(src/'camera.npy','r')
LI=np.where(side==0)[0];RI=np.where(side==1)[0]
home=np.array([-.11,34.425,-20.50])
def r(ax,x):return Rotation.from_euler(ax,x,degrees=True).as_matrix()
axis=r('x',-13.7)
def view(p,target):
    f=unit(target-p);x=unit(np.cross(f,[0.,0.,1.]))
    return M(np.column_stack((x,np.cross(x,f),-f)),p)
def M(q=np.eye(3),pos=np.zeros(3)):
    m=np.eye(4);m[:3,:3]=q;m[:3,3]=pos
    return m
def attach(a,b):return transform(a,b)
rest=M(axis,home)
def views(st,p,mm,inds,suffix,cam=1):
    from PIL import Image,ImageDraw
    wide=st.W;h=st.H
    sheet=Image.new('RGB',(wide*3,h*len(inds)))
    for j,i in enumerate(inds):
        for k in range(3):
            a=mm[i].copy();A=a[0].copy()
            if k:
                sz=1
                if cam==1:offset=[-18,-16,6] if k==1 else [13,20,-4];target=np.array([-1.,34.,-14.5])
                if cam==2:offset=[-12,-18,8] if k==1 else [14,17,0];target=np.array([0.,0.,3.]);A=mm[i,4]@M(pos=[-9,0,0])
                if cam==3:offset=[-8,-20,4] if k==1 else [15,19,-4];target=np.array([0.,0.,3.]);A=mm[i,4]
                a[5]=A@view(target+np.array(offset),target)
            rr=st.render(i,p[i],a,near=2.)
            im=Image.fromarray(rr);ImageDraw.Draw(im).text((5,4),str(i))
            sheet.paste(im,(k*wide,j*h))
    sheet.save(out/(suffix+'.jpg'),quality=95)
if __name__=='__main__':
    from stage import Stage
    st=Stage(640,360,1.5)
    views(st,before,cam0,[0,398,494],'rest0')
    views(st,before,cam0,[436,447,455,459],'carry0',2)
