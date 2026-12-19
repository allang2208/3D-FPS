from library import *
import imageio_ffmpeg as ff,subprocess,cv2
def roll():
    files=['N9_Hands_Compare','N9_Thumb_Source','N9_Grip_R4']
    args=[ff.get_ffmpeg_exe(),'-hide_banner','-loglevel','error','-y']
    definitions=[];sections=[]
    for i,key in enumerate(files):
        p=reviews/(key+'.mp4')
        args+=['-i',str(p)]
        cap=cv2.VideoCapture(str(p))
        duration=cap.get(cv2.CAP_PROP_FRAME_COUNT)/cap.get(cv2.CAP_PROP_FPS);cap.release()
        print(key,'duration',duration)
        definitions.append(f'[{i}:v]fps=30,scale=1536:960:force_original_aspect_ratio=decrease:force_divisible_by=2:flags=lanczos,pad=1536:960:(ow-iw)/2:(oh-ih)/2:color=0x0d161e,setsar=1,setpts=PTS-STARTPTS[v{i}]')
        audio='anullsrc=r=48000:cl=stereo' if i<2 else '[2:a]aresample=48000'
        definitions.append(f'{audio},atrim=duration={duration},asetpts=PTS-STARTPTS[a{i}]')
        sections.append(f'[v{i}][a{i}]')
    definitions.append(''.join(sections)+'concat=n=3:v=1:a=1[v][a]')
    args+=['-filter_complex',';'.join(definitions),'-map','[v]','-map','[a]','-c:v','libx264','-pix_fmt','yuv420p','-crf','16','-threads','6','-preset','veryfast','-c:a','aac','-b:a','192k','-movflags','+faststart',str(reviews/'N9_R4_Review.mp4')]
    subprocess.run(args,check=True)
if __name__=='__main__':roll()
