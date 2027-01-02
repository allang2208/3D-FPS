"""Pure, isolated authoring pass. The parent supplies a measured source inventory via stdin."""
import sys,os,math,re,ast,io,json,hashlib,base64,collections
from pathlib import Path
from PIL import Image,PngImagePlugin
CD='F/Content/ColdSteelData/'
SK='Source/FPSGAME/Skills/'
NORMAL='F/ArtProduction/SkillIconsNormalize_20261223/backup_sha256.json'
SELECT='SourceAssets/SkillIconUnified20261013/Selected/'
ROOT=Path.cwd().resolve()
OUT=ROOT/'Products'
OPENED=set()
def need(test,what):
    if not test:raise ValueError(what)
def digest(x):return hashlib.sha256(x).hexdigest()
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def audit(event,args):
    if event in ('subprocess.Popen','os.system','socket.connect','os.startfile','os.remove','os.rename'):raise RuntimeError(event)
    if event=='open' and isinstance(args[0],(str,bytes)):
        q=Path(os.fsdecode(args[0])).resolve()
        if q.is_relative_to(ROOT):OPENED.add(q.relative_to(ROOT).as_posix())
        elif not q.is_relative_to(Path(sys.base_prefix))or len(args)>1 and str(args[1]).startswith(('a','x','w')):raise PermissionError(q)
def save(p,x):
    need(p.resolve().is_relative_to(ROOT),p)
    p.parent.mkdir(exist_ok=True,parents=True)
    with p.open('x',encoding='utf8',newline='\n')as f:json.dump(x,f,ensure_ascii=False,sort_keys=True,indent=1,allow_nan=False)
    need(json.loads(p.read_bytes())==x,p)
def source_text(name):return INPUT['sources'][SK+name]
def without_comments(text):
    return re.sub(r'//[^\n]*|/\*.*?\*/',lambda m:'\n'*m[0].count('\n'),text,flags=re.S)
def number(s):return float(s.strip().removesuffix('f'))
def asset_from_text(text):return text.split('.')[0]
def loc(name,pos,body):
    return dict(source=name,line=1+body.count('\n',0,pos))
def usd(text,pattern,name):
    m=re.search(pattern,text,re.S)
    need(m,name)
    return m
def raw(path):
    b=base64.b64decode(INPUT['images'][path],validate=True)
    need(digest(b)==BANK[path]['sha256'],path)
    return b
def image(b):
    with Image.open(io.BytesIO(b),formats=['PNG'])as a:return a.convert('RGBA')
def code_marks():
    labels={};by_file={}
    for p,text in INPUT['sources'].items():
        if not p.startswith('Source/'):continue
        txt=without_comments(text)
        rows=[]
        for found in re.finditer(r'\b([A-Za-z_][A-Za-z_0-9]*::[A-Za-z_][A-Za-z_0-9]*)\s*\([^;{}]*\)\s*(?:const\s*)?\{',txt):
            i=found[1]
            if i.startswith(('FMath::','FVector::','FString::')):continue
            line=1+txt.count('\n',0,found.start())
            rows.append([line,i])
            labels.setdefault(i,[]).append(dict(file=p,line=line))
        by_file[p]=rows
    return labels,by_file
def make_art_sources():
    choices={}
    for name,text in INPUT['sources'].items():
        if '/Icons/make_' in name and name.endswith('_spec_icons.py'):
            assignments={n.targets[0].id:n.value for n in ast.parse(text).body if isinstance(n,ast.Assign)and isinstance(n.targets[0],ast.Name)}
            if 'SHEETS'not in assignments or 'SPEC_MAP'not in assignments:continue
            pool=assignments['SHEETS']
            sheets={col.value:row.elts[1].right.value for col,row in zip(pool.keys,pool.values)}
            for item in ast.literal_eval(assignments['SPEC_MAP']):
                rel,k,col,row,*options=item
                p=(Path(name).parent/'Raw'/sheets[k]).as_posix()
                fn=Path(rel).stem
                choices[fn]=dict(script=name,sheet=p,available=p in BANK,grid=[2,2],cell=[col,row],recipe_args=options)
        if name.endswith('/build_sanctuary_domain_icons.py'):
            for fn,s,c,r,margin,ref in re.findall(r'\("(\w+)\.png",\s*slice_quad\(sheet_(\w),\s*(\d+),\s*(\d+),\s*([\d.]+)\),\s*(REF_SPEC_\w+)\)',text):
                choices[fn]=dict(script=name,sheet_label=s,grid=[2,2],cell=[int(c),int(r)],crop=float(margin),frame=ref,available=False)
    return choices
