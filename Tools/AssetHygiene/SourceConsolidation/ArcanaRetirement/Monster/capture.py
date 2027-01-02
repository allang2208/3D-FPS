"""Read the declared physical author roots once. Stage typed tables for the isolated producer.
A filename, an import provenance string, and a live callsite are separate facts."""
from pathlib import Path
import sys,os,re,json,hashlib,struct,collections,functools,stat
from native import parse_asset,CODEC
from formats import need

TOOL=Path(__file__).resolve().parent
ROOT=TOOL.parents[4];DATA=Path('F:/FPSGAMEData')
CONTENT=DATA/'Content'
ROUTES=json.loads((TOOL/'routes.json').read_bytes())
PLAN=ROUTES['branches']
PRIVATE={'work','trash','before','previous','backup','archive','archived','history','intermediate','binaries','cache','saved','__pycache__','temp','host',
         'node_modules','trashcan','deriveddatacache','workfiles','review','render','reviews','preview','captures','screenshots','videos','logs'}
MODEL_SUFFIX={'.blend','.glb','.gltf','.fbx','.obj','.abc','.ply','.bvh','.npz','.npy','.hlsl','.usf','.ush','.toml','.rebuild'}
IMAGE_SUFFIX={'.png','.tga','.jpg','.tif','.exr','.jpeg','.wav','.ogg','.flac','.mp3'}
CODE_SUFFIX={'.cpp','.h','.inl','.hpp','.py','.ps1','.cs'}
RETIRE=set(ROUTES['external_retirement'])
NAME_PATTERN=re.compile(r'/Game/[A-Za-z0-9%_/\-.]+')
IGNORED=re.compile(r'(^|[_-])(check|probe|test|validate|qa|review|preview|inspect|screenshot|capture|audit|private_host|verify|render)([_-]|\d|$)',re.I)
HEADER=['MonsterToughnessProfiles.cpp','MonsterPreloadRegistry.cpp']

def rel(p):
    if p.is_relative_to(ROOT):return 'Project/'+p.relative_to(ROOT).as_posix()
    if p.is_relative_to(DATA):return 'FData/'+p.relative_to(DATA).as_posix()
    raise ValueError(p)

def actual(n):
    need(n.startswith(('Project/','FData/'))and '..'not in Path(n).parts,n)
    return (ROOT if n.startswith('Project/')else DATA)/n.split('/',1)[1]

def allowed(n):
    parts=Path(n).parts
    return (n not in RETIRE and not any(x.lower()in PRIVATE or x.lower().startswith(('backup_','before_','before-','previous_','trash_','scratch_'))
                    for x in parts[1:-1]) and n.startswith(('Project/Source/','Project/Tools/','Project/SourceAssets/','FData/ArtProduction/','FData/Content/')))

def digest(p,algo='sha256'):
    with p.open('rb')as f:return hashlib.file_digest(f,algo).hexdigest()

def dump(p,obj):
    p.parent.mkdir(exist_ok=True,parents=True)
    with p.open('x',encoding='utf8',newline='\n')as f:json.dump(obj,f,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)

def fingerprint(p):
    s=p.lstat()
    need(stat.S_ISREG(s.st_mode)and not s.st_file_attributes&1024,p)
    return s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns

@functools.lru_cache(maxsize=50000)
def hashed(p,identity):
    x=digest(p)
    need(identity==fingerprint(p),p)
    return x

@functools.lru_cache(maxsize=30000)
def md5(p,identity):
    x=digest(p,'md5')
    need(identity==fingerprint(p),p)
    return x

def items(name):
    p=actual(name)
    need(p.resolve()==p and p.is_absolute()and p.exists()and allowed(name),p)
    need(not p.lstat().st_file_attributes&1024,p)
    if p.is_file():
        yield p;return
    for d,ds,fs in os.walk(p):
        d=Path(d)
        ds[:]=[x for x in sorted(ds) if allowed(rel(d/x/'file'))and not(d/x).lstat().st_file_attributes&1024]
        for f in sorted(fs):
            q=d/f
            if not allowed(rel(q))or q.lstat().st_file_attributes&1024:continue
            yield q

def site(p):
    return '/Game/'+p.relative_to(CONTENT).with_suffix('').as_posix()

