from base12 import *
from view11 import *
def look(mode,ids,close=True,cols=4):
    d=np.load(root12/(mode+'.npz'));m=d['m'];p=d['p']
    change(True);tool=Instrument()
    stage=ReviewStage(2160,1215,1.3,90.) if close else ReviewStage(480,270,1.4,90.)
    w,h=(376,330) if close else (480,270)
    im=Image.new('RGB',(w*cols,h*((len(ids)+cols-1)//cols)))
    for k,i in enumerate(ids):
        tool.set(tool.track[i]);frame=stage.draw(p[i],m[i])
        l=t=0
        if close:
            q=inv(m[i,5])@m[i,0]@np.array([-2.85,34.32,-10.5,1.])
            l=round(np.clip(1080-810*q[0]/q[2]-w/2,0,2160-w))
            t=round(np.clip(607.5+810*q[1]/q[2]-h/2,0,1215-h))
        tile=Image.fromarray(frame[t:t+h,l:l+w]);ImageDraw.Draw(tile).text((6,4),str(i),fill='#fff')
        im.paste(tile,(k%cols*w,k//cols*h))
    im.save(root12/(mode+('_close' if close else '_sheet')+'.jpg'),quality=96)
if __name__=='__main__':look(sys.argv[1],[111,144,156,169,177,184,197,207,214,222,228,235,242,252,261,271])
