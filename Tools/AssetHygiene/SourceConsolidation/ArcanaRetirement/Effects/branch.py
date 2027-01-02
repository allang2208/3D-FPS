"""Offline FX source compiler. Runs as a parent stream reader and an isolated metadata assembler.
For UE packages only header structures are passed. No commandlets, shell expansion, asset writes, old working trees or network."""
import os,sys,struct,json,hashlib,subprocess,re,collections
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
sys.path.insert(0,str(HERE))
from ue_meta import header_length,parse,need
from routing import route_text
from author import authoring
from compose import ROLES,title,write,read,assembly
LIBRARY=Path('F:/FPSGAMEData')
DOMAINS={'FData/Content/':LIBRARY/'Content','FData/ArtProduction/':LIBRARY/'ArtProduction',
         'SourceAssets/':ROOT/'SourceAssets','Source/':ROOT/'Source','Tools/':ROOT/'Tools'}
PINS=HERE/'sources.json'
def resolve(n):
    top=next((s for s in DOMAINS if n.startswith(s)),None)
    need(top and '..'not in Path(n).parts and '\\'not in n and not Path(n).drive,n)
    base=DOMAINS[top]
    p=base/n[len(top):]
    need(p.resolve(strict=True)==p and p.is_file()and p.is_relative_to(base),n)
    need(not set(x.lower()for x in p.parts).intersection({'work','retiredsources','trash','cache','__pycache__','saved','before','backup_preupgrade'}),p)
    return p
def catalog(items):
    keys={}
    for identifier,section in items.items():
        need(title(section['role'])==identifier,identifier)
        for name in section['sources']:
            if name.startswith('FData/Content/')and name.endswith('.uasset'):
                key='/Game/'+name.removeprefix('FData/Content/').removesuffix('.uasset')
                need(key not in keys,key);keys[key]=section['role']
    need(len(keys)==1141, 'registered scope changed')
    return keys
def packet(n):
    p=resolve(n);start=p.stat()
    with p.open('rb')as fh:
        if n.endswith('.uasset'):
            size=header_length(fh.read(2048))
            need(64<size<=min(start.st_size,24<<20),p)
            fh.seek(0);buf=fh.read(size)
            h=hashlib.sha256(buf)
            while chunk:=fh.read(1<<20):h.update(chunk)
        else:
            need(start.st_size<=64<<20,p)
            buf=fh.read();h=hashlib.sha256(buf)
    after=p.stat()
    need((start.st_dev,start.st_ino,start.st_size,start.st_mtime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns),p)
    return p,buf,h.hexdigest()
def guard(root):
    def policy(event,args):
        if event in ('subprocess.Popen','socket.connect','os.system','ctypes.dlopen'):raise PermissionError(event)
        if event!='open' or not isinstance(args[0],(bytes,str)):return
        p=Path(os.fsdecode(args[0])).resolve()
        if not p.is_relative_to(root)and not p.is_relative_to(Path(sys.base_prefix)):raise PermissionError(p)
    sys.addaudithook(policy)
