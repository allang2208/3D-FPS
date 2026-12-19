from film import *
import numpy as np
st=Stage(W,H,1.1)
keys=['fire','fire_last','reload_empty','reload','reload_fast','reload_fast_empty']
path=work/'QuarterVideo.mp4'
pipe=subprocess.Popen([FF,'-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s:v',f'{W}x{H+footer}','-r','15','-i','-','-c:v','libx264','-preset','veryfast','-threads','4','-crf','16','-pix_fmt','yuv420p',str(path)],stdin=subprocess.PIPE)
audio=[];img=np.zeros((H+footer,W,3),'u1')
for i,k in enumerate(keys):
    x=np.load(clips/(k+'.npz'));d=x['bones'];m=x['actors'];empty=x['empty']
    draw=label(1,k,i+1,len(keys));data=Image.fromarray(draw.copy())
    pen=ImageDraw.Draw(data);pen.rectangle((40,38,210,68),fill=(13,20,28));pen.text((45,37),'动作慢放',font=sm,fill='#a8b6c3')
    img[H:]=np.asarray(data)
    for j,p in enumerate(deform(d.astype('d'))[:-1]):
        img[:H]=st.frame(p,m[j],empty[j],79,k)
        if k.startswith('fire'):flash(img[:H],m[j],j/60.,79)
        img[H:,660:1020]=(13,20,28)
        cv2.putText(img,'0.25x    %05.2f s    /   %05.2f s'%(j/60.,(len(m)-1)/60.),(668,H+32),cv2.FONT_HERSHEY_SIMPLEX,.52,(223,196,159),1,cv2.LINE_AA)
        cv2.rectangle(img,(669,H+44),(1004,H+46),(57,76,89),-1);cv2.rectangle(img,(669,H+44),(669+int(335*(j+1)/(len(m)-1)),H+46),(94,200,177),-1)
        pipe.stdin.write(img.tobytes())
    q=np.zeros(((len(m)-1)*800,2),'f');orig=sf.read(out/'Audio'/(k+'.wav'),dtype='float32',always_2d=True)[0]
    length=min(len(q),len(orig));q[:length]=orig[:length];q[-640:]*=np.linspace(1,0,640)[:,None];audio.append(q)
pipe.stdin.close()
if pipe.wait():raise RuntimeError('encode failed')
sf.write(work/'slow-source.wav',np.concatenate(audio),sr,subtype='PCM_24')
subprocess.run([FF,'-loglevel','error','-y','-i',str(path),'-i',str(work/'slow-source.wav'),'-af','atempo=0.5,atempo=0.5,apad=pad_dur=0.25','-t',str(sum(map(len,audio))*4/sr),'-c:v','copy','-c:a','aac','-b:a','192k','-movflags','+faststart',str(reviews/'N9_Quarter.mp4')],check=True)