def icon_info(path):
    b=raw(path);img=image(b);meta=dict(path=path,size=list(img.size),sha256=digest(b),pixels=digest(img.tobytes()))
    package=path[:-4]+'.uasset'
    if package in BANK:
        hdr=INPUT['headers'][package]
        meta['package']=dict(asset='/Game/'+package.removeprefix('F/Content/').removesuffix('.uasset'),sha256=BANK[package]['sha256'],texture=hdr.get('class','unknown'))
        references=[s['md5']for s in hdr.get('import',[])]
        meta['package']['import_matches']=hashlib.md5(b).hexdigest()in references if references else None
    else:meta['package']=None
    return meta,img
def primary_from_selected(path,whole=False):
    name=Path(path).name;source=SELECT+name
    if source not in BANK:return None
    original=raw(source)
    rec=next(v for v in INPUT['tables'][NORMAL]['files']if v['rel']==name)
    need(rec['orig_sha256']==digest(original) and rec['new_dims']==[256,256],name)
    pic=image(original)
    need(list(pic.size)==rec['orig_dims'],name)
    target=OUT/'Icons'/name
    target.parent.mkdir(exist_ok=True,parents=True)
    with target.open('xb')as f:pic.resize((256,256),Image.Resampling.LANCZOS).save(f,'PNG',optimize=True)
    baked=target.read_bytes()
    need(digest(baked)==rec['new_sha256']==BANK[path]['sha256']and baked==raw(path),name)
    profile,_=icon_info(path)
    if whole:need(profile['package']and profile['package']['import_matches']is True,name)
    return dict(source=source,source_sha256=digest(original),original_size=rec['orig_dims'],resize='RGBA LANCZOS 256 optimize',product=target.relative_to(ROOT).as_posix(),**profile)
def icon_catalog():
    recipe={v['file']:v for v in INPUT['tables']['SourceAssets/SkillIconUnified20261013/manifest.json']['icons']}
    choices={n:v for n,v in SKILLS.items()if n in MAGIC and SELECT+Path(v['icon']).name in BANK}
    need(len(choices)==11,'11 pre-normalization primary icons')
    output={}
    for n,v in choices.items():
        name=Path(v['icon']).name
        item=primary_from_selected(CD+v['icon'],True)
        need(recipe[name]['id']==n,(n,name,recipe.get(name)))
        output[n]=dict(recipe=recipe[name],**item)
    save(OUT/'production.json',output)
    return dict(icons=output,totals=dict(required=11,normalized=len(output),matching_texture_imports=sum(x['package']['import_matches']for x in output.values())),exclusions=['Skills and weapons outside the eleven accepted IDs are not inputs.','No historical pre-change file or import cache is used.'])
def atlas(n,skill,spec):
    sources=make_art_sources();main=CD+skill['icon']
    atlasitems=[('skill.'+n,main)]+[('specialization.'+q['id'],CD+q['icon'])for q in spec['nodes']]
    page=Image.new('RGBA',(3*256,3*256));items={}
    for i,(label,path)in enumerate(atlasitems):
        item,im=icon_info(path);need(im.size==(256,256),path)
        x,y=i%3*256,i//3*256
        page.paste(im,(x,y))
        item.update(rect=[x,y,256,256],uv=[x/768,y/768,(x+256)/768,(y+256)/768])
        if i:
            original=sources.get(Path(path).stem)
            need(original is not None,(label,'undocumented specialization recipe',path))
            item['original_composition']=original
        items[label]=item
    target=OUT/'Icons'/(n+'_layers.png');target.parent.mkdir(exist_ok=True,parents=True)
    with target.open('xb')as f:page.save(f,'PNG',compress_level=5)
    fresh=image(target.read_bytes())
    for row in items.values():
        x,y,w,h=row['rect']
        need(digest(fresh.crop((x,y,x+w,y+h)).tobytes())==row['pixels'],row['path'])
    return dict(atlas=target.relative_to(ROOT).as_posix(),sha256=sha(target),size=list(page.size),tiles=items,
                derived_from='Final PNG layers. This operation does not regenerate original concepts or archived image-generation sheets.')
