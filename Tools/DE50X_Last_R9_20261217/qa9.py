from pads9 import *
import av
from PIL import Image
from scipy.signal import correlate
import soundfile as sf
report={}
def framecheck():
    pick={'LastEmpty_Clean':[24,27,32,36,37,40,56,70,73,78,84,93,99,106,115,121,126,131,137,146],'inspect_Clean':[43,50,54,63,80,118,132,142,184,200],'reload_Clean':[36,41,52,58,63,68,73,79,85,96]}
    for k,ids in pick.items():
        sheet=Image.new('RGB',(5*336,189*(len(ids)//5)))
        with av.open(str(work/'Show'/(k+'.mp4'))) as v:
            for i,f in enumerate(v.decode(video=0)):
                if i in ids:
                    j=ids.index(i)
                    sheet.paste(f.reformat(336,189,'rgb24').to_image(),(j%5*336,j//5*189))
        sheet.save(work/(k+'.jpg'),quality=97)
def check():
    for f in (work/'Show').glob('*.mp4'):
        with av.open(str(f)) as mov:
            if len(mov.streams.audio)==0:continue
            v=mov.streams.video[0];s=mov.streams.audio[0]
            y=np.concatenate([fr.to_ndarray().T for fr in mov.decode(s)])
            row=dict(frames=v.frames,rate=s.rate,peak=float(abs(y).max()))
            wav=work/'Audio'/(f.stem+'.wav')
            if wav.exists() and row['peak']>.001:
                x,r=sf.read(wav,dtype='float32',always_2d=True)
                row['lag']=int(correlate(y[:,0],x[:,0],method='fft').argmax()-len(x)+1)
            report[f.name]=row
        print(f.name,row.get('lag'),round(row['peak'],3))
    for f in (work/'Show').glob('*.gif'):
        with Image.open(f) as im:
            tm=0
            for i in range(im.n_frames):
                im.seek(i);im.load();tm+=im.info['duration']
            report[f.name]=dict(size=im.size,frames=im.n_frames,ms=tm)
            print(f.name,report[f.name])
def geom():
    info={}
    for n in ['equip','idle','inspect','reload','fire','last','empty']:
        tests=np.load(work/n/'geometry.npz')
        hit=tests['hits']
        row=dict(frames=len(hit),mutual_hand=int((hit[:,0]>0).sum()),self=int((hit[:,1:3]>0).sum()),hand_prop=int((hit[:,3:]>0).sum()),AB=int((tests['paircounts']>0).sum()))
        info[n]=row
        if n=='idle':continue
        a=np.load(work/(n+'.npz'))
        m=a['m'];b=a['bones']
        p=np.load(work/n/'evaluated.npy','r')
        row['hand_chain']={}
        for side in 'lr':
            jj=np.array([[index[q+'_0'+str(i)+'_'+side] for i in (1,2,3)] for q in digits])
            dirs=b[:,jj][:,:,:,:3,1]
            deg=np.degrees(np.arccos((dirs[:,:,:-1]*dirs[:,:,1:]).sum(-1).clip(-1,1)))
            row['hand_chain'][side]=dict(peak_angle_per_digit=deg.max((0,2)).round(2).tolist(),max_angle_step=float(abs(np.diff(deg,axis=0)).max()))
        windows=dict(inspect=[(3,153,386,[0,1,2])],empty=[(3,107,160,[0,1,2])],reload=[(3,130,196,[0,1]),(4,136,184,[2,3])]).get(n,[])
        row['held']=[]
        for k,i,j,d in windows:
            gapsmm=np.array([gaps(xform(p[f],inv(m[f,k]))) for f in range(i,j+1)])[:,d]*10
            row['held'].append(dict(slot=k,range=[i,j],digits=[digits[ii] for ii in d],min_median_max_mm=np.percentile(gapsmm,[0,50,100],axis=0).round(3).tolist()))
        print(n,row.get('held'),flush=True)
    a=np.load(work/'last.npz');b=np.load(work/'empty.npz')
    info['join_differences_scene_units']=dict(hands_max=float(norm(a['p'][-1]-b['p'][0]).max()),active_parts=norm(a['m'][-1,:4,:3,3]-b['m'][0,:4,:3,3]).tolist())
    report['geometry']=info
if __name__=='__main__':
    framecheck();geom();check()
    (work/'Project'/'Report.json').write_text(json.dumps(report,indent=2))
