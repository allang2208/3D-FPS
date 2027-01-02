"""Static UE call sites and explicit path generators. Direct package keys, aliases and
inferred format candidates remain separate. This is not a claim about live playback."""
from collections import defaultdict,Counter
from pathlib import Path
import ast,hashlib,json,re,struct,io,wave
from ue_meta import need
ASSET=r'/(?:Game|Engine|Niagara|NiagaraFluids)/[\w/%.+-]+'
TEXT=re.compile(r'TEXT\s*\(\s*"('+ASSET+r')"\s*\)')
PATH=re.compile(ASSET)
SYMBOL=re.compile(r'\b[A-Za-z_]\w*::[A-Za-z_]\w*\b')
def logical(obj):
    return obj.split('.',1)[0]
def stem(x):return x.rsplit('/',1)[-1]
def select(mapping,keys):return {k:mapping[k]for k in keys if k in mapping}
def clean(text):
    # Keep line numbers, string literals and preprocessor branches. Discard comments.
    return re.sub(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|//[^\n]*|/\*.*?\*/',
        lambda m:re.sub('[^\n]',' ',m[0])if m[0].startswith('/')else m[0],text,flags=re.S)
def functions(text):
    pattern=r'^\s*(?:[\w:<>,*&]+\s+){0,6}(\w+::\w+(?:::\w+)*|[A-Za-z_]\w+)\s*\([^;{}]*?\)\s*(?:const|override|final|\s)*\s*\{'
    markers={}
    for m in re.finditer(pattern,text,flags=re.M):
        name=m[1]
        if name in {'if','while','for','switch','else','catch','return','TEXT','check','ensure','do','static_assert'}:continue
        markers[text.count('\n',0,m.end()-1)+1]=name
    current=None;level=0;end=0
    for j,line in enumerate(text.splitlines(),1):
        if j in markers:current=markers[j];end=level
        if current:yield j,current
        plain=re.sub(r'"(?:\\.|[^"\\])*"','',line)
        level+=plain.count('{')-plain.count('}')
        if level<=end:current=None

def enums(files):
    """Extract literal asset definitions, aliases and ordered preload lists."""
    keys={};groups={};origin={}
    owner={}
    for fn,s in files.items():
        if not fn.endswith(('.h','ArcaneGlassShieldComponent.cpp')):continue
        heads=list(re.finditer(r'namespace\s+(\w+)\s*\{',s))
        for index,m in enumerate(heads):
            ns=m[1];section=s[m.end():heads[index+1].start() if index+1<len(heads) else len(s)]
            for x in re.finditer(r'(?:\bconst\s+)?TCHAR\s*\*\s*(?:const\s+)?(\w+)\s*=\s*(?:TEXT\s*\(\s*"([^"]+)"\s*\)|(\w+))\s*;',section):
                full=ns+'::'+x[1]
                if x[2]and x[2].startswith('/')and not x[2].endswith('/'):
                    keys[full]=logical(x[2]);origin[full]=[fn,s.count('\n',0,m.end()+x.start())+1]
                elif x[3]and ns+'::'+x[3]in keys:
                    keys[full]=keys[ns+'::'+x[3]];origin[full]=[fn,s.count('\n',0,m.end()+x.start())+1]
            for x in re.finditer(r'\bTCHAR\s*\*\s*(?:const\s+)?(\w+)\s*\[[^\]]*\]\s*=\s*\{([^{}]+)\}',section):
                owner[ns+'::'+x[1]]=(fn,ns,x[2])
    def values(raw,ns):
        slots=[]
        for word in raw.split(','):
            word=word.strip()
            if not word:continue
            m=PATH.search(word);k=word if '::' in word else ns+'::'+word
            if m:slots.append(logical(m[0]))
            elif k in keys:slots.append(keys[k])
            else:slots.append('?'+word)
        return slots
    for name,(fn,ns,arr) in owner.items():
        slots=values(arr,ns)
        if any(s.startswith('/')for s in slots):groups[name]=slots
    for fn,s in files.items():
        leaf=stem(fn)
        if leaf=='ElementalArrowTypes.h':
            raw=re.search(r'Assets\s*\(\s*\).*?for\s*\([^:]+:\s*\{([^}]+)\}',s,re.S)
            need(raw,leaf);groups['ElementalArrow::Assets']=values(raw[1],'ElementalArrow')
        if leaf=='MagicArrowRainTypes.h':
            root=re.search(r'\bRoot\s*=\s*TEXT\("([^"]+)"\)',s)[1]
            raw=re.search(r'\bNames\s*\[\]\s*=\s*\{([^}]+)\}',s,re.S)[1]
            names=re.findall(r'TEXT\("([^"]+)"\)',raw)
            need(len(names)==10,leaf)
            groups['MagicArrowRainAssets::Names']=[root+n for n in names]
            keys['MagicArrowRainAssets::Root']=root
            origin['MagicArrowRainAssets::Root']=[fn,s.count('\n',0,s.index(root))+1]
        if leaf in ('FPSBlizzardZone.cpp','FPSAbsoluteZeroNova.cpp','FPSThunderJudgmentZone.cpp','FireTornadoAssets.h'):
            match=re.search(r'\bPaths\s*\[[^\]]*\]\s*=\s*\{([^{}]+)\}',s,re.S)
            if not match:continue
            symbol={'FPSBlizzardZone.cpp':'AFPSBlizzardZone::ZoneAssetPaths','FPSAbsoluteZeroNova.cpp':'AFPSAbsoluteZeroNova::AssetPaths',
                    'FPSThunderJudgmentZone.cpp':'AFPSThunderJudgmentZone::AssetPaths','FireTornadoAssets.h':'AFPSFireTornado::AssetPaths'}[leaf]
            groups[symbol]=values(match[1],'')
    if 'FireTornadoAssets::List' in groups:
        flags=next(v for n,v in files.items()if n.endswith('FPSFireTornado.cpp'))
        need('return FireTornadoAssets::Paths()' in flags,'fire tornado routing')
        groups['AFPSFireTornado::AssetPaths']=groups['FireTornadoAssets::List']
        groups['FireTornadoAssets::Paths']=groups['FireTornadoAssets::List']
    return keys,origin,groups

