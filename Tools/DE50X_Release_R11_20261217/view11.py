from common11 import *
from skin10 import ReviewStage,change,s,controller,Image,ImageDraw,ImageFont
class Instrument:
    def __init__(self):
        self.part=s.objs[0];self.a=np.load(root11/'lever.npz');self.track=self.a['track']
        v=self.part
        lut=np.full(len(v.norm),-1,dtype=int);lut[self.a['ids']]=np.arange(len(self.a['ids']))
        ids=lut[v.ids];self.sel=ids>=0;self.indices=ids[self.sel]
        self.normals=v.buf[self.sel,3:6].copy()
    def set(self,amt):
        v=self.part
        rr=Rotation.from_euler('x',-.153*amt).as_matrix()
        v.buf[self.sel,:3]=(self.a['flat']+amt*self.a['delta'])[self.indices]
        v.buf[self.sel,3:6]=self.normals@rr.T
        v.vbo.write(v.buf)
def plot(n,close=False):
    d=np.load(root11/(n+'.npz'));m=d['m'];p=d['p']
    change(True);tool=Instrument()
    ids=[156,168,178,186,194,201,207,212,217,221,226,235] if close else [148,168,182,190,200,210,220,230,240,250,260,270,285,310,327,358]
    stage=ReviewStage(2560,1440,1.25,90.) if close else ReviewStage(384,216,1.65,90.)
    w,h,col=(488,355,3) if close else (384,216,4)
    im=Image.new('RGB',(w*col,h*(len(ids)//col)))
    for k,i in enumerate(ids):
        tool.set(tool.track[i]);frame=stage.draw(p[i],m[i])
        l=t=0
        if close:
            q=inv(m[i,5])@m[i,0]@np.array([-2.,35.9,-8.5,1.])
            l=round(np.clip(1280-960*q[0]/q[2]-w/2,0,2560-w))
            t=round(np.clip(720+960*q[1]/q[2]-h/2,0,1440-h))
        tile=Image.fromarray(frame[t:t+h,l:l+w]);ImageDraw.Draw(tile).text((6,4),str(i),fill='#fff')
        im.paste(tile,(k%col*w,k//col*h))
    im.save(root11/(n+('_close' if close else '_sheet')+'.jpg'),quality=96)
if __name__=='__main__':
    plot(sys.argv[1]);plot(sys.argv[1],True)
