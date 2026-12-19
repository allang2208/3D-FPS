"""Frame-time/coverage checks for the comparison clips, plus visual continuity of the right panel."""
from reader import *
import cv2,av
from PIL import Image,ImageDraw
root=work/'Review'
art=Path(os.environ.get('FPS_R52_REVIEW','F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/IdleReload_R5_2'))
def sample(file,original=False):
    frames=[];check=[]
    with av.open(str(file)) as film:
        stream=film.streams.video[0]
        if stream.average_rate!=60:raise ValueError('rate')
        for i,pic in enumerate(film.decode(video=0)):
            if abs(float(pic.time)-i/60.)>0.0001:raise ValueError('timestamp')
            img=pic.to_ndarray(format='rgb24')
            if not original:
                if img.shape!=(1024,2560,3):raise ValueError(file)
                img=img[105:825]
            frames.append(cv2.resize(img,(320 if original else 640,180),interpolation=cv2.INTER_AREA))
        print(file.name,len(frames),round(len(frames)/60.,4))
    return np.asarray(frames).astype('f')
def compare(a,b):
    return np.round(np.percentile(abs(a-b).mean((1,2,3)),[0,50,100]),3).tolist()
def evaluate():
    v=sample(art/'DE50X_R52_Clean.mp4',True)
    assert len(v)==127
    details={}
    for mode,ext in [('original',''),('wide','_Wide')]:
        v1=sample(root/('Original_vs_R52'+ext+'_1x.mp4'))
        slow=sample(root/('Original_vs_R52'+(ext if ext else '_Slow')+'.mp4'))
        assert len(v1)==131 and len(slow)==391
        diff=compare(slow[::3],v1)
        baseline=compare(v,v1[:127,:,320:])
        still=compare(v1[127:,:,320:],v1[126:127,:,320:])
        print('temporal pair',diff,'right versus earlier R5.2',baseline,'hold',still)
        if diff[1]>3 or baseline[1]>4 or still[1]>3:raise ValueError('image deviation')
        details[mode]=dict(full_speed_vs_slow_min_median_max=diff,right_vs_original_R52_min_median_max=baseline,hold=still)
    (work/'quality.json').write_text(json.dumps(details,indent=2))
    Im=Image.open(root/'Wide_1000ms.jpg');Im.thumbnail((1480,660));Im.save(work/'screen.jpg',quality=97)
if __name__=='__main__':evaluate()
