"""Encode the 60 fps Blender render into three clips, a clean continuous roll, and a lightweight labelled preview."""
from pathlib import Path
import time,subprocess as sp,shutil,json,sys
import imageio_ffmpeg
root=Path(__file__).resolve().parents[2]
out=root/'Work'/Path(__file__).parent.name
dest=out/'Review'
frames=out/'Compact'
exe=imageio_ffmpeg.get_ffmpeg_exe()
def ff(*args):
    sp.run([exe,'-hide_banner','-loglevel','error','-y',*map(str,args)],check=True,cwd=out)
def wait(n):
    started=time.monotonic()
    p=frames/('%04d.png'%n)
    while time.monotonic()-started<850:
        if p.is_file() and p.stat().st_size>200:
            try:
                with p.open('rb') as f:
                    f.seek(-8,2)
                    if f.read(4)==b'IEND':return
            except PermissionError:pass
        time.sleep(1)
    raise RuntimeError(str(p))
ranges=[('01_Equip',1,96),('02_Inspect',97,390),('03_Reload',391,552)]
def make(name,a,b):
    wait(b)
    print('Encoding',name,flush=True)
    ff('-threads','4','-framerate','60','-start_number',a,'-i',frames/'%04d.png','-frames:v',b-a+1,'-an',
       '-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-pix_fmt','yuv420p',
       '-c:v','libx264','-threads','6','-preset','medium','-crf','15','-movflags','+faststart','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709',
       '-video_track_timescale','60000','-metadata','title=DE-50X V2.2 / V9 / '+name,dest/(name+'.mp4'))
    if name=='03_Reload':
        ff('-i',dest/'03_Reload.mp4','-vf','trim=end_frame=126,setpts=PTS-STARTPTS','-an','-threads','4','-c:v','libx264','-crf','15','-pix_fmt','yuv420p','-movflags','+faststart',dest/'03_Reload_Active.mp4')
    print('Saved',name,flush=True)
def combine():
    src=out/'edl.txt'
    src.write_text(''.join("file 'Review/%s.mp4'\n"%a[0] for a in ranges))
    movie=dest/'DE50X_V9_R4_60fps.mp4'
    ff('-f','concat','-safe','1','-i',src,'-map','0:v','-an','-c:v','copy','-movflags','+faststart',movie)
    gif=dest/'DE50X_V9_R4.gif'
    filt="fps=20,scale=704:396:flags=lanczos,drawbox=x=19:y=18:w=105:h=33:color=0x11171F@0.78:t=fill,drawbox=x=19:y=18:w=3:h=33:color=0xFAC580:t=fill"
    for number,(name,a,b) in enumerate(ranges):
        tag=['01   装备','02   检视','03   换弹'][number]
        filt+=",drawtext=fontfile='C\\:/Windows/Fonts/msyhbd.ttc':text='"+tag+"':fontcolor=white:fontsize=16:x=36:y=26:enable='gte(t,"+str((a-1)/60)+")*lt(t,"+str(b/60)+")'"
    filt+=",split[main][colors];[colors]palettegen=stats_mode=full:reserve_transparent=0[p];[main][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle"
    ff('-threads','6','-i',movie,'-filter_complex_threads','3','-filter_complex',filt,'-loop','0',gif)
    shutil.copyfile(frames/'0157.png',dest/'DE50X_V9_Poster.png')
    (dest/'timeline.json').write_text(json.dumps(dict(fps=60,total_frames=552,duration=9.2,frame_size=[1152,648],audio=False,cuts=ranges,active_range=[391,516],settle=[517,552]),indent=2))
if __name__=='__main__':
    if 'join' not in sys.argv:
        for r in (ranges[2],ranges[0],ranges[1]):make(*r)
    combine()
