from labels import *
import av,csv,shutil
notes={'release':'离手','incoming':'入画','contact_begin':'接触','seat':'交接','grip_return':'回握','upper_return':'上部回位','handoff':'换手','hold':'停留','return':'回收','show_finish':'展示','first_accent':'强调','blend_in':'切入','blend_out':'切出','blocked':'停顿','sweep':'摆动','focus_mid':'视角中点','gait_blend':'过渡','impulse':'起势','settle':'收势','step':'步点','land':'落地','lift':'起跳'}
groups={'cycle':'移动循环','pose':'姿势偏移','rest':'待机','transition':'移动过渡','entry':'装备与收起','gesture':'近战','reaction':'动作反馈','inspection':'检视','exchange':'换弹','delta':'附加动作','focus':'视角切换'}
def turn(tag):
    c=np.load(w/(tag+'centers.npy'))
    angles=[]
    for s in [0,26]:
        a=unit(c[:,s+3]-c[:,s+4])
        b=unit(c[:,s+12]-.66*c[:,s+2]-.34*c[:,s+3])
        angles.append(np.degrees(np.arccos((a*b).sum(1).clip(-1,1))))
    return np.stack(angles,1)
def movie(path,fps,n):
    with av.open(str(path)) as inp:
        s=inp.streams.video[0]
        if s.frames!=n or s.average_rate!=fps:raise ValueError(path)
        if n and not next(inp.decode(video=0),None):raise ValueError('No frame '+str(path))
items=[]
holds=np.load(w/'releasecontacts.npy')
over=np.load(w/'release_hands.npy').sum(1)
pre=turn('src');post=turn('release')
print('BEND',pre.max(0),post.max(0),flush=True)
with (dest/'Timeline.csv').open('w',encoding='utf-8-sig',newline='') as stream:
    out=csv.writer(stream);out.writerow(['编号','名称','ID','内容','分类','开始帧','结束帧','帧数','原速秒数','原速文件','慢放文件','左腕最大角度 R5','左腕最大角度 R5.1','右腕最大角度 R5','右腕最大角度 R5.1','手与道具受检穿入帧','左手受检点落入右手的帧数','左手交接最小距离估计 cm'])
    for i,e in enumerate(cuts):
        slow=e['mode']=='exchange';ids=getframes(e)
        movie(file(e),60,len(ids))
        if slow:movie(file(e,True),20,len(ids))
        item=dict(i=i,index='%03d'%(i+1),label=describe(e),id=e['id'],n=e['samples'],a=e['start'],b=e['end'],
                  path=file(e).relative_to(dest).as_posix(),slow=file(e,True).relative_to(dest).as_posix() if slow else '',
                  tag=tag(e),group=groups[e['mode']] if i<94 else '叠加演示',seconds='%.2f'%(len(ids)/60),
                  events=[[v['frame'],notes[v['key']]] for v in sorted(e['events'],key=lambda t:t['frame'])])
        items.append(item)
        angles=[round(float(table[ids,s].max()),2) for s in [0,1] for table in [pre,post]]
        seat=next((v['frame'] for v in e['events'] if v['key']=='seat'),None)
        gap=round(float(holds[ids[seat-1],4,0,0]),4) if seat else ''
        out.writerow([item[k] for k in ['index','label','id','tag','group','a','b','n','seconds','path','slow']]+angles+[int((holds[ids,:,:,0].min((1,2))<0).sum()),int((over[ids]>0).sum()),gap])
data=json.dumps(items,ensure_ascii=False,separators=(',',':'))
html=(here/'watch.html').read_text(encoding='utf8').replace('/*CLIPS*/',data)
(dest/'Index.html').write_text(html,encoding='utf8')
for n in range(4):
    for k in ('reload','check'):
        src=w/(k+str(n)+'.jpg')
        if src.exists():
            (dest/'Sheets').mkdir(exist_ok=True);shutil.copyfile(src,dest/'Sheets'/src.name)
for fn,n,fps in [('All',N,60),('Main',11048,60),('Layers',N-11048,60),('Reload',2884,60),('Reload_OneThird',2884,20),('Contact',sum(cuts[k]['samples'] for k in (6,13,29)),20)]:
    movie(dest/('DE50X_R51_'+fn+'.mp4'),fps,n)
print('Files opened',len(items),'normal +',len([e for e in items if e['slow']]),'slow. Vertex and hand flags',int((holds[:,:,:,0]<0).sum()),int(over.sum()),flush=True)
