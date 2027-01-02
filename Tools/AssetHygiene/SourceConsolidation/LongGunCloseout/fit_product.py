"""Rebuild the per-definition catalog, rule exclusions and per-side binding table in isolation."""
import json, hashlib, re, sys, pathlib,os,encodings.utf_8_sig
P=pathlib.Path
root=P.cwd()
seen=set()
def protect(event,args):
    if event in ('subprocess.Popen','socket.connect','os.system'):raise PermissionError(event)
    if event!='open' or not isinstance(args[0],(str,bytes)):return
    p=P(os.fsdecode(args[0])).resolve()
    if not p.is_relative_to(root):raise PermissionError(str(p))
    seen.add(p.relative_to(root).as_posix())
sys.addaudithook(protect)
def req(test,s):
    if not test:raise ValueError(s)
def read(p):return json.loads(P(p).read_bytes())
def save(n,d):
    with P(n).open('x',encoding='utf8') as f:json.dump(d,f,ensure_ascii=False,sort_keys=True,indent=1)
spec=read('work.json')
for n,h in spec['inputs'].items():
    req(hashlib.sha256(P(n).read_bytes()).hexdigest()==h,n)
def cpp(n):return P('Source/FPSGAME/Weapons',n).read_text(encoding='utf-8-sig')
def rule(n,token):
    s=cpp(n).split(token,1)[1].split('}',1)[0]
    return set(re.findall(r'ue_[a-z_0-9]+',s))
def line(n,token):
    return next(i for i,x in enumerate(cpp(n).splitlines(),1) if token in x)
dual=rule('TacticalDeviceVariants.h','bool SupportsSecondary(')
shields=rule('SecondaryShield.h','bool Supports(')
markers=rule('SmartMarkerLauncher.h','bool Supports(')
lmg=rule('LMGStabilityGrip.h','bool Supports(')
seats=[re.findall('TEXT\\("([^"]*)"\\)',x) for x in cpp('RedLaserSeats.inl').splitlines() if 'TEXT('in x]
data=read('FData/Content/ColdSteelData/gunsmith.json')
pub={}
tactical='TacticalDevices20260913/'
def device(g,uid,host,kind,side):
    tag={'flashlight':'FL','laser':'RL','blessed_laser':'BL','secondary_shield':'SD'}[kind]
    if g=='SG02':return 'OverUnder725/Fittings/Meshes/SM_725_'+tag+'01'
    if g in ('MG01','MG03'):
        if tag=='FL':return tactical+'FL01_R3/Direct/SM_FL01_Direct_Std'
        if tag=='SD':return tactical+'SD01_R2/Meshes/SM_SD01_LMG201_0_1'
        return tactical+'DirectFit20261219/SM_Direct_LMG201_0_1_'+tag
    seat=next(row for row in seats if row[0]==uid and row[2].split('.')[0]=='/Game/Weapons/'+host)
    suffix=seat[2+side]
    req(suffix,seat)
    if tag=='SD':
        suffix={'SG01':'Super90','SG04':'S12K_0_'+str(side)}.get(g,suffix)
    return tactical+tag+'01_'+{'RL':'R4','FL':'R3','BL':'R3','SD':'R2'}[tag]+'/Meshes/SM_'+tag+'01_'+suffix
def package(g,s):
    p='/Game/Weapons/'+s
    req(p in spec['packages'],p)
    pub.setdefault(p,{'sha256':spec['packages'][p],'consumers':[]})
    if g not in pub[p]['consumers']:pub[p]['consumers'].append(g)
    return p
for g,(name,uid,folder,bank,hosts) in spec['catalog'].items():
    w=next(x for x in data['weapons'] if x['id']==uid)
    merged={s:{v['id']:(v['name'],'weapon')for v in vs} for s,vs in w['options'].items() if s in w['allowed']}
    excluded=[]
    for source in ['common_options','lmg_options']:
        for slot,opts in data[source].items():
            for o in opts:
                k=o['id'];r=''
                if source=='lmg_options':
                    if uid not in lmg:r='仅三挺机枪'
                elif uid=='ue_725' and (slot!='tactical' or k!='secondary_shield'):r='725 夹具仅增补护盾'
                elif uid=='ue_m249' and k not in ('secondary_shield','blessed_laser'):r='右轨仅增补祝福激光和护盾'
                elif not w.get('inherit_common_options',True) and slot!='tactical':r='不继承通用瞄具'
                elif k=='smart_marker_launcher' and uid not in markers:r='仅手枪'
                elif k=='secondary_shield' and uid not in shields:r='不支持副盾'
                if k in merged.get(slot,{}):continue
                if r:excluded.append([slot,k,r])
                else:merged.setdefault(slot,{})[k]=(o['name'],source)
    if uid in dual:merged['tactical_secondary']=merged['tactical'].copy()
    req(set(merged)==set(w['allowed']),[g,set(merged)^set(w['allowed'])])
    out=[];rails=[]
    for s,options in merged.items():
        req(options,(g,s))
        for k,(label,kind) in options.items():
            conditions=[]
            if uid=='ue_m24' and k not in ('false','m24_cheekrest') and s in ('stock','reargrip','tactical'):conditions.append('m24_advanced_action')
            if k=='secondary_shield':conditions.append('每枪最多一台')
            row=dict(slot=s,id=k,label=label,source=kind,requires=conditions,rule=spec['rules'][g][s])
            if s.startswith('tactical') and k!='false':
                side=1 if s=='tactical' else 2
                row['package']=package(g,device(g,uid,hosts[0],k,side))
                rail=dict(device=k,side=side,asset=row['package'],frame=spec['frames'][g],bone='tag_barrel_attach' if g=='SG02' else 'WPN_root')
                rail['hosts']=hosts if g=='SG02' else hosts[:1]
                rail['requires']=conditions
                rails.append(rail)
            if s=='underbarrel' and k=='lmg_stability_foregrip':
                row['package']=package(g,'LMGStabilityGrip20261111/SM_'+{'MG01':'M249','MG02':'PKM','MG03':'LMG201'}[g]+'_StabilityGrip')
            out.append(row)
    req(len(rails)==(8 if uid in dual else 4),g)
    save(g+'.json',dict(gun=name,definition=uid,options=out,excluded=excluded,rails=rails,active_laser='祝福激光优先，同级取首槽',catalog='GunsmithSystem.cpp',anchors={t:line('GunsmithSystem.cpp',t)for t in ['bool RequiresM24AdvancedAction','bool InheritCommonOptions','b725Clamp &&','LMGStabilityGrip::Supports','if(TacticalDeviceVariants::SupportsSecondary','// One generator per item']}))
save('shared.json',pub)
save('reads.json',sorted(seen))
