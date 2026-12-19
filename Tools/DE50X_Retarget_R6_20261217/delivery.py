"""Check sync, two rates and the readback mesh. Collect contact sheets and the delivery report."""
from transfer import *
import cv2,av,csv
from PIL import Image
dest=work/'Review'
def decode(n,expected):
    path=dest/('DE50X_R6_'+n+'.mp4')
    tiles=[];view='Clean'!=n
    with av.open(str(path)) as movie:
        s=movie.streams.video[0];s.thread_type='AUTO'
        if s.average_rate!=60:raise ValueError(n)
        if (s.width,s.height)!=((2560,936) if view else (1920,1080)):raise ValueError(n)
        for j,f in enumerate(movie.decode(video=0)):
            if abs(float(f.time)-j/60.)>.00011:raise ValueError('Frame ID')
            im=f.to_ndarray(format='rgb24')
            if view:
                im=im[105:825]
                tiles.append(cv2.resize(im,(768,216),interpolation=cv2.INTER_AREA))
            else:tiles.append(cv2.resize(im,(384,216),interpolation=cv2.INTER_AREA))
        print(path.name,len(tiles),'frames',flush=True)
        if len(tiles)!=expected:raise ValueError(n)
    return np.array(tiles)
def err(a,b):return np.percentile(np.mean(abs(a.astype('f')-b.astype('f')),axis=(1,2,3)),[0,50,100]).round(4).tolist()
def sheet(name,v,ids):
    a=Image.new('RGB',(1536,216*((len(ids)+1)//2)))
    for i,f in enumerate(ids):
        a.paste(Image.fromarray(v[f]),(i%2*768,i//2*216))
    a.save(work/(name+'.jpg'),quality=94)
checks={}
for n in ('Wide','NativeFOV'):
    main=decode(n+'_1x',131)
    slow=decode(n+'_Slow',391)
    checks[n]=err(main,slow[::3])
    sheet(n,slow,[0,17,47,81,99,114,143,161,180,199,215,223,239,260,278,311,337,390])
    if n=='Wide':checks['Clean']=err(main[:,:,384:],decode('Clean',131))
    if checks[n][-1]>4:raise ValueError('Mismatched time codes')
data=np.load(work/'lastRead_pairs.npz')
mats=np.load(work/'R6.npz')['m'];timing=json.loads((dest/'sync.json').read_text())
if np.any(data['hits']) or np.any(data['paircounts']):raise ValueError('Contact')
checks.update(samples=int(len(data['hits'])),intersection_counts=data['hits'].sum(0).tolist(),prop_pairs=int(data['paircounts'].sum()))
checks['readback']=json.loads((work/'Project'/'Readback.json').read_text())
checks['camera']=timing
checks['source_and_target']=json.loads((work/'Project'/'Take.json').read_text())
with (work/'Project'/'Sampling.csv').open('w',encoding='utf-8-sig',newline='') as fp:
    w=csv.writer(fp);w.writerow(['母版帧','时间秒','源采样位置（0 起）','原速帧（1 起）','慢放帧（1 起）','双手交叉','左手内部','右手内部','手与道具','双件交叉'])
    for j,t in enumerate(TIME):
        r=data['hits'][j]
        w.writerow([j+1,round(float(t),6),round(j/6,6),j//3+1 if j%3==0 else '',j+1,*r[:3],sum(r[3:]),int(data['paircounts'][j])])
(work/'Project'/'QA.json').write_text(json.dumps(checks,indent=2),encoding='utf8')
print('sync',checks['Wide'],checks['NativeFOV'],checks['Clean'])
