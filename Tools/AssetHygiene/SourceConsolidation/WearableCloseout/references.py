"""Read-only asset/ID evidence. Keep exact JSON selectors, including package-valued keys."""
from pathlib import Path
import json, hashlib, re, sys, collections, struct, binascii
from collections import Counter, defaultdict
root=Path(__file__).resolve().parents[4]
cd=root/'Content/ColdSteelData'
def load(p):return json.loads(p.read_bytes())
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(p,data):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('x',encoding='utf8') as f:json.dump(data,f,ensure_ascii=False,indent=1,sort_keys=True)
def relative(p):return p.relative_to(root).as_posix()
def config(n):return load(cd/(n+'.json'))
def package(s):return s.split('.')[0]
def disk(s):return root/'Content'/(package(s)[6:]+'.uasset')
def walk(x,key=()):
    if isinstance(x,dict):
        for k,v in x.items():
            yield key+(k,),k,True
            yield from walk(v,key+(k,))
    elif isinstance(x,list):
        for n,v in enumerate(x):yield from walk(v,key+(n,))
    elif isinstance(x,str):yield key,x,False
def scan_json(x):
    return [dict(selector=p,as_key=iskey,asset=s)for p,s,iskey in walk(x) if s.startswith('/Game/')]
def identify(k,part):return 'WR-'+k[3:].upper().replace('_','-')+'-'+part+'-R01'
def cfgs():
    items=config('items')
    mods=config('modular_outfits')
    body=config('player_body')
    return items,mods,body
def bodies(x):return {'jason':x,**x.get('body_variants',{})}
def checkpng(p):
    raw=p.read_bytes()
    assert raw.startswith(b'\x89PNG\r\n\x1a\n'),p
    w,h=struct.unpack('>II',raw[16:24]);assert w*h>0,p
    off=8;end=False
    while off<len(raw):
        n,=struct.unpack('>I',raw[off:off+4])
        data=raw[off+4:off+8+n]
        assert binascii.crc32(data)==int.from_bytes(raw[off+8+n:off+12+n],'big'),p
        off+=12+n
        if data==b'IEND':end=True;break
    assert end,p
    return dict(path=relative(p),size=[w,h],hash=sha(p))
