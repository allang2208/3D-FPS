from pathlib import Path
import sys
project=Path(__file__).resolve().parents[2]
here5=Path(__file__).resolve().parent
sys.path.insert(1,str(here5.parent/'NightjarN9_20261217'))
from motion import *
r2=work
work=project/'Work'/here5.name
source=Path(os.environ.get('NIGHTJAR_R2','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/NightjarN9_20261217/R2'))
oldanim=source/'Animation'
def oldclip(k):
    with np.load(oldanim/'Poses'/(k+'.npz')) as data:return {key:data[key] for key in data.files}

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

legacy=Path(os.environ.get('NIGHTJAR_R4','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/NightjarN9_20261217/R4'))/'Animation'
def previous(k):
    with np.load(legacy/'Poses'/(k+'.npz')) as data:return {key:data[key] for key in data.files}
de_work=work.parent/'DE50X_Index_R10_20261217'
de_root=assets/'Thumb_R12'
de_out=work/'DE13'
de_out.mkdir(exist_ok=True)
def eagle():
    x=np.load(de_work/'inspect.npz')
    return dict(bones=x['bones'],actors=x['m'],p=np.load(de_work/'inspect/evaluated.npy','r'))
chain=np.array([index['index_%02d_r'%k] for k in (1,2,3)])
weight=wts[:,chain].sum(1)
zone=np.flatnonzero(weight>.002)
raw=np.load(work.parent/'DE50XViewStudy_R4_20261216'/'bind.npz')
P0=raw['positions']*[1.,-1.,1.]
origins=np.array(meta['v9_bind_origins'])
orient=np.array(meta['v9_bind_orientation'])