def spec_graph(n,src,methods):
    spec=src['specializations'][n]
    nodes={v['id']:v for v in spec['nodes']}
    need(len(nodes)==len(spec['nodes'])and len(nodes)==(8 if n in {'stormDomain','sanctuaryDomain'}else 7),n)
    links={};unlocks={};choices={};total=0;compiled={};rows={}
    for k,row in nodes.items():
        cost=row['cost'];limit=row['maxRank'];need(1<=cost<=20 and 1<=limit<=20,k)
        group=row.get('exclusiveGroup')
        if group:choices.setdefault(group,[]).append(k)
        else:total+=limit*cost
        reqs=[];parents=[]
        for r in row['requires']:
            if 'pointsInvested'in r:reqs.append({'op':'points','minimum':r['pointsInvested']});continue
            refs=r.get('anyOf')or[r['skill']]
            need(all(x in nodes and r.get('level',1)<=nodes[x]['maxRank']for x in refs),[n,k,r])
            reqs.append(dict(op='any'if 'anyOf'in r else'node',ids=refs,minimum=r.get('level',1)))
            parents+=refs
            for name in refs:unlocks.setdefault(name,[]).append(k)
        links[k]=sorted(set(parents))
        rows.setdefault(row['row'],[]).append(k)
        references=[];stat_refs=[]
        for p,lines in methods.items():
            if 'Review'in p or 'Commandlet'in p:continue
            body=without_comments(INPUT['sources'][p])
            for lookup,bucket in ((k,references),(row['effect']['stat'],stat_refs)):
                for m in re.finditer(r'"'+re.escape(lookup)+r'"',body):
                    nr=body.count('\n',0,m.start())+1
                    nearby=next((method for line,method in reversed(lines)if line<=nr),None)
                    bucket.append(dict(source=p,line=nr,nearby_method=nearby))
        need(references or stat_refs,(n,k,'no remaining literal or stat reference'))
        stat=row['effect']
        factor=stat['perRank'] if stat.get('implemented')else 0
        compiled[k]=dict(node=row,conditions=reqs,rank_costs=[cost*i for i in range(limit+1)],
            code_literals=references,stat_literals=stat_refs,learned_specstat_contributions=[round(factor*i,9) for i in range(limit+1)])
    for names in choices.values():
        total+=max(nodes[k]['cost']*nodes[k]['maxRank']for k in names)
    order=[];pending=set(nodes)
    while pending:
        ready=sorted(k for k in pending if set(links[k])<=set(order))
        need(ready,(n,pending))
        order.extend(ready);pending.difference_update(ready)
    inherited={}
    for child,info in src['specializations'].items():
        source=info.get('inherit',{})
        if source.get('from')!=n:continue
        inherited[child]=dict(rule=source,coefficients={name:[round(source['scale']*v,9) for v in compiled[name]['learned_specstat_contributions']] for name in source['nodes']})
    cost_model=source_text('ColdSteelSkillTree.cpp')
    need('NodeCost = N.MaxRank * N.Cost'in cost_model and 'N.PerRank * SpecRank(P, Skill, N.Id)' in cost_model,'refresh stat model')
    root=dict(skill=n,title=spec['title'],columns=spec['columns'],rows=spec['rows'],row_nodes=rows,prerequisites=src['skills'][n]['requires'],
      inherited_by=inherited,unit_note='Per-rank contributions apply to learned SpecStat only. Conditions and nonlinear effects stay in the original node parameters.',
      cost_with_exclusive_max=total,group_choices=choices,rank_order=order,children=unlocks,ranks=compiled,metadata={k:v for k,v in spec.items()if k not in ('nodes','columns','rows','title')})
    recovered={**root['metadata'],**{k:root[k]for k in ('title','rows','columns')},'nodes':[compiled[r['id']]['node']for r in spec['nodes']]}
    need(recovered==spec,n)
    save(OUT/'specialization.json',root)
    return root

# Paths are associated by source branch. A package merely sharing a folder is never
# taken as proof that it is requested by this spell.
ARRAYS={'fireTornado':('FireTornadoAssets.h','List'),'blizzard':('FPSBlizzardZone.cpp','Paths'),
        'absoluteZero':('FPSAbsoluteZeroNova.cpp','Paths'),'thunderJudgment':('FPSThunderJudgmentZone.cpp','Paths')}