def source_map(roots):
    plans={};source=collections.defaultdict(list);inputs=[];hidden=[]
    for n in roots:
        for p in items(n):
            suffix=p.suffix.lower()
            if p.is_relative_to(CONTENT):
                if suffix in ('.uasset','.json'):inputs.append(p)
            elif p.is_relative_to(ROOT/'Source'):
                if suffix in CODE_SUFFIX:inputs.append(p)
            elif suffix in CODE_SUFFIX and not IGNORED.search(p.stem):
                inputs.append(p)
            elif suffix in MODEL_SUFFIX|IMAGE_SUFFIX:
                source[p.name.casefold()].append(p)
            elif suffix=='.json'and re.search(r'^(source|content|binding|shape|model|clip|final|surface|master|production|author|metadata|import|input|skin|publish|release|manifest|asset|motion|rig|deliver|provenance|export|slot|material|links|anim|license)',p.stem,re.I)and p.stat().st_size<2097152:
                inputs.append(p)
    return sorted(set(inputs)),{k:sorted(set(v))for k,v in source.items()}

def strip_comments(s):
    def part(m):
        t=m[0]
        if t.startswith('"'):return t
        return '\n'*t.count('\n')
    return re.sub(r'"(?:[^"\\]|\\.)*"|//[^\n]*|/\*[\s\S]*?\*/',part,s)

def category(name):
    s=name.lower()
    return [k for k,terms in (
        ('body',['mesh','sk_','rig','bone','skin','pose','socket']),
        ('motion',['anim','montage','blend','stride','walk','gait','ik','clip','playback','cast','reload','run','idle']),
        ('surface',['material','texture','skin','color','surface','wound','mi_','fxmat']),
        ('attack',['attack','slash','charge','strike','bite','swing','claw','dash','jump','throw','crush','leap','sweep','spit','slam','volley','beam','fire','projectile','shoot','stomp','spawn','melee','spear','poison','hitbox','impact','damage','range','trigger','cast']),
        ('reaction',['hit','reaction','stun','dizzy','flinch','knockdown','ragdoll','death','dead','corpse','recover','stagger','parry','prone','fall']),
        ('effect',['niagara','laser','vfx','particle','magic','trail','ns_','decal','telegraph','warning','glow','pulse','lightning','spark','flame','dust','blood','debuff','mist','smoke','blast']),
        ('audio',['sound','audio','cue','sw_','voice','roar']),
        ('network',['server','replica','multicast','onrep','remote']),
        ('preload',['preload','gather','assetpath','assetlist','stream','warm','resolve','load','prepared','classpaths']))if any(t in s for t in terms)]

def aliases(key,actor,title):
    a={actor,actor.removeprefix('BP_'),title,key.replace('_','')}
    a.update({'small_hand':['FleshHandMonster','FleshHandMinion'],'giant_hand':['FleshHandMonster'],'nurse':['NurseZombie'],
              'witch':['WitchRebuiltMonster','WitchRebuilt'],'shadow_widow':['ShadowWidow'],'chest_serpent':['ChestSerpentElite','ChestSerpent'],
              'heque':['HeQue'],'unknown_humanoid':['UnknownHumanoid'],'incinerator_m66':['M66Incinerator'],'miner_zombie':['MinerZombie'],
              'priestess_guard':['PriestessGuard'],'hammer_miner_zombie':['HammerMinerZombie'],'obelisk_researcher':['ObeliskResearcher'],
              'eyeless_watcher':['EyelessWatcher'],'root_crown':['RootCrown'],'zombie_dog':['ZombieDog']}.get(key,[]))
    return sorted(s for s in a if len(s)>2)