def child(identifier,scopes):
    d=scopes[identifier];idx=catalog(scopes);tag=d['role']
    need(Path.cwd().resolve().name==identifier,identifier)
    guard(Path.cwd().resolve())
    text={};media={};packages={};snapshot={};stream=sys.stdin.buffer
    for relative in d['sources']:
        meta=json.loads(stream.readline())
        need(meta['key']==relative,relative)
        raw=stream.read(meta['length'])
        need(len(raw)==meta['length']and hashlib.sha256(raw).hexdigest()==meta['payload'],relative)
        snapshot[relative]=meta
        if relative.endswith('.uasset'):
            key='/Game/'+relative.removeprefix('FData/Content/').removesuffix('.uasset')
            need(idx[key]==tag,key)
            packages[key]=parse(raw,key)
        elif relative.lower().endswith(('.png','.wav','.exr','.obj','.blend')):
            media[relative]=raw
        else:
            try:text[relative]=raw.decode('utf-8-sig')
            except UnicodeError:
                need(relative.endswith(('.txt','.md')),relative);text[relative]=raw.decode('utf-8-sig',errors='replace')
    need(stream.read(1)==b'' and len(snapshot)==len(d['sources']),identifier)
    result=dict(format=1,id=identifier,subject=d['name'],scope=d['scope'],
        evidence_rules=['A package owner is a registered production source, not a runtime observation.',
            'Only serialized imports, soft references and source bindings form graph edges. Name-only strings remain hints.',
            'A source expression represents a possible route, not an executed call. Template candidates and event hints are not accepted retirements.'],
        source_count=len(snapshot))
    if packages:
        foreign={};owners=collections.Counter()
        for key,row in packages.items():
            for dep in row['dependencies']:
                if dep not in idx:foreign.setdefault(dep,[]).append(key)
                else:owners[idx[dep]]+=1
        result['packages']=packages
        result['package_stats']=dict(total=len(packages),formats=dict(collections.Counter(str(r['format'])for r in packages.values())),
            classes=dict(collections.Counter(r['type']for r in packages.values())),provider_edges=dict(owners),outside=foreign,
            registry_unavailable=sorted(k for k,r in packages.items()if not r['registry_class']))
    if tag not in ('RIG','LIB'):
        result['routing']=route_text(text,tag,idx)
    if tag=='CORE':result['authoring']=authoring(text,media,idx,packages)
    write(Path('result.json'),result)
    written=read(Path('result.json'))
    need(written['id']==identifier and written['source_count']==len(snapshot),identifier)
    for key,v in written.get('packages',{}).items():
        need(all(dep in v['dependencies']for dep in v['consumers']),key)
    if 'routing'in written:
        sites=written['routing']['files']
        for key,locations in written['routing']['index'].items():
            need(all(sites[n]['sites'][i]['package']==key for n,i in locations),key)
    write(Path('reads.json'),dict(input='stdin only',snapshot=snapshot,output=hashlib.sha256(Path('result.json').read_bytes()).hexdigest()))
def run(out,identifier,scopes):
    item=scopes[identifier];d=out/identifier;d.mkdir()
    inp={};log=d/'production.log'
    with log.open('xb')as fp:
        cmd=[sys.executable,'-I','-B','-X','utf8',str(HERE/'branch.py'),'--worker',identifier]
        p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=fp,stderr=subprocess.STDOUT,
            cwd=d,env=dict(os.environ,TEMP=str(d),TMP=str(d),PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1'),
            creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        err=None
        try:
            with p.stdin as f:
                for rel in item['sources']:
                    path,payload,digest=packet(rel);inp[path.as_posix()]=digest
                    info=dict(key=rel,length=len(payload),payload=hashlib.sha256(payload).hexdigest(),sha256=digest)
                    f.write(json.dumps(info,ensure_ascii=True,separators=(',',':')).encode()+b'\n')
                    f.write(payload)
        except Exception as exc:err=exc
        rc=p.wait()
    if err and not isinstance(err,BrokenPipeError):raise err
    need(rc==0,log.read_text(encoding='utf8',errors='replace')[-1250:])
    reads=read(d/'reads.json')
    need(len(inp)==len(item['sources'])and set(reads['snapshot'])==set(item['sources']),identifier)
    need(all(reads['snapshot'][n]['sha256']==inp[resolve(n).as_posix()]for n in item['sources']),identifier)
    write(d/'inputs.json',inp)
    print(identifier,len(inp),'registered inputs',reads['output'],flush=True)
def main():
    scope=read(PINS)
    if sys.argv[1]=='--worker':return child(sys.argv[2],scope)
    name,*ids=sys.argv[1:];folder=Path(name)
    need(ids and len(ids)==len(set(ids))and set(ids)<=set(scope),ids)
    need(folder.is_absolute()and folder.resolve()==folder and folder.is_relative_to(ROOT/'Work')and not folder.exists(),folder)
    folder.mkdir(parents=True)
    for identifier in ids:run(folder,identifier,scope)
    if set(ids)==set(scope):
        graph=assembly(folder,None)
        write(folder/'reuse.json',graph)
        need(graph==read(folder/'reuse.json'),'joined artifact')
        print('public links',graph['stats'],flush=True)
if __name__=='__main__':main()
