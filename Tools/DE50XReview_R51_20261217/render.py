from labels import *
from stage import Stage
import av
from fractions import Fraction
class Writer:
    def __init__(self,e,half=False):
        self.e=e;self.mark=Mark(e,half);self.half=half
        self.target=file(e,half)
        self.h=av.open(str(self.target),'w',options={'movflags':'+faststart'})
        self.fps=20 if half else 60
        st=self.h.add_stream('h264_nvenc',rate=self.fps)
        st.width=1920;st.height=1080;st.pix_fmt='yuv420p'
        st.options={'preset':'p5','rc':'constqp','qp':'16','bf':'0','g':'60','profile':'high'}
        self.st=st
    def send(self,image,f):
        a=self.mark.label(image,f)
        frame=av.VideoFrame.from_ndarray(a,format='rgb24')
        frame.pts=f;frame.time_base=Fraction(1,self.fps)
        for packet in self.st.encode(frame):self.h.mux(packet)
    def close(self):
        for packet in self.st.encode(None):self.h.mux(packet)
        self.h.close()
if __name__=='__main__':
    camera=Stage(1920,1080,1.6)
    mx=np.load(w/'camera.npy');p=np.load(w/'final.npy','r')
    beg=time.time()
    for i,e in enumerate(cuts):
        if len(sys.argv)>1 and i+1<int(sys.argv[1]):continue
        if len(sys.argv)>2 and i+1>int(sys.argv[2]):break
        normal=Writer(e);extra=Writer(e,True) if e['mode']=='exchange' else None
        constant=e['mode']=='pose' or e['neutral']
        for j,f in enumerate(getframes(e)):
            if not constant or j==0:im=camera.render(f,p[f],mx[f])
            normal.send(im.copy(),j)
            if extra:extra.send(im.copy(),j)
        normal.close()
        if extra:extra.close()
        print(i+1,e['id'],e['end'],round(time.time()-beg,2),flush=True)
