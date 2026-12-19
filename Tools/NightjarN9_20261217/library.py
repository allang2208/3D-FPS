from motion import *
import time,shutil
out=work/'Animation';clips=out/'Poses';clips.mkdir(exist_ok=True,parents=True)
reviews=work/'Review';reviews.mkdir(exist_ok=True)
core=['draw_first','idle','ads_in','aim_idle','fire_ads','ads_out','fire','reload','fire_last','idle_empty','reload_empty','inspect','inspect_empty','holster']
handles=['draw','holster','draw_quick','holster_quick','draw_empty','holster_empty','draw_first_barcomp']
movement=['walk_loop','jog_in','jog_loop','jog_out','sprint_in','sprint_loop','sprint_out','super_sprint_in','super_sprint_loop','super_sprint_out','jump','freefall_loop','jump_land']
bash=['melee_'+typ+'_0'+str(i) for i in range(1,4) for typ in ('miss','hit')]
reloads=[k for k in seqs if k.startswith('reload')]
inspects=[k for k in seqs if k.startswith('inspect')]
aimed=['fire_last_ads']+[v+'_ads' for v in reloads]
groups={'01_Standard':core,'02_Handling':handles,'03_Movement':movement,'04_Melee':bash,'05_Reloads':[k for k in reloads if k not in core],'06_Inspect':[k for k in inspects if k not in core],'07_ADS':aimed}
all_keys=list(dict.fromkeys(k for section in groups.values() for k in section))
cap={'idle':'动态待机','idle_empty':'空仓待机','draw_first':'首次装备','draw_first_barcomp':'首次装备 · 补偿型','draw_empty':'空仓拔枪','holster_empty':'空仓收枪','draw':'拔枪','holster':'收枪','draw_quick':'快速拔枪','holster_quick':'快速收枪','fire':'开火','fire_last':'末发后锁','ads_in':'进入瞄准','ads_out':'退出瞄准','aim_idle':'瞄准保持','walk_loop':'步行','jog_in':'起跑','jog_out':'收步','jog_loop':'慢跑','sprint_in':'进入冲刺','sprint_loop':'冲刺','sprint_out':'退出冲刺','super_sprint_in':'进入战术冲刺','super_sprint_loop':'战术冲刺','super_sprint_out':'退出战术冲刺','jump':'起跳','jump_land':'落地','freefall_loop':'下落'}
def title(k):
    if k.endswith('_ads'):return '瞄准 · '+title(k[:-4])
    if k in cap:return cap[k]
    if k.startswith('melee'):return ('近战命中' if '_hit_' in k else '近战挥空')+' '+k[-2:]
    return ' · '.join([t for t in ['空仓' if 'empty'in k else '', '加长匣' if 'xmaglrg'in k else '扩容匣' if 'xmag'in k else '', '补偿型' if 'barcomp'in k else '', '检视' if 'inspect' in k else ('快速换弹' if 'fast'in k else '换弹')] if t])
def extension(k):
    # Lower extents of the three supplied viewmodel props, applied to the cosmetic heel only.
    return np.array([0.,-.68,-3.52]) if 'xmaglrg' in k else np.array([0.,-.34,-1.42]) if 'xmag' in k else np.zeros(3)
def masks(c,m,t):
    hidden=np.zeros((len(t),2),bool)
    if 'empty' in c.key:
        evt=next((e[0] for e in seqs[c.label]['events'] if e[1]==9031 and 'ResetBullets' in e[-1]),1.1)
        hidden[:,0]=t<c.duration*evt
        if 'fast' in c.key:
            dist=norm(m[:,10,:3,3]-m[:,0,:3,3])
            # B enters full, independently of the empty shell being dropped by A.
            live=np.flatnonzero(dist<2.0)
            if len(live):hidden[:,0]=np.arange(len(t))<=live[-1]
    if c.label=='fire_last':hidden[:,0]=True
    return hidden
def create(k):
    c=make_clip(k)
    fps=max(60,round(c.playback))
    t=np.linspace(0,c.duration,round(c.duration*fps)+1)
    chunks=[];acts=[];grips=[]
    for z in range(0,len(t),185):
        d,m,desc,g=get_clip(c,t[z:z+185]);chunks.append(d.astype('f'));acts.append(m.astype('f'));grips.append(g.astype('f'))
    d=np.vstack(chunks);m=np.vstack(acts)
    off=masks(c,m,t)
    np.savez(clips/(k+'.npz'),bones=d,actors=m,t=t.astype('f'),empty=off,grip=np.vstack(grips).astype('f'))
    print('BAKED',k,round(c.duration,3),len(t),flush=True)
    return dict(name=k,title=title(k),source=c.label,input=c.num,layers=c.layers,src_rate=c.playback,duration=c.duration,samples=len(t),aliases=seqs[c.label]['aliases'])
if __name__=='__main__':
    records=[]
    for key in (sys.argv[1:] or all_keys):records.append(create(key))
    if len(records)==len(all_keys):
        # The original control endpoints are kept for re-editing. Additives are composed onto their host.
        layers={k:[r['record'] for r in q['records']] for k,q in seqs.items() if q['flags']&4}
        data=dict(model='NIGHTJAR N9',source=sdata['source'],sha256=sdata['sha256'],parts=part_names,tracks=bones,source_map={n:lookup(n) for n in bones},groups=groups,library=records,source_layers=layers)
        (out/'Library.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
        np.savez(out/'Bind.npz',vertices=ref.astype('f'),weights=wts.astype('f'),bind=bind,neutral_root=refbody,scale=model_scale)
        print('LIBRARY',len(records),sum(r['samples'] for r in records),sum(r['duration'] for r in records))
