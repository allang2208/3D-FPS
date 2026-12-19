from volume12 import *
import hand12
from view11 import Instrument,ReviewStage,Image,ImageDraw,change
def inspect():
    tool=Instrument();change(True);stage=ReviewStage(3072,1728,1.1,90)
    grid=Image.new('RGB',(432*4,370*3))
    for col,corner in enumerate([[-.90,29.075,-13.415],[-1.08,29.47,-13.10],[-1.17,29.77,-13.02],[-1.16,29.26,-12.9]]):
        hand12.socket=xform(np.array([corner]),inv(local[125,WRI]))[0]
        for row,i in enumerate([132,193,211]):
            a[i]=0 if row==0 else solve_angle(i)
            extra[i]=0 if row==0 else .0045
            y,r=solve12.shape(i);q=P[i].copy()
            q[idx]=xform(add_mass(i,y,r[:,:3,3]),M[i,0])
            tool.set(tool.track[i])
            pic=stage.draw(q,M[i])
            x0,y0,z0,_=inv(M[i,5])@M[i,0]@np.array([-2.6,34.5,-10.1,1.])
            l=int(1536-1152*x0/z0)-216;top=int(864+1152*y0/z0)-185
            tile=Image.fromarray(pic[top:top+370,l:l+432]);ImageDraw.Draw(tile).text((12,6),str(col))
            grid.paste(tile,(col*432,row*370))
    grid.save(root12/'Options.jpg',quality=96)
if __name__=='__main__':inspect()
