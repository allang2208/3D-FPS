"""Read moving subject silhouette from this user-provided brown-on-grey studio take."""
from pathlib import Path
import cv2,numpy as np,json,sys
from scipy.ndimage import gaussian_filter1d as smooth

def motion(path):
    video=cv2.VideoCapture(str(path))
    fps=video.get(cv2.CAP_PROP_FPS)
    trace=[]
    while True:
        ok,im=video.read()
        if not ok:break
        # Compute a mask for tracking only. The video passed to MCA is unmasked.
        d=cv2.resize(im,(960,540),interpolation=cv2.INTER_AREA).astype(np.int16)
        mask=((d[:,:,2]-d[:,:,0]>14)&(d[:,:,2]>30)).astype('uint8')
        mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((5,5),'uint8'))
        nc,lab,stats,cen=cv2.connectedComponentsWithStats(mask)
        c=1+stats[1:,4].argmax()
        y,x=np.where(lab==c)
        lo,hi=np.quantile(x,[.001,.999])
        u=(x-lo)/(hi-lo)
        mid=np.median(y[(u>.28)&(u<.62)])
        # Rear/front paw extremities and nose, plus area for per-frame zoom compensation.
        row=[lo,hi,np.quantile(y,.003),np.quantile(y,.997),len(y),np.median(x),mid,
             np.median(y[u>.96])]
        for sel in (u<.48,u>=.48):
            bottom=np.quantile(y[sel],.996)
            row.extend([np.median(x[sel&(y>=bottom-7)]),bottom])
        trace.append(row)
    video.release()
    return fps,np.array(trace)

if __name__=='__main__':
    fps,trace=motion(Path(sys.argv[1]))
    np.savez(Path(sys.argv[2])/'silhouette.npz',fps=fps,trace=trace)
    print('frame x0 x1 top bottom area median_x median_y nose_y rear_xy front_xy')
    for i in range(0,len(trace),2 if len(trace)<260 else 4):
        if i<122 or i%24==0:
            print(i,*np.rint(trace[i]).astype(int))