def collect(dest):
    items,mods,body=cfgs()
    allwear={k:v for k,v in items.items() if v.get('category')=='equipment'}
    ids=set(allwear)
    recipe=config('tailoring-recipes')
    groups=defaultdict(list);plans=defaultdict(list);aliases=defaultdict(set)
    files={}
    for key in ['tactical','heavy','magic','marksman','work']:
        data=config(key+'-designs')
        for group in data['sets']:
            assert len(set(group['pieces']))==len(group['pieces'])==5
            for k in group['pieces']:groups[k].append([key,group['id']])
        if data.get('belt'):groups[data['belt']].append([key,'belt'])
        for k in data.get('deferred',[]):groups[k].append([key,'deferred'])
    for status in ('recipes','deferred_recipes'):
        for e in recipe[status]:plans[e['output']].append((status,e))
    assert set(plans)==ids and set(groups)<=ids
    rows={}
    slots={'helmet':1,'gloves':3,'armor':7,'belt':10,'boots':13,'backpack':14,'pants':15}
    for k,it in sorted(allwear.items()):
        slot=it['equipSlot']
        cond=[];fault=[]
        section={'helmet':'head_equipment','backpack':'outfits'}.get(slot,'items')
        variants={}
        for who,source in bodies(mods if section=='items' else body).items():
            part=source[section][k]
            refs=scan_json(part)
            if not refs or part.get('slot',slots[slot])!=slots[slot]:fault.append([who,'slot or references'])
            fits=[]
            for selector,name,is_key in walk(part):
                if name.startswith('ue_'):
                    fits.append([selector,name,is_key])
                    expected={'pants_fit_meshes':'pants','shirt_fit_meshes':'armor','shoe_fit_meshes':'boots','world_mesh_by_shirt':'armor','hanging_pack_by_shirt':'armor'}.get(selector[-2] if len(selector)>1 else '')
                    if name not in ids or (expected and items[name]['equipSlot']!=expected):fault.append([who,selector,name,expected])
            for match in refs:
                if not disk(match['asset']).is_file():fault.append([who,match])
            variants[who]=dict(settings=part,links=refs,fit_items=fits)
        if set(variants)!={'jason','kaitlin'}:fault.append('variants')
        assert len(plans[k])==1
        status,e=plans[k][0];design=it.get('armorSet','')
        plan='craft_plan_tailor_'+('set_'+design if design else k)
        paper=items[plan]
        active=status=='recipes'
        tests=dict(identity=k==it['id'],recipe=e['id']=='tailor_'+k and e['slot']==slot and e.get('armorSet','')==design,
                   pattern=e['patternType']=='silhouette_'+k and len(e['outline'])>=3 and all(len(pt)==2 and all(0<=v<=1 for v in pt) for pt in e['outline']),
                   group=groups[k]==[] if slot=='backpack' else len(groups[k])==1 and groups[k][0][1]==(design or ('belt' if active else 'deferred')),
                   recipe_plan=paper['craft_recipe']==plan[11:] and paper['category']=='blueprint' and bool(paper.get('craft_deferred',False))!=active)
        for name,val in tests.items():
            if not val:cond.append(name)
        art=scan_json(it)+scan_json(paper)
        for match in art:
            if not disk(match['asset']).is_file():cond.append(match)
        icon=checkpng(cd/it['ue_icon'])
        plan_icon=checkpng(cd/paper['ue_icon'])
        pickup=it.get('world_mesh')
        if not pickup:cond.append('world_mesh')
        aliases[k].update([k,plan,paper['craft_recipe'],e['id'],it['ue_icon']])
        if design:aliases[k].update([design,'set_'+design])
        for entry in art+[x for d in variants.values() for x in d['links']]:
            aliases[k].add(package(entry['asset']))
        rows[k]=dict(name=it['name'],slot=slot,slot_index=slots[slot],section=section,variant=variants,fit_errors=fault,
            item=it,icon=icon,paper_icon=plan_icon,art=art,designs=groups[k],recipe_section=status,recipe=e,plan=plan,paper=paper,checks=tests,use_errors=cond)
    byname=defaultdict(set)
    for k,names in aliases.items():
        for n in names:byname[n.lower()].add(k)
    code=re.compile(r'(?<![A-Za-z0-9_])(?:'+ '|'.join(map(re.escape,sorted((s for s in byname if '/' not in s),key=len,reverse=True))) +r')(?![A-Za-z0-9_])',re.I)
    path=re.compile(r'/Game/[a-z0-9_/-]+|Icons/[a-z0-9_./-]+\.png',re.I)
    routes=defaultdict(list);hitmap=defaultdict(list)
    generic=re.compile(r'armorSet|SetBonusDesc|equipSlot|[Mm]odular[Oo]utfit|first_person_overlay|player_body\.json|head_equipment|world_mesh|world_material|ue_equipment_icon_mesh|ue_icon|TacticalPlans::|Tailoring|[Bb]ackpackCapacity|[Ee]quipped\(|[Oo]utfit[Mm]esh|[Gg]love[s]?Mesh|[Ss]hirt[Mm]esh|[Hh]elmet[Mm]esh|[Ee]quipment[Ff]olio|WornEquipment|EquippedItems|[Gg]etEquipment|[Ee]quip[Mm]entSlot|[Ee]quipment[Mm]aintenance|[Ee]nhancementLevel|[Aa]ppearance[Ll]oadout|[Ee]quipment[Bb]onuses|[Ee]quipment[Aa]ppearance|[Ee]quip[Pp]rofile|[Ee]quipment[Dd]ata|[Ee]quipment[Ii]tem')
    scanned=Counter()
    for start in ('Content/ColdSteelData','Source','Config','Plugins'):
        for file in sorted((root/start).rglob('*')):
            if file.suffix.lower() not in {'.cpp','.h','.hpp','.inl','.cs','.json','.ini','.csv','.usf','.ush','.uplugin'} or {'Intermediate','Binaries','ThirdParty','Saved'}.intersection(file.parts):continue
            p=relative(file)
            text=file.read_text('utf-8-sig',errors='replace')
            scanned[start]+=1; found=False
            if file.suffix.lower()=='.json' and start=='Content/ColdSteelData':
                try:d=json.loads(text)
                except Exception as er:raise RuntimeError(file) from er
                for addr,st,key in walk(d):
                    token=package(st) if st.startswith('/Game/') else st
                    matches={token.lower()} if token.lower() in byname else set()
                    if not matches and ('ue_' in st or 'tailor_' in st or 'set_' in st):
                        matches={m.lower()for m in code.findall(st)}
                    for nm in matches:
                        for k in byname[nm]:
                            hitmap[k].append([p,addr,key,nm])
                        found=True
            else:
                for line,s in enumerate(text.splitlines(),1):
                    if generic.search(s):
                        routes[p].append([line,s.strip()])
                        found=True
                    for nm in {m.lower() for m in code.findall(s)+path.findall(s)}:
                        if nm in byname:
                            for k in byname[nm]:hitmap[k].append([p,line,nm,s.strip()])
                            found=True
            if found:files[p]=sha(file)
    for k,r in rows.items():
        r['references']=hitmap[k]
        save(dest/'items'/(k+'.json'),r)
    save(dest/'generic.json',routes)
    save(dest/'sources.json',dict(scanned=scanned,inputs=files))
    save(dest/'summary.json',{k:dict(use=v['use_errors'],fit=v['fit_errors'],citations=len(v['references']),links=sum(len(x['links'])for x in v['variant'].values()))for k,v in rows.items()})
    print('scanned',scanned,'files with references',len(files),'routes',len(routes),'links',sum(map(len,hitmap.values())))
    print('issues',[(k,v['use_errors'],v['fit_errors'][:1]) for k,v in rows.items() if v['use_errors'] or v['fit_errors']][:15])
if __name__=='__main__':collect(root/'Work/WearCloseout_01a2cd38'/sys.argv[1])
