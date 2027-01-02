"""Isolated resolver for equipped hosts and their actual per-slot manufacturing choices."""
from pathlib import Path
import json,sys,hashlib,os,re,math
base=Path.cwd();seen=set()
def need(ok,key):
    if not ok:raise ValueError(key)
def read(p):return json.loads(Path(p).read_bytes())
def capture(event,args):
    if event in ('os.system','subprocess.Popen','socket.connect'):raise RuntimeError(event)
    if event!='open'or not isinstance(args[0],(str,bytes)):return
    p=Path(os.fsdecode(args[0])).resolve()
    if not p.is_relative_to(base):raise PermissionError(str(p))
    seen.add(p.relative_to(base).as_posix())
def dump(p,v):
    with Path(p).open('x',encoding='utf8')as f:json.dump(v,f,ensure_ascii=False,sort_keys=True,indent=1)
def keys(x):return set(re.findall(r'/Game/[a-zA-Z0-9_/-]+',json.dumps(x,ensure_ascii=False)))
def combined(item,table,slot,option):
    # A factory patch fills missing fields. A selected part overrides those fields.
    result={k:v for k,v in item.items()if k.startswith('bow_')or k in ('arrow_rest_cm','nock_upper_cm','nock_lower_cm','brace_nock_cm','draw_nock_cm')}
    factory={**table.get('factory_visual',{}),**slot.get('false',{}).get('visual',{})}
    for k,v in factory.items():result.setdefault(k,v)
    if option['id']!='false':
        result.update(option.get('visual',{}))
        result.update(slot.get(option['id'],{}).get('visual',{}))
    return result
def optionlist(host,row,work,md):
    uid=row['id'];group=host[:2];choices={};denied=[];visuals={}
    if not row['config']:return choices,denied,visuals
    src=read(row['config'])
    overrides=next((v.get('part_overrides',{}) for v in src.get('weapons',[]) if v['id']==uid),{})
    for column in src['columns']:
        slot=column['key']
        if group=='BW'and slot not in work['bow_part_slots'].split(','):
            denied.append([slot,'*','no seat']);continue
        if group=='ST':need(slot in work['staff_slots'].split(','),slot)
        options=[(row['config'],dict(id='false',name=column['default'],weapons=column.get('weapons',[]),mesh=column.get('factory_mesh','')))]
        options+=[(row['config'],v)for v in column['options']]
        if 'options_library'in column:
            ref=Path(row['config']).with_name(column['options_library'])
            lib=read(ref)
            if 'options_column'in column:lib=next(v for v in lib['columns']if v['key']==column['options_column'])
            options+=[(ref.as_posix(),v)for v in lib['options']]
        values={}
        for label,t in options:
            k=t['id'];excluded=''
            if k in column.get('excluded_options',[]):excluded='excluded_options'
            if t.get('weapons')and uid not in t['weapons']and (group in ('SW','BW','TL','SH') or slot=='blade_material'):excluded='host'
            if slot=='rune'and group=='HM' and k!='false':
                allowed={'strength_rune','haste_rune','resonance_rune','erosion_rune','conduction_rune'}
                if host=='HM02':allowed.update(('swift_mana_rune','destruction_mana_rune'))
                if host=='HM03':allowed.update(('lei_ming_rune','hui_xiang_rune'))
                if k not in allowed:excluded='IsWarhammerRune'
            if excluded:
                denied.append([slot,k,excluded]);continue
            need(k not in values,(host,slot,k))
            modkey='factory' if k=='false' else k
            visual=md.get('slots',{}).get(slot,{}).get(modkey,{})
            if group=='BW':
                visual=combined(work,column,overrides.get(slot,{}),t)
                visuals[slot+'/'+k]=visual
            elif group=='ST':
                visual={'mesh':t.get('mesh','') or (work.get('staff_part_'+slot+'_mesh','')if k=='false'else'')}
                if k!='false':need(visual['mesh'],k)
            values[k]=dict(name=overrides.get(slot,{}).get(k,{}).get('name',t['name']),source=Path(label).name,selection=modkey,
                meshes=sorted(q for q in keys(visual) if '/SM_' in q or '/SK_' in q),mount=None if group=='BW'else visual)
        if group=='TL' and len(values)<=1:
            denied.append([slot,'*','factory only']);continue
        choices[slot]=values
    return choices,denied,visuals
def declared(g,doc):
    if g[:2]=='SW':return {s:set(v)-{'factory'}for s,v in doc['slots'].items()}
    if g[:2]=='HM'or g in ('TL01','TL02'):return {s:set(v)for s,v in doc['fit']['slots'].items()}
    if g in ('OH01','OH02','OH03','SH01'):return {s:set(v)for s,v in doc['assembly']['options'].items()}
    return None
sys.addaudithook(capture)
job=read('job.json')
for n,h in job['inputs'].items():need(hashlib.sha256(Path(n).read_bytes()).hexdigest()==h,n)
g=job['group'];row=job['record'];uid=row['id'];work=read(row['catalog'])[uid]
author=read(row['author'])
module=read(row['module'])if row.get('module')else{}
choices,excluded,visuals=optionlist(g,row,work,module)
act={s:set(v)-{'false'} for s,v in choices.items()}
baseline=declared(g,author)
if baseline is not None:need(act==baseline,(g,{s:act.get(s,set())^baseline.get(s,set())for s in set(act)|set(baseline)if act.get(s)!=baseline.get(s)}))
stages=job['actors'];slots={'main':[6,9]if g!='SH01'else [],'off':[8,11]if g[:2]in ('SH','OH','BK')else [],'paired_slot_locked':bool(work.get('isTwoHanded'))}
need(not slots['paired_slot_locked']or not slots['off'],uid)
if g=='ST01':need(set(choices)==set(work['staff_slots'].split(',')),uid)
if g in ('OH04','BK01','TL03'):need(not choices,uid)
if g=='SW07':need('pojun_longhaft'in choices['grip'],g)
mounts={}
if g.startswith('BW'):
    arrow_def=read(row['items'])
    for ar in job['arrows']:
        path=arrow_def[ar]['world_mesh'].split('.')[0]
        need(path in job['packages'],path)
        for k in choices['arrow_rest']:
            v=visuals['arrow_rest/'+k]
            points=[list(map(float,v[a].split(',')))for a in ('brace_nock_cm','arrow_rest_cm')]
            along=[b-a for a,b in zip(*points)]
            norm=math.sqrt(sum(x*x for x in along))
            need(norm>0 and all(math.isfinite(x)for x in along),g)
            mounts[ar+'/'+k]=dict(arrow=path,rest=v.get('bow_part_arrow_rest_mesh'),nock_cm=points[0],rest_cm=points[1],local_axis=[x/norm for x in along])
    need(len(mounts)==len(choices['arrow_rest'])*4,g)
    need(len(choices['stabilizer'])==3 if g=='BW03'else'stabilizer'not in choices,g)
used={p for c in choices.values()for v in c.values()for p in v['meshes']}
need(not used-set(job['packages']),(g,sorted(used-set(job['packages']))[:8]))
output=dict(group=g,weapon=uid,slots=slots,options=choices,exclusions=excluded,visible_mounts=visuals,arrow_seats=mounts,
        modules=module,body_roles=stages,usage=job['use'],files=job['packages'],sources=job['anchors'],inventory=work,
        count=sum(map(len,choices.values())),tested_in_game=False)
dump('host.json',output)
dump('reads.json',sorted(seen))
