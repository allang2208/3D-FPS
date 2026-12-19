from profile10 import *
from screen9 import ReviewStage,Image,ImageDraw,ImageFont
data=source();b,p,m=data
ids=np.array([600,549,678,311])
def sheet():
    stage=ReviewStage(3072,1728,1.27,90.)
    samples=[p[ids]]+[deform_index(data,ids,*par)[0] for par in [(.83,.80,0.),(1.,1.,.095),(1.13,1.19,.12)]]
    im=Image.new('RGB',(4*448,len(ids)*334))
    for ii,i in enumerate(ids):
        x=m[i,5];anchor=inv(x)@np.r_[.5*(b[i,chain[0],:3,3]+b[i,chain[2],:3,3])+1.88*b[i,chain[2],:3,1],1.]
        l=int(np.clip(1536-1152*anchor[0]/anchor[2]-224,0,3072-448))
        t=int(np.clip(864+1152*anchor[1]/anchor[2]-167,0,1728-334))
        for j,arr in enumerate(samples):
            raw=stage.draw(arr[ii],m[i])
            tile=Image.fromarray(raw[t:t+334,l:l+448]);ImageDraw.Draw(tile).text((7,6),str(i)+' '+str(j))
            im.paste(tile,(j*448,ii*334))
    im.save(out/'look.jpg',quality=98)
if __name__=='__main__':sheet()
