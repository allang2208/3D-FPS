"""Render the imported death takes, matching the runtime clip clock, grip handoff and drop track."""
from view import *
import imageio_ffmpeg,subprocess
import hashlib
exe=imageio_ffmpeg.get_ffmpeg_exe()
review.mkdir(exist_ok=True,parents=True)
report={}
def filehash(f):
    with f.open('rb') as io:return hashlib.file_digest(io,'sha256').hexdigest()
def movie(label,frames,az,el,d,rate=60,margin=.865):
    key=fit(corners(frames),az,el,d,margin)
    path=review/(label+'.mp4')
    cmd=[exe,'-hide_banner','-loglevel','error','-y','-f','rawvideo','-pixel_format','bgr24',
            '-video_size',f'{W}x{H}','-framerate',str(rate),'-i','pipe:0','-an',
            '-filter_threads','2','-vf','scale=iw:ih:out_color_matrix=bt709,format=yuv420p',
            '-c:v','libx264','-preset','fast','-threads','3','-crf','15','-g',str(rate),
            '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart',str(path)]
    writer=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    for n,mat in enumerate(frames):
        if n==0 or mat is not frames[n-1]:img=render(mat)
        if n in (0,42,47,48,53,63,75,88,103,131,149,170,179,198,218,len(frames)-1):
            cv2.imwrite(str(work/(label+'_'+str(n)+'.jpg')),img,[cv2.IMWRITE_JPEG_QUALITY,96])
        writer.stdin.write(img.tobytes())
    writer.stdin.close()
    if writer.wait():raise RuntimeError('MP4 output')
    print('MOVIE',label,len(frames),'view',key,flush=True)
    report[label]=dict(frames=len(frames),rate=rate,camera=key,sha256=filehash(path))
    (batch/'review.json').write_text(json.dumps(report,indent=2))
def gif(label,w):
    f=f'fps=30,scale={w}:-1:flags=lanczos,split[s][p];[p]palettegen=max_colors=256:stats_mode=full:reserve_transparent=0[pal];[s][pal]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle'
    subprocess.run([exe,'-loglevel','error','-y','-threads','2','-i',str(review/(label+'.mp4')),
        '-filter_complex_threads','2','-filter_complex',f,'-loop','0',str(review/(label+'.gif'))],check=True)
    print('GIF',label,flush=True)
if __name__=='__main__':
    main=motion()
    movie('fall',main,144,41,660,60,.884)
    gif('fall',816)
    movie('above',main,119,69,695,30,.872)
    movie('ground',motion(True),132,57,655,60,.862)
    gif('ground',720)
    movie('side',main,35,21,728,60,.845)