def expand(fn,s,num,raw,available):
    # Include only well-defined, finite template expansions as certain.
    line=s.splitlines()[num-1];prior='\n'.join(s.splitlines()[max(0,num-8):num])
    template=logical(raw);result=[];confidence='derived'
    if '%02d'in template or template.endswith('Cast%d'):
        ranges=re.findall(r'\bI\s*=\s*(\d+)\s*;\s*I\s*<=\s*(\d+)',prior)
        if ranges:
            a,b=map(int,ranges[-1])
            if 0<=a<=b<=64:result=[template%i for i in range(a,b+1)]
    if stem(fn)=='FPSImpactFXSubsystem.cpp'and '/Impacts/'in template:
        if 'MI_ImpactMark_'in template or 'S_Impact_'in template:
            block=re.search(r'\bNames\s*\[\s*\]\s*=\s*\{([^{}]+)\}',s)[1]
            values=re.findall(r'TEXT\("([^"]+)"\)',block)
            need(len(values)==6,'Impact surface definitions')
            if 'S_Impact_'in template:
                maximum=int(re.search(r'\bI\s*=\s*0\s*;\s*I\s*<\s*(\d+)',prior)[1])
                result=[template%(name,i)for name in values for i in range(maximum)]
            else:result=[template%name for name in values]
        elif template.endswith('/%s'):
            values=re.findall(r'Name\s*:\s*\{([^{}]+)\}',prior)
            if values:result=[template%n for n in re.findall(r'TEXT\("([^"]+)"\)',values[-1])]
    if stem(fn)=='FPSHolyLightEffect.cpp' and '/HolyLight/'in template:
        result=[template%n for n in dict.fromkeys(re.findall(r'\bBind\(\w+,\s*TEXT\("([^"]+)"\)',s))]
    if not result:
        match=re.escape(template)
        match=re.sub(r'%0?\d*d',r'[0-9]+',match).replace('%s','[^/]+').replace('%c','[^/]')
        candidates=[s for s in available if re.fullmatch(match,s)]
        result=sorted(candidates);confidence='template-candidate'
    return result,confidence