HEADERS={'iceArmor':('IceArmorTypes.h','IceArmorAssets'),'flameArmor':('FlameArmorAssets.h','FlameArmorAssets'),
 'lightningHaste':('LightningHasteTypes.h','LightningHasteAssets'),'meteor':('MeteorAssets.h','MeteorSpellAssets'),
 'dragonBreath':('DragonBreathAudioAssets.h','DragonBreathAudio'),'sanctuaryDomain':('SanctuaryDomainTypes.h','SanctuaryDomainAssets')}
TOKEN=re.compile(r'TEXT\s*\(\s*"(?P<path>/(?:Game|Engine)/[^"]+)"\s*\)|\b(?P<name>(?:FrostSurfaceMesh|IceArmorAssets|FlameArmorAssets|LightningHasteAssets|MeteorSpellAssets|DragonBreathAudio|SanctuaryDomainAssets)::\w+)')
def namespace(body):
    found={}
    pattern=r'const\s+TCHAR\s*\*\s*(\w+)\s*=\s*(?:TEXT\s*\(\s*"([^"]+)"\s*\)|(\w+))\s*;'
    for m in re.finditer(pattern,body):
        prop,literal,reused=m.groups()
        if reused and reused not in found:continue
        value=asset_from_text(literal) if literal else found[reused][0]
        found[prop]=(value,reused,1+body.count('\n',0,m.start()))
    return found
def import_index():
    rawmap=collections.defaultdict(list)
    for n,meta in BANK.items():
        if meta.get('import_md5'):rawmap[meta['import_md5']].append(n)
    return rawmap
def preload(n):
    freeze=INPUT['ice_symbols']
    if n=='absoluteZero':
        original=namespace(without_comments(source_text('FPSFrostSurfaceMesh.h')))
        need(all(original[k][0]==v for k,v in freeze.items()),'refresh ice donor references')
    symbols={'FrostSurfaceMesh::'+k:dict(path=v,owner=INPUT['ice_owner'],header=SK+'FPSFrostSurfaceMesh.h')for k,v in freeze.items()}
    arrays={}
    if n in HEADERS:
        header,title=HEADERS[n]
        code=without_comments(source_text(header))
        for name,(path,base,i)in namespace(code).items():
            symbols[title+'::'+name]=dict(path=path,source=SK+header,line=i,alias=base)
        for key in ('Visuals','Shells'):
            q=re.search(r'\b'+key+r'\[\]\s*=\s*\{([^}]*)\}',code)
            if q:
                rows=[]
                for atom in q[1].split(','):
                    atom=atom.strip()
                    if not atom:continue
                    lit=TOKEN.fullmatch(atom)
                    if lit and lit['path']:
                        rows.append(dict(path=asset_from_text(lit['path']),source=SK+header,line=1+code.count('\n',0,q.start(1)+q[1].find(atom))))
                    else:
                        v=title+'::'+atom
                        rows.append(dict(**symbols[v],symbol=v))
                arrays[title+'::'+key]=rows
    def extract(text,body,file,offset):
        r=[]
        for m in TOKEN.finditer(text):
            at=loc(SK+file,offset+m.start(),body)
            if m['path']:
                r.append(dict(path=asset_from_text(m['path']),use=at));continue
            sym=m['name']
            if sym in arrays:
                for j,row in enumerate(arrays[sym]):
                    r.append(dict(**row,array=sym,index=j,use=at))
            else:
                need(sym in symbols,(sym,n))
                r.append(dict(**symbols[sym],symbol=sym,use=at))
        return r
    p='PlayerSkillAssets.cpp';source=without_comments(source_text(p))
    start=usd(source,r'(?m)^    if\s*\(Skill\s*==\s*TEXT\("'+n+r'"\)\s*\)',n)
    end=re.search(r'(?m)^    (?:if\s*\(|const bool bSwordSkill)',source[start.end():])
    need(end,n)
    code=source[start.end():start.end()+end.start()]
    home=loc(SK+p,start.start(),source)
    if n in ARRAYS:
        file,arr=ARRAYS[n]
        need('AssetPaths()'in code and 'AssetCount'in code,n)
        body=without_comments(source_text(file))
        part=usd(body,arr+r'\s*\[AssetCount\]\s*=\s*\{(.*?)\}\s*;',file)
        header=source_text(Path(file).stem+'.h')
        count=int(usd(header,r'AssetCount\s*=\s*(\d+)',file)[1])
        items=extract(part[1],body,file,part.start(1))
        need(len(items)==count,(file,len(items),count))
    else:items=extract(code,source,p,start.end())
    need(items,('empty preparation',n))
    return dict(preload=home,ordered_bindings=items,distinct=list(dict.fromkeys(r['path']for r in items)),constant_bindings={s:v for s,v in symbols.items()if any(b.get('symbol')==s for b in items)})
