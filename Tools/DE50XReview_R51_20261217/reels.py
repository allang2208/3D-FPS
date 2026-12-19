from labels import *
import av
from fractions import Fraction
try:sys.stdout.reconfigure(encoding='utf8')
except:pass
def assemble(playlist,filename,half=False):
    count=0;fps=20 if half else 60
    with av.open(str(dest/filename),'w',options={'movflags':'+faststart'}) as out:
        for seq,e in enumerate(playlist):
            with av.open(str(file(e,half))) as inp:
                s=inp.streams.video[0]
                if not seq:
                    video=out.add_stream_from_template(s)
                    video.time_base=Fraction(1,fps*200)
                if s.average_rate!=fps or (s.width,s.height)!=(1920,1080): raise ValueError((s.average_rate,s.width,s.height))
                n=0
                for pack in inp.demux(s):
                    if pack.pts is None:continue
                    if pack.dts!=pack.pts:raise ValueError('Expected ordered video')
                    pack.stream=video;pack.pts=pack.dts=count;pack.duration=1;pack.time_base=Fraction(1,fps)
                    out.mux(pack);count+=1;n+=1
                if n!=e['samples']:raise ValueError((n,e['id']))
    with av.open(str(dest/filename)) as src:
        video=src.streams.video[0]
        print(filename,count,video.frames,video.average_rate,float(video.duration*video.time_base),flush=True)
        if video.frames!=count or video.average_rate!=fps:raise ValueError('Unexpected duration')
def sheet(playlist,title,count=5,half=False):
    thumbs=[]
    for i,e in enumerate(playlist):
        with av.open(str(file(e,half))) as inp:
            ids=[int(e['samples']*k) for k in ([.27,.37,.49,.565,.63] if half else [.39])]
            if half:
                d={a['key']:a['frame']-1 for a in e['events']}
                ids=[d['incoming']+2,(d['incoming']+d['contact_begin'])//2,d['contact_begin'],d['seat'],d['grip_return']-5]
            for j,frame in enumerate(inp.decode(video=0)):
                if j in ids:thumbs.append(frame.reformat(width=384,height=216,format='rgb24').to_image())
                if j>=max(ids):break
    h=216
    for page in range(0,len(thumbs),count*6):
        group=thumbs[page:page+count*6];img=Image.new('RGB',(384*count,h*((len(group)+count-1)//count)))
        for i,t in enumerate(group):img.paste(t,(384*(i%count),h*(i//count)))
        img.save(w/(title+str(page//(count*6))+'.jpg'),quality=93)
reloads=[e for e in cuts if e['mode']=='exchange']
if __name__=='__main__':
    if 'slow' in sys.argv:
        assemble(reloads,'DE50X_R51_Reload_OneThird.mp4',True)
        assemble(reloads,'DE50X_R51_Reload.mp4')
        sheet(reloads,'reload',5,True)
    else:
        assemble(cuts,'DE50X_R51_All.mp4')
        assemble(cuts[94:],'DE50X_R51_Layers.mp4')
        assemble(cuts[:94],'DE50X_R51_Main.mp4')
        sheet(cuts,'check',5)