def code(p,txt,assignment):
    body=strip_comments(txt)
    actor=assignment['actor'];key=assignment['species']
    shared=key=='MonsterPreloadRegistry'
    names=aliases(key,actor,assignment['title'])
    special=p.name in HEADER and not shared
    inherited=actor.startswith('BP_')and p.stem.startswith('NurseZombie')
    owner='registry' if special else 'donor' if inherited else 'implementation'
    if key=='eyeless_watcher'and p.stem.startswith('ChainWatcher'):owner='donor'
    if key=='obelisk_researcher'and p.stem.startswith('BlueCrystalResearcher'):owner='donor'
    if key=='briar_hood'and 'Shotgun'in p.stem:owner='related_branch'
    calls=[];links=[];signals=[];windows=[];registry=[];classes=[];symbols=[];dynamic=[];function=None
    spells=[];tokens=set()
    func=re.compile(r'\b([A-Za-z_]\w*::[~\w]+)\s*\(')
    action=re.compile(r'([A-Za-z]\w*(?:Attack|Skill|Strike|Slam|Sweep|Charge|Hit|Fire|Damage|Range|Duration|Windup|Elapsed|Distance|Delay|Phase|Cooldown|Radius|Time|Seconds|Cast|Reach|End|Start|Frames|Speed|Blend|Length|Force|Angle|Stun|Recovery|Yaw|Scale|Threshold|Z|Offset|Height|Pitch)\w*)\s*=\s*([-+]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?)[fF]?\s*[;,}]',re.I)
    policy=re.compile(r'\b(bCanUseEyeLaser|bDropsHorrificEyeballOnDeath|bMinion|b[A-Za-z]+\w*(?:Shadow|Attack|Magic|Melee|Poison|Stealth|Summon|Corpse|Death|Dodge|Shotgun))\s*=\s*(true|false)\s*;')
    for lineno,line in enumerate(body.splitlines(),1):
        line=line.strip()
        if not line:continue
        start=func.search(line)
        if start and re.search(r'^(?:[a-zA-Z_:<>*\&~0-9]+\s+){0,6}'+re.escape(start[1])+r'\s*\(',line)and not any(x in line[:start.start()]for x in ('return','if','for','while','switch')):
            function=start[1]
            if not special:
                roles=category(function.split('::')[-1])
                if roles:calls.append([lineno,function,roles])
        if p.name in HEADER:
            if special and not any(x in line for x in names)and not re.search('["\\\']'+re.escape(key)+'["\\\']',line):continue
            if not line.startswith('#')and ('::'in line or 'TEXT('in line or 'Cast<'in line) and any(x in line for x in ('Asset','Cast<','TEXT(','::StaticClass','Gather','Paths','Preload')):
                registry.append([lineno,function,line[:480]])
        for child,base in re.findall(r'\bclass\s+(?:FPSGAME_API\s+)?([AU][A-Za-z]\w+)\s*:\s*public\s+(\w+)',line):
            classes.append([child,base,lineno])
        for ref in NAME_PATTERN.findall(line):
            package=ref.split('.',1)[0]
            if not package.startswith('/Game/'):continue
            if '%'in package or package.endswith(('/','_')):
                dynamic.append([lineno,function,ref,'predicate'if 'StartsWith'in line or 'Contains'in line else 'pattern'])
            else:
                links.append([lineno,function,package,category(line)])
        if special:continue
        for token in re.findall(r'(?:TEXT|FName)\(\s*"([a-zA-Z0-9_-]{2,108})"\s*\)',line):
            tokens.add(token)
            if token in ('iceSpike','iceWall','iceArmor','blizzard','absoluteZero','holyLight','sanctuaryDomain','fireball',
                     'meteor','fireTornado','dragonBreath','flameArmor','lightningStrike','lightningHaste','thunderJudgment','stormDomain','thunderLance'):
                spells.append([lineno,function,token])
        if re.search(r'Niagara|Spawn(?:Emitter|Decal)|SpawnSystem|SpawnSound|PlaySound|SetMaterial|SetSkeletalMesh|SetStaticMesh|SetAnimInstanceClass|SetAnimation|PlayAnimation|PlayAnimMontage|SetNiagara|AttackCue|FireProjectile|ApplyDamage|OnRep_',line):
            signals.append([lineno,function,line[:310]])
        for name,val in action.findall(line):windows.append([lineno,function,name,val])
        for name,value in policy.findall(line):symbols.append([lineno,function,name,value=='true'])
    # Preserve source locations only. Values are literal declarations, not evaluated gameplay windows.
    return {k:v for k,v in dict(relation=owner,class_inheritance=classes,methods=calls,objects=links,templates=dynamic,
         register=registry,dispatch=signals,constants=windows,switches=symbols,spells=spells,tokens=sorted(tokens)).items() if v}