def source_bindings(n,assets,method_map):
    references=collections.defaultdict(list);source_only={}
    active=set(assets['distinct'])
    for p,methods in method_map.items():
        if p.endswith(('PlayerSkillAssets.cpp','ColdSteelMagicQuickCast.cpp','ColdSteelMagicQuickCast.h'))or 'Review'in p or 'Probe'in p or 'Diagnosis'in p:continue
        txt=without_comments(INPUT['sources'][p])
        for m in TOKEN.finditer(txt):
            token=m['name']
            if token:
                if token not in assets['constant_bindings']:continue
                path=assets['constant_bindings'][token]['path']
            else:path=asset_from_text(m['path'])
            if '%'in path:continue
            locinfo=loc(p,m.start(),txt)
            if path in active:
                method=next((k for row,k in reversed(methods)if row<=locinfo['line']),None)
                references[path].append(dict(**locinfo,nearby_method=method,symbol=token))
            elif path.startswith('/Game/'):
                source_only.setdefault(path,[]).append(locinfo)
    return dict(references),source_only
def fn_metadata(kind,asset_name):
    support=[]
    for source,txt in INPUT['sources'].items():
        if source.endswith(('.py','.hlsl','.ush','.usf')) and asset_name in txt:
            support.append(dict(source=source,line=1+txt.count('\n',0,txt.index(asset_name))))
    return support
def asset_index(n,assets,methods):
    references,context=source_bindings(n,assets,methods)
    rawmap=import_index();refs={};handoff=[]
    for item in assets['distinct']:
        name=item.rsplit('/',1)[-1]
        if item.startswith('/Engine/'):
            refs[item]=dict(kind='engine',input='Engine Content');continue
        key='F/Content/'+item.removeprefix('/Game/')+'.uasset'
        owners=[];m=INPUT['headers'].get(key,{})
        for old in m.get('import',[]):
            owners+=rawmap.get(old['md5'],[])
        found=key in BANK
        if not found:handoff.append(item)
        refs[item]=dict(kind=m.get('class')or name.partition('_')[0],package=key if found else None,
            ownership='registered_input' if found else 'external_reference',sha256=BANK[key]['sha256'] if found else None,
            tagged=m,matched_imports=sorted(set(owners)),recipe_mentions=fn_metadata('asset',name),
            code_occurrences=references.get(item,[]))
    notes=dict(shared_lookup='FX-SPELL-R01',outside_registered_package_roots=handoff,
       qualifier='Preload references and their constant expansions preserve order. Other paths in shared code are context only, not automatically bound.')
    cross={'/Game/Skills/FireMagic20260921/':'MG-METEOR-R01','/Game/Skills/AbsoluteZero/':'MG-ABSOLUTEZERO-R01',
           '/Game/Skills/Blizzard/':'MG-BLIZZARD-R01','/Game/Skills/ElectricMagic/':'MG-STORMDOMAIN-R01',
           '/Game/Weapons/ThunderGodHammer20261028/':'WP-HM03-R01'}
    for item in handoff:
        refs[item]['supply_route']=next((v for k,v in cross.items()if item.startswith(k)),'FX-SPELL-R01')
    return dict(**assets,metadata=refs,other_literal_paths_in_branch_sources=context,boundary=notes)
def authors():
    srcs={};controls=[];archives=[];excluded=[]
    for k,record in BANK.items():
        file=Path(k)
        if k.startswith('F/Content/'):continue
        if k.startswith('Source/'):continue
        if k.startswith('F/ArtProduction/')and not k.endswith('.json'):continue
        if file.suffix in ('.py','.ps1','.hlsl','.ush','.usf'):
            if re.search(r'(?:^|_)(?:audit|verify|qa|review|capture|probe|check|test|diagnos\w*)\b',file.stem.replace('_',' '),re.I):excluded.append(k)
            else:controls.append(k)
        elif file.suffix=='.json':archives.append(k)
        else:srcs.setdefault(file.parent.as_posix(),[]).append([file.name,record['sha256'],record['bytes']])
    return dict(materials_and_sources=srcs,tools=sorted(controls),source_metadata=sorted(archives),review_tools_not_invoked=sorted(excluded),
         rule='Author files and generator inputs are retained as provenance. A named historical path alone does not establish an active runtime binding.')
