"""Full review with chapters, tight overview, and two short GIFs. No source motion changes."""
from library import *
import imageio_ffmpeg as ff,subprocess as sp
import soundfile as sf
ffmpeg=ff.get_ffmpeg_exe()
def run(*args):
    sp.run([ffmpeg,'-hide_banner','-loglevel','error','-y',*map(str,args)],check=True)
def join(tracks,filename):
    manifest=work/(filename+'.txt')
    manifest.write_text(''.join("file '"+n.as_posix()+"'\n" for n in tracks),encoding='utf8')
    run('-f','concat','-safe',0,'-i',manifest,'-c:v','copy','-an',work/(filename+'.mp4'))
stamps=[];pieces=[];start=0;sections=[]
names=['标准套装','拔枪与收枪','移动与腾空','近战','换弹变体','检视变体','瞄准分支']
for groupix,key in enumerate(groups):
    table=json.load(open(reviews/(key+'.json'),encoding='utf8'))
    for mark in table:
        stamps.append(dict(mark,chapter=names[groupix],section=key,globalFrame=start+mark['startFrame']))
    start+=sum(r['frames'] for r in table)
    pieces.append(sf.read(work/(key+'.wav'),dtype='float32',always_2d=True)[0])
    sections.append(work/(key+'_raw.mp4'))
join(sections,'Full')
wav=work/'Full.wav';joined=np.vstack(pieces);sf.write(wav,joined,48000,subtype='PCM_24')
(reviews/'N9_Timeline.json').write_text(json.dumps(stamps,indent=2,ensure_ascii=False),encoding='utf8')
metadata=';FFMETADATA1\ntitle=NIGHTJAR N9 | V9\n'
for i,x in enumerate(stamps):
    f=x['globalFrame'];end=f+x['frames']
    metadata+=f"[CHAPTER]\nTIMEBASE=1/30\nSTART={f}\nEND={end}\ntitle={i+1:02}  {x['title']}\n"
(work/'chapters.txt').write_text(metadata,encoding='utf8')
run('-i',work/'Full.mp4','-i',wav,'-i',work/'chapters.txt','-map','0:v','-map','1:a','-map_metadata','2','-map_chapters','2','-c:v','copy','-c:a','aac','-b:a','192k','-movflags','+faststart',reviews/'N9_All.mp4')
print('timeline',len(stamps),start,round(start/30,4),flush=True)
def pick(name,roles):
    # Select by decoded frame numbers to avoid cumulative A/V drift at the montage cuts.
    ranges=[]
    for key,duration in roles:
        r=next(x for x in stamps if x['key']==key)
        i=r['globalFrame'];n=r['frames'] if duration is None else min(round(duration*30),r['frames'])
        ranges.append((i,i+n))
    chunks=np.concatenate([joined[a*1600:b*1600] for a,b in ranges])
    path=work/(name+'.wav');sf.write(path,chunks,48000,subtype='PCM_24')
    expr='+'.join(f'between(n,{a},{b-1})'for a,b in ranges)
    run('-i',work/'Full.mp4','-i',path,'-vf',"select='"+expr+"',setpts=N/(30*TB)",'-map','0:v','-map','1:a','-c:v','libx264','-threads',4,'-preset','veryfast','-crf',16,'-c:a','aac','-b:a','192k','-movflags','+faststart',reviews/(name+'.mp4'))
pick('N9_Grip_R3',[('idle',1.55),('ads_in',None),('aim_idle',1.36),('ads_out',None),('inspect',None),('inspect_empty',None)])
pick('N9_Edit',[(k,1.4 if k=='idle' else .46 if k in ('aim_idle','idle_empty') else None) for k in core]+[('reload_fast',None),('reload_fast_empty',None),('super_sprint_in',None),('super_sprint_loop',1.2),('super_sprint_out',None)])
def gif(name,t,length):
    run('-ss',t,'-t',length,'-i',reviews/'N9_Edit.mp4','-filter_complex','fps=18,scale=720:-2:flags=lanczos,split[a][b];[a]palettegen=max_colors=224:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=3','-loop',0,reviews/(name+'.gif'))
gif('N9_Action',3.97,6.25)
gif('N9_Inspect',10.2,9.0)
for n in ['Hero','Grip']:shutil.copy2(r2/'Exterior_R1'/'final'/('N9_'+n+'.png'),reviews)