def importer(p,s):
    lib=[];refs=[];calls=[];scripts=[]
    for i,line in enumerate(s.splitlines(),1):
        t=line.strip()
        if not t or t.startswith(('#','//')):continue
        for mark in re.findall(r'([\w./-]{1,150}\.(?:blend|fbx|glb|npz|json|hlsl|png|tga|wav|bvh|gltf|obj))\b',t,re.I):
            if mark not in lib:lib.append(mark)
        for name in NAME_PATTERN.findall(t):
            if name not in refs:refs.append(name.split('.',1)[0])
        if re.search(r'open_mainfile|save_as_mainfile|bpy\.ops\.(?:import|export)|AssetImportTask|import_asset_tasks|save_loaded_asset|create_asset\(|duplicate_asset\(|(?:np|numpy)\.save|def (?:bake|install|publish|export|generate|build|create|assemble|bind|restore|place|make_|import_)',t):
            calls.append([i,t[:196]])
    return {k:v for k,v in dict(documents=lib,game=sorted(set(refs)),steps=calls).items()if v}

def provenance(p,x,materials,pin):
    raw=x.pop('imports',[])
    if not raw:return
    records=[]
    for it in raw:
        literal=it.get('RelativeFilename','')
        base=Path(literal.replace('\\','/'))
        code=it.get('FileMD5','').casefold()
        row={'key':base.name}
        if not literal:continue
        if code:row['md5']=code
        if it.get('DisplayLabelName'):row['label']=it['DisplayLabelName']
        hits=[]
        if re.fullmatch('[a-f0-9]{32}',code):
            for q in materials.get(base.name.casefold(),[]):
                pin(q)
                if md5(q,fingerprint(q))==code:
                    hits.append(rel(q))
        if hits:row['verified']=sorted(set(hits))
        else:row['retained']='no byte-identical import in registered source roots'
        records.append(row)
    if records:x['source_records']=records

def gather(task,dest):
    controls=PLAN[task]
    sources,material=source_map(controls['source_roots'])
    staged={};pins={};identity={};declared={};registry={};scripts={};receipts={};docs={}
    def pin(p):
        need(allowed(rel(p)),p)
        if p not in identity:
            fingerprint_value=fingerprint(p);identity[p]=fingerprint_value
            pins[p.as_posix()]=hashed(p,fingerprint_value)
    for p in sources:
        pin(p)
        if p.is_relative_to(CONTENT)and p.suffix=='.uasset':
            k=site(p)
            try:
                row=parse_asset(p,k)
            except (struct.error,ValueError,UnicodeError,OverflowError)as e:
                row={'kind':'UnparsedPackage','attributes':{},'header_limited':str(e)[:122]}
            provenance(p,row,material,pin)
            staged[k]=row
        elif p.is_relative_to(CONTENT):
            docs[p.name]=json.loads(p.read_bytes())
        elif p.is_relative_to(ROOT/'Source'):
            registry[rel(p)]=code(p,p.read_text(encoding='utf-8-sig',errors='replace'),controls)
        elif p.suffix.lower()in CODE_SUFFIX:
            inspect=importer(p,p.read_text(encoding='utf-8-sig',errors='replace'))
            if inspect:scripts[rel(p)]=inspect
        elif p.suffix.lower()=='.json':
            try:obj=json.loads(p.read_bytes())
            except ValueError:continue
            if isinstance(obj,dict):
                values={k:v for k,v in obj.items()if isinstance(v,(str,float,int,bool))and len(str(v))<112 and re.fullmatch(r'fps|triangle_count|bones|verts|frames|duration|vertex_count|clip_count|lod_count|revision|mesh|triangles|material_count|bone_count|type|version|action|name',k,re.I)}
                if values or 'readme'in p.name.lower():receipts[rel(p)]=values
    # These paths aid navigation only. They do not prove use by the current release.
    for paths in material.values():
        for p in paths:
            if p.suffix.casefold()in ('.blend','.glb','.bvh','.gltf','.hlsl','.usf','.ush','.npz','.npy'):
                declared[rel(p)]=p.stat().st_size
    need('monster-toughness.json'in docs,task)
    for p,z in identity.items():need(z==fingerprint(p),p)
    dump(dest/'inputs.json',pins)
    payload=dict(task=task,definition=controls,code=registry,assets=staged,production=scripts,author_sources=declared,
        source_properties=receipts,data=docs)
    dump(dest/'capture.json',payload)
    return len(staged),len(pins)