def route_graph(n):
    src=INPUT['tables'][CD+'skill-tree.json'];nodes=src['skills']
    ancestors={};visiting=set()
    def visit(v):
        need(v in nodes and v not in visiting,(n,v))
        if v in ancestors:return
        visiting.add(v)
        for row in nodes[v]['requires']:
            for match in row.get('anyOf',([row['skill']]if 'skill'in row else[])):visit(match)
        visiting.remove(v);ancestors[v]=nodes[v]
    visit(n)
    uses={k:spec['requires']for k,spec in nodes.items()if any(n==z.get('skill')or n in z.get('anyOf',[])for z in spec['requires'])}
    branch=nodes[n]['branch'];col=nodes[n]['column']
    return dict(group=next(t for t in src['groups']if t['id']=='magic'),branch=src['branches'][branch],column=src['columns'][col],
             active=nodes[n]['active'],prerequisites_and_self=ancestors,unlocks=uses)
def code_routes(n,method_map):
    cast=SK+'PlayerSkillAssets.cpp'
    result={}
    for file,methods in method_map.items():
        if file==cast:continue
        txt=without_comments(INPUT['sources'][file])
        names=[dict(line=i,method=name)for i,name in methods if re.search('Activate|Input|Trigger|Cast|Fireball|Skill|Schedule|Release|Attack|Damage|Audio|Rep|OnHit|Resolve|Simulate|Preload|Gather|Notify|Visual|Light|Spawn|Defer|Update|Placement|Ice|Launch|Storm|Thunder|Create|Impact|Recover|Present|Start|Stop|Target|Load|Sound|Transport|Death|Flame|Play|Buff|Aim|Hold|Preview|Melt',name)]
        mentions=[1+txt.count('\n',0,q.start())for q in re.finditer('"'+re.escape(n)+'"',txt)] if n else[]
        if names or mentions:result[file]=dict(entrypoints=names,literal_skill_ids=mentions)
    return result

def motion():
    txt=without_comments(source_text('FireballCastMotion.h'))
    keys={}
    for phase,block in re.findall(r'\b(GatherKeys|PushKeys|ReturnKeys)\[\]\s*=\s*\{(.*?)\};',txt,re.S):
        keys[phase]=[[number(i)for i in triple.split(',')]for triple in re.findall(r'\{([^}]*)\}',block)]
    need(len(keys)==3,'phase arrays')
    constants={name:number(value)for name,value in re.findall(r'constexpr float (\w+)=([.0-9f]+);',txt)}
    need('ImpactDuration'in constants and 'ReleaseTotalSeconds'in constants and '16*U*U*(1-U)*(1-U)'in txt,'changed curve')
    pose=INPUT['tables'][CD+'Skills/fireball_hand_pose.json']
    def ease(x):
        x=max(0,min(1,x));return x*x*x*(x*(x*6-15)+10)
    def hermite(rows,t):
        if t<=rows[0][0]:return rows[0][1]
        for (a,x,u),(b,y,v) in zip(rows,rows[1:]):
            if t<b:
                d=b-a;k=(t-a)/d
                return (2*k**3-3*k**2+1)*x+(k**3-2*k**2+k)*d*u+(-2*k**3+3*k**2)*y+(k**3-k**2)*d*v
        return rows[-1][1]
    def vec(x):return [round(q,7)for q in x]
    def interp(a,b,x):return [r*(1-x)+v*x for r,v in zip(pose[a],pose[b])]
    def push(t,detached):
        fraction=hermite(keys['PushKeys'],t);x=max(0,min(1,fraction));bend=16*x*x*(1-x)*(1-x)
        wrist=interp('windup_wrist'if detached else'gather_wrist','release_wrist',fraction)
        wrist[1]-=.8*bend;wrist[2]-=1.4*bend
        pivot=.48 if detached else 0.
        return vec([t,fraction,pivot+(1-pivot)*ease((t-.1)/.9),*wrist,*interp('shoulder','release_shoulder',fraction),*interp('elbow_pole','release_elbow_pole',fraction)])
    def recoil(t):
        fade=ease(t/constants['ImpactAttackSeconds'])*(1-ease(t/constants['ImpactDuration']))
        a=2*math.pi*constants['ImpactFrequencyHz']*t
        return vec((t,-constants['ImpactRecoilCM']*math.sin(a)*fade,constants['ImpactLateralCM']*math.sin(a*1.5)*fade,constants['ImpactLiftCM']*math.sin(a)*fade))
    offsets=usd(txt,r'FVector\(0,(-[\d.]+f),(-[\d.]+f)\)\*ArcWeight','release arc')
    need([number(v)for v in offsets.groups()]==[-.8,-1.4]and 'Detached?.48f:0.f'in txt,'update release palm')
    samples={k:[vec([t,hermite(v,t)])for t in (i*v[-1][0]/100 for i in range(101))]for k,v in keys.items()}
    for ph,v in keys.items():
        need(all(abs(hermite(v,t)-u)<1e-7 for t,u,s in v),ph)
    data=dict(source=SK+'FireballCastMotion.h',pose=pose,controls=keys,constants=constants,
        normalized_samples=samples,release_columns=['contact_clock','push','palm','wrist_x','wrist_y','wrist_z','shoulder_x','shoulder_y','shoulder_z','pole_x','pole_y','pole_z'],
        attached=[push(j/100,False) for j in range(171)],detached=[push(j/100,True)for j in range(171)],
        impact_seconds_and_xyz=[recoil(j*constants['ImpactDuration']/100)for j in range(101)],
        scope='Camera-space authoring samples. Contact clock is not seconds. Dynamic grip, live IK and quaternion correction remain runtime inputs.')
    save(OUT/'gesture_curves.json',data)
    return {'constants':constants,'hermite':keys,'control_file':'Products/gesture_curves.json','columns':data['release_columns'],'digits':sorted(pose['digits'])}
