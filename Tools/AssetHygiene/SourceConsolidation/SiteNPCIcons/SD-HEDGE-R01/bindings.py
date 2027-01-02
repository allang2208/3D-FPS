"""Gather package metadata to connect imported source paths to individual branches.
Source path observations are for production navigation only; no engine files are rewritten.
"""
from pathlib import Path
import sys,hashlib,json,gzip,collections,os,re
here=Path(__file__).resolve().parent
R=here.parents[4]
sys.path.insert(0,str(here.parents[1]/'ArcanaRetirement/Monster'))
from formats import properties
def read(p):return json.loads(p.read_bytes())
def dump(p,obj):p.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
for key,branch in [('STATUE','Dungeons/StatueSet20260922'),('WIND','WorldGeneration/TemperateHills/VillageWindmill'),('REST',None),('QUARRY','ForestPathStudy/VillageRegion/QuarryCavern'),('HEDGE','Dungeons/HedgeMaze')]:
    ident='SD-'+key+'-R01'
    h=here.parent/ident;e=R/'SourceAssets/ProductionMasters_20261228/SiteNPCIcons'/ident
    if branch:
        sources=sorted((R/'Content'/branch).rglob('*.uasset'))
    else:
        sources=sorted({R/'Content'/(p[6:].split('.')[0]+'.uasset') for p in read(h/'seating-official.json')['packages']})
    bank=collections.defaultdict(list)
    matched=[];unknown=[];ignored=[];types=collections.Counter();links=0;fq={}
    for f in sources:
        name=f.relative_to(R/'Content').with_suffix('').as_posix()
        if '/Audio/' in name or '/MimicCaller/' in name or '/Music/' in name:
            ignored.append(name);continue
        b=f.read_bytes()
        try:
            klass,tags=properties(b,f.stem)
        except ValueError:
            unknown.append(name);continue
        types[klass]+=1
        p='/Game/'+name
        value={'class':klass,'hash':hashlib.sha256(b).hexdigest()}
        if klass=='StaticMesh':
            value.update({k:tags[k]for k in ['Triangles','Vertices','ApproxSize','LODs']if k in tags})
        expected=tags.get('AssetImportData')
        if expected and expected.strip().startswith('['):
            for x in json.loads(expected):
                text=x.get('RelativeFilename','')
                if not text:continue
                path=Path(text)
                if not path.is_absolute():
                    path=(f.parent/path).resolve()
                file=path.as_posix()
                if file not in fq:
                    if path.drive.upper() in ('D:','F:','E:')and path.is_file()and not any(part in {'RetiredSources','trash','Saved','Work'}for part in path.parts):
                        with path.open('rb') as ins:d=hashlib.file_digest(ins,'md5').hexdigest()
                        fq[file]=d
                    else:fq[file]=''
                m=fq[file];v=x.get('FileMD5','').casefold()
                state='same bytes' if v==m and m else 'current file differs' if m and v else 'current file' if m else 'historical path only'
                value.setdefault('source',[]).append([file,v,m,state]);links+=1
        group=name.split('/')[len(branch.split('/'))] if branch else klass
        bank[group].append([p,value])
    name=e/'import-links.json.gz'
    name.write_bytes(gzip.compress(json.dumps(dict(groups=bank,excluded=ignored,unparsed=unknown),ensure_ascii=False,sort_keys=True,separators=(',',':')).encode(),mtime=0))
    report={'sha256':sha(name),'readable':sum(types.values()),'types':types,'links':links,'groups':{k:len(v)for k,v in bank.items()},'states':collections.Counter(t[3] for g in bank.values()for _,v in g for t in v.get('source',[])),'excluded':len(ignored),'unparsed':unknown}
    dump(h/'bindings.json',report)
    print(key,report['readable'],links,report['states'],len(unknown),flush=True)