def phase(path,line,func):
    if re.search(r'Preload|Preparation|Gather|ResolveAsset|Startup|Warmup|Precache',func,re.I):return 'prepare'
    if re.search('Fallback|Default|Backup',line):return 'fallback'
    name=stem(path)+' '+func
    for op,pat in [('preview','Telegraph|Preview|Aim|Boundary|Warning|MarkTarget|Indicator'),('charge','Charge|Gather|Prepare|Holding|Channel'),('release','Cast|Launch|Muzzle|Shot|FireRelease|Volley'),
                   ('travel','Trail|Flight|Projectile|Tracer|Arc|Beam|LightningChain'),('hit','Hit|Impact|Splash|Strike|Contact|Damage|Spark|Burst|Explosion|Landing|Shatter'),
                   ('ground','Scorch|Ground|Decal|Puddle|Stain|Sheet|Footprint'),('sustain','Loop|Burn|Zone|Domain|OverTime|Mist|Smoke|Aura|Buff|Armor|Shield|Heal'),
                   ('finish','End|Expire|Stop|Deactivate|Destroy|Death')]:
        if re.search(pat,name,re.I):return op
    return 'bind'
def binding(line):
    for token in ['FObjectFinder','StaticLoadObject','LoadObject','TryLoad','FSoftObjectPath','TSoftObjectPtr','PlayerSkillAssets::Resolve','ResolveObject','LoadSynchronous','AddSkillAsset','AssetPath','AddUnique','TEXT']:
        if token in line:return token
    return 'literal'
def gather(s,keys,arrays,expanded):
    """Preserve the order and implicit subgroups of Gather. Runtime conditions are source expressions."""
    start=s.index('void PlayerSkillAssets::Gather(')
    cut=s.find('const bool bSwordSkill',start)
    require=s[start:cut if cut!=-1 else len(s)]
    positions=list(re.finditer(r'if\s*\(\s*Skill\s*==\s*TEXT\s*\(\s*"([^"]+)"',require))
    prepared={}
    for ix,m in enumerate(positions):
        name=m[1]
        stop=positions[ix+1].start()if ix+1<len(positions)else len(require)
        section=require[m.start():stop]
        uses=[];via=[]
        for r in re.finditer(r'/(?:Game|Engine)/[\w/%.+-]+|\b\w+::\w+\b',section):
            v=r[0]
            if v in arrays:
                uses.extend(arrays[v]);via.append(v)
            elif v in keys and not keys[v].endswith('/'):uses.append(keys[v]);via.append(v)
            elif v.startswith('/'):uses.append(logical(v))
        if name=='magicArrowRain':
            for leaf in re.findall(r'MagicArrowRainAssets::Path\(TEXT\("([^"]+)"\)\)',section):
                uses.append(keys['MagicArrowRainAssets::Root']+leaf)
        conditions=re.findall(r'Skill\s*==\s*TEXT\("([^"]+)"\)',section.split('{')[0])
        for sel in conditions or [name]:
            prepared[sel]=dict(first_line=s.count('\n',0,start+m.start())+1,resources=list(dict.fromkeys(uses)),via=list(dict.fromkeys(via)))
    return prepared