def cast_graph():
    labels,methods=code_marks()
    gesture=motion();phases={}
    txt=without_comments(source_text('FPSStaffCasting.cpp'))
    for m in re.finditer(r'case\s+EFireballHandPhase::(\w+)\s*:(.*?)(?=case\s+EFireballHandPhase::|\bdefault\s*:)',txt,re.S):
        phases[m[1]]=dict(line=1+txt.count('\n',0,m.start()),commands=re.findall(r'\b(?:StaffCastMotion|StaffChargeFlow)::\w+',m[2]))
    need({'Raising','Releasing','Recovering','ReadyingRelease'}<=set(phases),'staff route')
    byhost={}
    for f in methods:
        text=without_comments(INPUT['sources'][f])
        anchors=[]
        for j,line in enumerate(text.splitlines(),1):
            if re.search(r'(?:Gesture|CastOrigin|CastSpeed|HandPhase|OnRep_|Spellbook|StaffChargeFlow|StaffCastMotion|PowerFist|FingerWeight|MagicWheel)',line):
                matches=sorted(set(re.findall(r'\w*(?:Gesture|CastOrigin|CastSpeed|HandPhase|OnRep_|Spellbook|StaffChargeFlow|StaffCastMotion|PowerFist|FingerWeight|MagicWheel)\w*',line)))
                anchors.append([j,matches])
        if anchors:byhost[f]=anchors
    lineage=authors();preload={}
    for key in MAGIC:
        entry=SKILLS[key]
        preload[key]=dict(branch=TREE['skills'][key]['branch'],requires_staff_on_table=entry.get('requiresStaff'),route='MG-'+key.upper()+'-R01')
    circles={}
    for p,text in INPUT['sources'].items():
        if not(p.endswith('.py')and re.search('arcane_circle|magic_circle',p,re.I)):continue
        markers=[]
        for j,line in enumerate(text.splitlines(),1):
            if re.search(r'/(?:Game|Engine)/|\.png|\.tga',line):
                tokens=re.findall(r"""['"]([^'"\n]*(?:/Game/|/Engine/|\.png|\.tga)[^'"\n]*)['"]""",line)
                if tokens:markers.append([j,tokens])
        circles[p]=markers
    save(OUT/'cast_routes.json',dict(ordered_staff_phases=phases,code_calls=byhost,hosts=preload,magic_circle_sources=circles))
    return dict(totals=dict(spells=len(preload),staff_phases=len(phases),authoring_samples=3*101+2*171+101),gesture=gesture,staff_phases=phases,
                route_owner=preload,host_sources=sorted(byhost),circle_recipes=sorted(circles),authoring=lineage,
                source_entrypoints=code_routes('',methods),exclusions=['Weapon and book geometry are maintained in the equipment editions.','World-space target poses and multiplayer evaluation are not baked into the gesture tables.'])
