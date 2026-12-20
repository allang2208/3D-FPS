"""Bake Oden onto the three live ASH-12 families. Coordinates are in cm."""
from motion import *
OUT=WORK/'Animation'
OUT.mkdir(exist_ok=True,parents=True)
variants=['OT','EX','RL']
skins={'OT':'原厂','EX':'蚀日','RL':'蔷薇线'}
reloads=['reload','reload_empty','reload_fast','reload_empty_fast']
groups={
'Ready':['draw_first','idle','ads_in','aim_idle','fire_ads','ads_out','fire','inspect','holster','draw'],
'Reload': reloads+[k+'_ads' for k in reloads],
'Move':['walk_loop','jog_loop','jog_out','sprint_in','sprint_loop','sprint_out','super_sprint_in','super_sprint_loop','super_sprint_out','jump','freefall_loop','jump_land'],
'Control':['semi_on','semi_off']+[f'melee_{kind}_0{i}' for i in [1,2,3] for kind in ['miss','hit']],
'Options':['fire_last','fire_last_ads','firemode_offset','grip_ang_offset','grip_vert_offset','grip_vert_good_offset'],
'Long':[k+'_long' for k in reloads]+[k+'_ads_long' for k in reloads]}
titles=dict(draw_first='首次装备 · 拉柄上膛',idle='待机',ads_in='进入瞄准',aim_idle='瞄准待机',fire_ads='瞄准开火',ads_out='退出瞄准',fire='腰射开火',inspect='检视',holster='收枪',draw='拔枪',reload='常规换弹',reload_empty='空仓换弹',reload_fast='快速换弹',reload_empty_fast='快速空仓换弹',walk_loop='步行',jog_loop='慢跑',jog_out='慢跑收步',sprint_in='冲刺起步',sprint_loop='冲刺',sprint_out='冲刺收步',super_sprint_in='战术冲刺起步',super_sprint_loop='战术冲刺',super_sprint_out='战术冲刺回握',jump='起跳',freefall_loop='腾空',jump_land='落地缓冲',semi_on='切换射击模式 A',semi_off='切换射击模式 B',fire_last='独立末发备选',firemode_offset='射击模式姿态',grip_ang_offset='斜握姿态',grip_vert_offset='垂直握姿态',grip_vert_good_offset='垂直握姿态 B')
for i in range(1,4):
    titles[f'melee_miss_0{i}']=f'近战挥空 {i}'
    titles[f'melee_hit_0{i}']=f'近战命中 {i}'
def title(k):
    key=k.removesuffix('_long')
    if key.endswith('_ads') and key!='fire_ads': return '瞄准 · '+titles[key[:-4]]
    return titles[key]
def bake(variant,k):
    size=30 if k.endswith('_long') else 20
    key=k.removesuffix('_long')
    clip=make_clip(key)
    timeline=np.linspace(0.,clip.duration,round(clip.duration*60)+1)
    # Derive every frame of the moving skeleton from the selected MDL input.
    # Overlap windows keep per-joint grip ramps continuous across long takes.
    poses=[];actors=[];grips=[]
    for i in range(0,len(timeline),240):
        lo=max(0,i-10); hi=min(len(timeline),i+250)
        d,m,_,g=get_clip(clip,timeline[lo:hi],dict(variant=variant,capacity=size))
        sl=slice(i-lo,i-lo+240)
        poses.append(d[sl]);actors.append(m[sl]);grips.append(g[sl])
    h=np.concatenate(poses); a=np.concatenate(actors)
    vis=np.stack([mag_is_visible(a[:,0],a[:,j]) for j in (5,6)],1)
    # The reserve in the source is parked outside the scene during inspection & melee.
    if not k.startswith('reload'):vis[:]=[True,False]
    else:
        # Park hidden parts at their nearest visible pose for sub-frame playback.
        for j in range(2):
            frames=np.flatnonzero(vis[:,j])
            if len(frames):
                gaps=np.flatnonzero(np.diff(frames)>1)
                if j==1 and len(gaps):vis[:frames[gaps[-1]+1],j]=False
                if j==0 and len(gaps):vis[frames[gaps[0]]+1:,j]=False
                frames=np.flatnonzero(vis[:,j])
                a[:frames[0],5+j]=a[frames[0],5+j]
                a[frames[-1]+1:,5+j]=a[frames[-1],5+j]
    dest=OUT/variant/'Poses'; dest.mkdir(exist_ok=True,parents=True)
    np.savez_compressed(dest/(k+'.npz'),bones=h.astype('f'),actors=a.astype('f'),
                        grip=np.concatenate(grips).astype('f'),vis_mag=vis,t=timeline.astype('f'))
    lua=next((act for act in sdata['actions'] if clip.label.lower() in act['targets']),{})
    return dict(name=k,title=title(k),capacity=size,source=clip.label,input=clip.num,layers=clip.layers,
                source_rate=clip.playback,frames=len(timeline),duration=round(clip.duration,7),
                lua_length=lua.get('length'),aliases=seqs[clip.label]['aliases'])
if __name__=='__main__':
    for variant in sys.argv[1:] or variants:
        plan=[]; names=set()
        for group,keys in groups.items():
            for k in keys:
                take=bake(variant,k)
                plan.append(dict(group=group,**take))
                print(variant,k,take['frames'],flush=True)
        (OUT/variant/'Library.json').write_text(json.dumps(dict(variant=variant,source=sdata['source'],
            sha256=sdata['sha256'],parts=PART_NAMES,tracks=bones,source_map={n: lookup(n) for n in bones},
            groups=groups,library=plan,fps=60),indent=2,ensure_ascii=False),encoding='utf8')