def route_text(text,scope,package_keys):
    documents={n:clean(s)for n,s in sorted(text.items()) if n.endswith(('.h','.inl','.cpp'))}
    keys,origin,arrays=enums(documents)
    modules={};registries=defaultdict(list);index=defaultdict(list);runtime=defaultdict(set)
    literal_count=0
    for fn,s in documents.items():
        sites=[];templates=[];late=[];locations=dict(functions(s))
        def record(j,line,value,cert,role=None):
            if not value or not value.startswith('/')or value.endswith('/')or '%'in value:return
            f=locations.get(j,'')
            row=dict(package=value,line=j,source=cert,role_hint=phase(value,line,f),operation=binding(line))
            if f:row['function']=f
            if role:row['via']=role
            if value.startswith('/Game/'):
                owner=package_keys.get(value,'outside-registered-set')
                row['provider']=owner
            else:row['provider']='external'
            sites.append(row)
        for j,line in enumerate(s.splitlines(),1):
            for m in re.finditer(r'"('+ASSET+r')"',line):
                value=m[1]
                if '%'in value:
                    names,cert=expand(fn,s,j,value,package_keys)
                    templates.append(dict(line=j,pattern=value,kind=cert,members=names))
                    for name in names:record(j,line,name,cert,value)
                elif value.endswith(('/','_')):
                    templates.append(dict(line=j,pattern=value,kind='prefix'))
                else:
                    record(j,line,logical(value),'literal')
                    literal_count+=1
            for key in SYMBOL.findall(line):
                if key in keys and not keys[key].endswith('/'):record(j,line,keys[key],'constant',key)
                if key in arrays:
                    for asset in arrays[key]:record(j,line,asset,'table',key)
            if 'MagicArrowRainAssets::Path(TEXT('in line and 'MagicArrowRainAssets::Root'in keys:
                for v in re.findall(r'MagicArrowRainAssets::Path\(TEXT\("([^"]+)"\)\)',line):
                    record(j,line,keys['MagicArrowRainAssets::Root']+v,'derived','MagicArrowRainAssets::Path')
            if re.search(r'\b(?:TryLoad|StaticLoadObject|LoadObject|LoadSynchronous|ResolveObject|SpawnSystemAtLocation|SpawnSystemAttached|SetAsset|SetMaterial|SetSound|SetStaticMesh|SetSkeletalMesh|RequestAsyncLoad)\b',line)and '/Game/'not in line:
                # Data-driven sites have no hard path on this line. Keep their expressions for author review.
                late.append([j,locations.get(j,''),line.strip()[:240]])
        if stem(fn)=='PlayerSkillAssets.cpp':registries['Gather']=gather(s,keys,arrays,templates)
        for i,row in enumerate(sites):
            index[row['package']].append([fn,i])
            if row['source']!='template-candidate' and row.get('provider')in ('CORE','RIG','LIB'):runtime[row['package']].add(fn)
        rules={}
        if stem(fn)=='ArcaneGlassShieldComponent.cpp':
            base=keys['ArcaneGlassShieldConst::FallbackMasterMatPath']
            need('if (!ShieldMat)'in s and 'ArcaneGlassShieldConst::FallbackMasterMatPath' in s and 'Config.ShieldMaterialPath.IsValid()'in s,fn)
            for option in ('ShieldMaterialPath','ShardMeshPath','ShardMaterialPath','ImpactSoundPath'):
                evidence=[i for i,line in enumerate(s.splitlines(),1)if 'Config.'+option in line]
                need(evidence,option)
                rules[option]=dict(lines=evidence,source='FArcaneGlassShieldConfig',fallback=base if option=='ShieldMaterialPath'else None)
        if stem(fn)=='FPSImpactFXSubsystem.cpp':
            marks=[x['members']for x in templates if 'MI_ImpactMark_'in x['pattern']]
            sounds=[x['members']for x in templates if 'S_Impact_%s_%d'in x['pattern']]
            need(len(marks)==len(sounds)==1 and len(marks[0])==6 and len(sounds[0])==18,fn)
            rules['surfaces']={stem(asset).removeprefix('MI_ImpactMark_'):dict(decal=asset,voices=sounds[0][i*3:i*3+3]) for i,asset in enumerate(marks[0])}
            rules['hit_override']=[r['package']for r in sites if stem(r['package'])=='S_GunHit']
        if stem(fn)=='FlameArmorAssets.h':
            rules['receiver_roles']={key:keys['FlameArmorAssets::'+key]for key in ['Body','Weapon','Sword','Arrow','Hammer']}
        modules[fn]=dict(sites=sites,formats=templates,indirect=late,rules=rules)
    if 'MagicArrowRainAssets::Names'in arrays:
        need(len(arrays['MagicArrowRainAssets::Names'])==10,'arrow rain')
    if scope in ('SPELL','CORE'):
        need(keys['FlameArmorAssets::Sword']==keys['FlameArmorAssets::Arrow']==keys['FlameArmorAssets::Weapon'],'flame alias')
        need(len(arrays['MeteorSpellAssets::Visuals'])==11,'meteor table')
        for table,n in [('AFPSBlizzardZone::ZoneAssetPaths',24),('AFPSFireTornado::AssetPaths',19),
                        ('AFPSAbsoluteZeroNova::AssetPaths',18),('AFPSThunderJudgmentZone::AssetPaths',29)]:
            need(len(arrays[table])==n and all(x.startswith('/')for x in arrays[table]),table)
    return dict(files=modules,symbols={key:dict(asset=v,location=origin[key])for key,v in keys.items()},arrays=arrays,
        preparation=dict(registries),index=dict(index),uses={k:sorted(v)for k,v in runtime.items()},
        stats=dict(source_files=len(modules),literal_paths=literal_count,bound_packages=len(runtime),sites=sum(len(t['sites'])for t in modules.values())))
