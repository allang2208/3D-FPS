from paths import *
import av,zipfile,hashlib
T=json.loads((FINAL/'Timeline.json').read_text(encoding='utf8'))
info=json.loads((FINAL/'Scene.json').read_text(encoding='utf8'))
assert len(info['actions'])==32 and all(x['embedded'] for x in info['assets']) and all(x['packed'] for x in info['sound'])
assert len(info['strips'])==7 and set(info['strips'].values())=={32}
assert not any(a['id'].endswith('_03') for a in T)
html=(LIB/'Review.html').read_text(encoding='utf8').replace('MOTION 01','MOTION 02').replace('动作目录   /   34','动作目录   /   32')
html=html.replace('<footer>','<footer><a style="color:#e8c68f" href="AP_Sprint_AB.mp4">战术冲刺 · 同机位前后对照</a>　 ·　<a style="color:#e8c68f" href="AP_Top.png">机匣顶部 · 零件示意图</a><br>')
slim=[{k:q[k] for k in ('start','end','id','title','events','length')} for q in T]
(MOV/'Review.html').write_text(html.replace('__TAKES__',json.dumps(slim,ensure_ascii=False)),encoding='utf8')
media={}
for f,frames,rate in [('AP_All_60',3241,60),('AP_Loading_05x',666,30),('AP_Sprint_AB',723,60)]:
    with av.open(str(MOV/(f+'.mp4'))) as mov:
        video=mov.streams.video[0];audio=mov.streams.audio[0]
        assert video.frames==frames and video.average_rate==rate
        assert abs(video.duration*video.time_base-audio.duration*audio.time_base)<.002
        media[f]=dict(frames=frames,fps=rate,audio_rate=audio.rate,width=video.width,height=video.height,duration=frames/rate)
(FINAL/'Media.json').write_text(json.dumps(media,indent=2))
names=['AutumnPheasant_Motion.blend','Timeline.json','Motion.wav','Grip.json','PlanB.json','Playback.json','Scene.json','Foley.json','Media.json']
prints=['Review.html','AP_All_60.mp4','AP_Loading_05x.mp4','AP_Sprint_AB.mp4','AP_Sprint_AB.png','AP_Top.png','Cycles_2392.png','Cycles_1580.png','Cycles_2519.png']
package=WORK/'AutumnPheasant_Motion_R2.zip'
items=[FINAL/n for n in names]+[MOV/n for n in prints]
with zipfile.ZipFile(package,'w',compression=zipfile.ZIP_STORED) as archive:
    for item in items:archive.write(item,item.relative_to(WORK))
    archive.write(HERE/'README.md','README.md')
items.append(package)
manifest=[dict(path=p.relative_to(WORK).as_posix(),sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in items]
(WORK/'release.json').write_text(json.dumps(manifest,indent=2))
print(len(items),package.stat().st_size,media)
