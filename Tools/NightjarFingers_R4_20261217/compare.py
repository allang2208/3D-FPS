"""Project the Blender-evaluated R4 hand alongside the prior samples."""
from focus import *
import imageio_ffmpeg as ff,subprocess as sp
from PIL import ImageFont
F=ff.get_ffmpeg_exe()
parts=[('idle',0,57,21,'待机 · 恢复握姿'),('ads_in',0,13,-1,'进入瞄准'),('aim_idle',0,59,30,'瞄准 · 恢复握姿'),('ads_out',0,13,-1,'退出瞄准'),
       ('inspect',75,193,156,'普通检视 · 右食指'),('inspect_empty',55,173,124,'空仓检视 · 右食指'),('inspect_empty',272,363,320,'空仓检视 · 左拇指')]
W=768;H=492
FON='C:/Windows/Fonts/'
bold=ImageFont.truetype(FON+'msyhbd.ttc',23);med=ImageFont.truetype(FON+'msyh.ttc',19);mono=ImageFont.truetype(FON+'consolab.ttf',22)
def header(text,phase):
    img=Image.new('RGB',(W*2,60),(13,22,30))
    pen=ImageDraw.Draw(img)
    for i,(name,color) in enumerate([('R2    原握姿' if phase<4 else 'R3    上一版', '#d8ac7c'),('R4    本次', '#76d7c6')]):
        x=i*W;pen.rounded_rectangle((x+24,17,x+29,42),2,color)
        pen.text((x+44,11),name,font=bold,fill=color)
        pen.text((x+220,15),text,font=med,fill='#d6e0e5')
    return np.asarray(img)
def generate():
    st=Stage(1664,936,1.20)
    buffer=np.zeros((H+118,W*2,3),'u1')
    compare=reviews/'N9_Hands_Compare.mp4'
    enc=sp.Popen([F,'-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-video_size',f'{W*2}x{len(buffer)}','-r','30','-i','-','-c:v','libx264','-threads','4','-preset','veryfast','-crf','15','-pix_fmt','yuv420p','-movflags','+faststart',str(compare)],stdin=sp.PIPE)
    fixed={}
    for j,(key,lo,hi,marked,label) in enumerate(parts):
        print(key,marked,flush=True)
        a=oldclip(key) if j<4 else lastclip(key);frames=np.arange(lo,hi+1)
        x=np.load(work/'CloseRead'/(key+'.npz'));read=x['p'];look={int(v):k for k,v in enumerate(x['ids'])}
        m=a['actors'][frames].astype('d')
        camera=inv(m[:,12]);fov=86 if j>=4 else 77
        before=deform(a['bones'][frames].astype('d'))
        if j<4:
            offset=np.tile([.494,.679],(len(frames),1))
            width=round(st.W*.464)
        else:
            # A common moving crop retains the same pixel scale and center on both sides.
            track=([index['thumb_03_l'],index['index_02_l'],index['middle_02_l'],index['thumb_02_l']] if j==6
               else [index['index_02_r'],index['middle_01_r'],index['index_03_r'],index['index_01_r'],index['index_02_r']])
            p=a['bones'][frames][:,track][:,:,:3,3].mean(1)
            p=mv(camera[:,:3,:3],p)+camera[:,:3,3]
            length=st.H*2/(3*np.tan(np.radians(fov*.5)))
            offset=np.stack([.5-length*p[:,0]/p[:,2]/st.W,.5+length*p[:,1]/p[:,2]/st.H],1)
            offset=gaussian_filter1d(offset,1.2,axis=0,mode='nearest')
            width=round(st.W*(.42 if j==6 else .363))
        height=round(width*H/W);buffer[:60]=header(label,j)
        for r,i in enumerate(frames):
            x0=int(np.clip(offset[r,0]*st.W-width*.5,0,st.W-width));y0=int(np.clip(offset[r,1]*st.H-height*.5,0,st.H-height))
            for side,p in enumerate((before[r],read[look[i]])):
                image=st.frame(p,m[r],a['empty'][i],fov,key)
                buffer[60:60+H,side*W:(side+1)*W]=cv2.resize(image[y0:y0+height,x0:x0+width],(W,H),interpolation=cv2.INTER_LANCZOS4)
            buffer[:H+60,W-1:W+1]=(53,68,78)
            buffer[H+60:]=(13,22,30)
            cv2.putText(buffer,'NIGHTJAR    N9      /      V9', (25,H+96),cv2.FONT_HERSHEY_SIMPLEX,.59,(217,224,229),1,cv2.LINE_AA)
            cv2.putText(buffer,'0.5x    |    %05.2f s    |    F %03d'%(i/60.,i),(W*2-356,H+96),cv2.FONT_HERSHEY_SIMPLEX,.63,(226,221,203),1,cv2.LINE_AA)
            cv2.rectangle(buffer,(354,H+85),(1118,H+89),(46,62,72),-1)
            cv2.rectangle(buffer,(354,H+85),(354+int(764*(r+1)/len(frames)),H+89),(123,205,189),-1)
            if i==marked:
                fixed[marked]=buffer.copy()
                Image.fromarray(buffer).save(reviews/('R4_%03d.png'%i))
            enc.stdin.write(buffer.tobytes())
            if i==marked and j>=4:
                pause=buffer.copy()
                pause[H+60:,W*2-360:]=(13,22,30)
                cv2.putText(pause,'HOLD   |    %05.2f s    |    F %03d'%(i/60.,i),(W*2-356,H+96),cv2.FONT_HERSHEY_SIMPLEX,.63,(248,192,122),1,cv2.LINE_AA)
                for t in range(14):enc.stdin.write(pause.tobytes())
    enc.stdin.close()
    if enc.wait():raise RuntimeError('ffmpeg')
    for file,list1 in [('N9_Hands_Close',[156,124,320]),('N9_Support',[21,30])]:
        p=np.vstack([fixed[k] for k in list1]);rgb=cv2.resize(p,(1200,int(len(p)*1200/(W*2))),interpolation=cv2.INTER_AREA)
        Image.fromarray(rgb).save(reviews/(file+'.jpg'),quality=96)
    sp.run([F,'-loglevel','error','-y','-ss','4.866','-i',str(compare),'-filter_complex','fps=14,scale=830:-2:flags=lanczos,split[a][b];[a]palettegen=max_colors=192[p];[b][p]paletteuse=dither=bayer:bayer_scale=4','-loop','0',str(reviews/'N9_Hands_Compare.gif')],check=True)
if __name__=='__main__':generate()
