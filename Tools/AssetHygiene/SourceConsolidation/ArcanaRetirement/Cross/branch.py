"""Join only the registered production editions and one-hop package headers.
Launch from the FPSGAME root with an absolute new project Work path and FX-CROSS-OWNER-R01."""
import os,sys,hashlib,json,re,subprocess,shutil,zipfile
from pathlib import Path
TOOL=Path(__file__).resolve().parent
ROOT=TOOL.parents[4]
DATA=Path('F:/FPSGAMEData')
CONTENT=DATA/'Content'
KEY='FX-CROSS-OWNER-R01'
sys.path.insert(0,str(TOOL))
sys.path.insert(0,str(TOOL.parent/'Effects'))
from external import header_size,need
def live(n):
    repo=DATA if n.startswith('FData/')else ROOT
    need(n.startswith(('Project/','FData/'))and '..'not in Path(n).parts,n)
    p=repo/n.split('/',1)[1];need(p.resolve()==p and p.is_relative_to(repo),p)
    return p
def digest(raw):return hashlib.sha256(raw).hexdigest()
def disk(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def put(p,x):
    with p.open('x',encoding='utf8')as f:json.dump(x,f,ensure_ascii=False,sort_keys=True,indent=1)
def run(base):
    need(base.is_absolute()and base.resolve()==base and base.is_relative_to(ROOT/'Work')and not base.exists(),base)
    doc=TOOL/'sources.json';plan=json.loads(doc.read_bytes());records=plan['monsters']|plan['magic']|{'FX-CORE-R01':plan['fx']}
    need(len(records)==94 and len(plan['monsters'])==76 and len(plan['magic'])==17,'edition scope')
    home=base/KEY;home.mkdir(parents=True)
    tools=[TOOL/'branch.py',TOOL/'external.py',TOOL/'compose.py',TOOL.parent/'Effects/ue_meta.py',doc]
    declared={live(q)for q in plan['packages']}
    inputs={};scripts={}
    for p in tools:
        need(p.is_file() and p.resolve()==p,p)
        dest=home/p.name;shutil.copyfile(p,dest);scripts[p.relative_to(ROOT).as_posix()]=disk(dest)
        need(disk(p)==disk(dest),p)
    inputs[tools[3].as_posix()]=disk(tools[3])
    ext=set();known=set();package_data={};source_data={}
    with zipfile.ZipFile(home/'Snapshot.zip','x',compression=zipfile.ZIP_DEFLATED,compresslevel=1,allowZip64=True)as z:
        for key,n in sorted(records.items()):
            p=live(n)
            need(p.parent.name==key and p.is_relative_to(DATA/'ArtProduction/StorageLayout')and p.is_file(),p)
            raw=p.read_bytes();inputs[p.as_posix()]=digest(raw);x=json.loads(raw)
            if key.startswith('MO-'):
                need(x['id']==key,key)
                known.update(x['assets'])
                ext.update(t for t,v in x['shared_inputs'].items()if not v)
            elif key.startswith('MG-'):
                need(x['id']==key,key)
                ext.update(x['preparation']['boundary']['outside_registered_package_roots'])
            else:
                known.update(x['owners']);ext.update(x['outside_imports'])
            source_data[key]=dict(path=n,sha256=digest(raw))
            z.writestr('Sources/'+key+'.json',raw)
        names=sorted(ext-known)
        need(len(names)==plan['expected']['count'] and digest(json.dumps(names,sort_keys=True).encode())==plan['expected']['digest'],'external dependency set changed')
        for i,key in enumerate(names):
            need(re.fullmatch('/Game/[^.\\:]+',key)and '..'not in key,key)
            p=CONTENT/(key[6:]+'.uasset')
            need(p.is_relative_to(CONTENT)and p.resolve()==p and (p in declared or p.parent in declared),key)
            if not p.is_file():
                # Metadata-only. The four sibling maps are outside this ledger's file-read scope.
                counterpart=p.with_suffix('.umap')
                state='map_name_present' if counterpart.is_file()else 'missing'
                package_data[key]=dict(path='FData/'+p.relative_to(DATA).as_posix(),state=state)
                if state=='map_name_present':package_data[key]['map_hint']='FData/'+counterpart.relative_to(DATA).as_posix()
                continue
            with p.open('rb')as f:
                size=header_size(f.read(2048))
                need(size<=p.stat().st_size,key)
                f.seek(0);raw=f.read(size);fingerprint=hashlib.sha256(raw)
                while blob:=f.read(1024*1024):fingerprint.update(blob)
            member='Headers/'+str(i)+'.bin'
            z.writestr(member,raw)
            inputs[p.as_posix()]=fingerprint.hexdigest()
            package_data[key]=dict(path='FData/'+p.relative_to(DATA).as_posix(),state='parsed',member=member,
                    package_sha256=fingerprint.hexdigest(),header_sha256=digest(raw),header_bytes=len(raw))
        z.writestr('inventory.json',json.dumps(dict(edition=KEY,inputs=source_data,packages=package_data),sort_keys=True).encode())
    print('Prepared',len(records),'editions,',len(package_data),'one-hop names',flush=True)
    with (home/'production.log').open('xb')as f:
        proc=subprocess.run([sys.executable,'-I','-B','-X','utf8','compose.py'],cwd=home,stdout=f,stderr=subprocess.STDOUT,
            env=dict(os.environ,TEMP=str(home),TMP=str(home),PYTHONDONTWRITEBYTECODE='1'),creationflags=subprocess.CREATE_NO_WINDOW)
    need(proc.returncode==0,(home/'production.log').read_text(encoding='utf8',errors='replace')[-960:])
    row=json.loads((home/'result.json').read_bytes())
    need(all(disk(home/n)==h for n,h in row['products'].items()),'outputs changed')
    need(all(disk(Path(n))==h for n,h in inputs.items()),'input drift')
    need(all(disk(ROOT/n)==h for n,h in scripts.items()),'script drift')
    put(home/'inputs.json',inputs);put(home/'tools.json',scripts);print(row['summary'],flush=True)
if __name__=='__main__':
    need(sys.argv[2:]==[KEY] and Path.cwd().resolve()==ROOT,sys.argv)
    run(Path(sys.argv[1]))
