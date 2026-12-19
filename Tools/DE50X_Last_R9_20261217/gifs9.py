"""Silent GIFs rendered from the same evaluated timelines as the sound review."""
from show9 import *
def render(src,filename,w,fps,head,tail,speed=1,limit=0):
    t='trim=start='+str(head)+((':end='+str(limit)) if limit else '')+',setpts='+str(speed)+'*(PTS-STARTPTS),fps='+str(fps)+',scale='+str(w)+':-2:flags=lanczos,tpad=stop_mode=clone:stop_duration='+str(tail)
    filt='[0:v]'+t+',split[s0][s1];[s0]palettegen=stats_mode=diff:max_colors=256:reserve_transparent=0[pal];[s1][pal]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle[gif]'
    command('-i',out/src,'-filter_complex_threads',3,'-filter_complex',filt,'-map','[gif]','-an','-loop','0',out/(filename+'.gif'))
    print(filename,(out/(filename+'.gif')).stat().st_size,flush=True)
if __name__=='__main__':
    if 'main' in sys.argv:
        render('LastEmpty_Clean.mp4','LastEmpty',896,30,.10,.36,1,2.94)
        render('LastEmpty_Clean.mp4','LastEmpty_Preview',672,24,.10,.36,1,2.94)
        render('inspect_Clean.mp4','Inspect',896,30,0,.35)
        render('reload_Clean.mp4','Reload',896,30,0,.4)
        render('LastEmpty_Wide_Slow.mp4','LastEmpty_Slow',1104,24,.07,.4)
    if 'detail' in sys.argv:
        render('Scale.mp4','Scale',1056,24,0,.5)