def spell(n):
    skill=SKILLS[n];spec=TREE['specializations'][n]
    need(TREE['skills'][n]['kind']=='magic'and TREE['skills'][n]['active'],n)
    methods=code_marks()[1]
    graph=spec_graph(n,TREE,methods)
    overlay=asset_index(n,preload(n),methods)
    save(OUT/'preparation.json',overlay)
    icons=atlas(n,skill,spec);icon=primary_from_selected(CD+skill['icon'])
    save(OUT/'icons.json',icons)
    route=route_graph(n);sources=authors()
    inventory=dict(skill=n,profile=skill,unlocks=route,tree=TREE['skills'][n],specialization=spec)
    save(OUT/'profile.json',inventory)
    prompts=[]
    if not icon:prompts.append('Current approved main PNG retained. No regeneration from an earlier private concept is assumed.')
    if n=='iceWall':
        protected=sorted(k for k in BANK if '/ImportedReference/'in k and k.endswith('_basecolor.png'))
        need(len(protected)==10,'ten imported reference colors')
        prompts.append('Preserve all ten FabIceV3 source PNGs. Their historical UE source packages are absent at the old import paths.')
    if n=='sanctuaryDomain':prompts.append('The main image and eight specialization PNGs are authoritative. No standalone UE texture or unavailable private authoring sheet is inferred.')
    if n in ('stormDomain','lightningStrike'):prompts.append('Specialization slots use the approved PNG sources. No standalone UE import is asserted for missing packages.')
    if n=='flameArmor':prompts.append('Body, hammer and generic weapon stay separate. Sword and arrow reuse Weapon with their own attachment code.')
    if n=='meteor':prompts.append('Preserve V1 rock, V5 impact sound, R8 presentation, aim material and shared fireball shockwave.')
    if n=='blizzard':prompts.append('TyphoonV6 zone and RollingV1 gather cloud are distinct roles. Preserve older sound and frozen-material inputs.')
    if n=='absoluteZero':prompts.append('Ice family surface lookup is shared. Regenerate the constant table if FPSFrostSurfaceMesh.h changes.')
    if n in ('stormDomain','sanctuaryDomain'):need(len(graph['group_choices'])==1,(n,'exclusive group'))
    return dict(totals=dict(spells=1,specializations=len(spec['nodes']),preload_slots=len(overlay['ordered_bindings']),distinct_paths=len(overlay['distinct']),
           unowned_paths=len(overlay['boundary']['outside_registered_package_roots']),icons=len(icons['tiles'])),
        skill=inventory,specialization_graph=graph,activation=dict(staff_flag_on_table=skill.get('requiresStaff'),gesture='MG-CAST-R01',routes=code_routes(n,methods)),
        primary_rebuilt=icon,icons=icons,preparation=overlay,authoring=sources,retained=prompts)
def main():
    global INPUT,BANK,TREE,SKILLS,MAGIC
    sys.addaudithook(audit)
    INPUT=json.loads(sys.stdin.buffer.read())
    BANK=INPUT['catalog'];TREE=INPUT['tables'][CD+'skill-tree.json'];SKILLS=INPUT['tables'][CD+'skills.json']
    MAGIC=[k for k,v in TREE['skills'].items()if v['kind']=='magic']
    need(len(MAGIC)==17 and sum(len(TREE['specializations'][k]['nodes'])for k in MAGIC)==121,'magic catalogue changed')
    OUT.mkdir()
    branch=INPUT['id']
    if branch=='MG-ICON-R01':result=icon_catalog()
    elif branch=='MG-CAST-R01':result=cast_graph()
    else:
        need(INPUT['skill'] in MAGIC and branch=='MG-'+INPUT['skill'].upper()+'-R01',branch)
        result=spell(INPUT['skill'])
    products={p.relative_to(ROOT).as_posix():sha(p)for p in OUT.rglob('*')if p.is_file()}
    result.update(id=branch,registered_scope=INPUT['scope'],schema=1,products=products,runtime_tested=False,
        source_keys='F/ = FPSGAMEData, other relative names = project root',
        data_tables=[dict(file=CD+name,sha256=BANK[CD+name]['sha256'])for name in ('skills.json','skill-tree.json')])
    save(ROOT/'result.json',result)
    save(ROOT/'reads.json',dict(reads=sorted(OPENED),source_inventory=sorted(BANK),external_access=False,mode='Isolated producer reads its inputs through stdin. Only output files and interpreter libraries can be opened.'))
if __name__=='__main__':main()
