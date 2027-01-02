"""Build one or more MG production workspaces from existing active inputs only.

The registered sources are resolved here. Only the measured data, images needed for
compositing, recipe texts, and package headers cross into the isolated producer.
No Blender, editor, project writes, private workstation paths or archived inputs.
"""
from pathlib import Path
import os,sys,re,json,hashlib,base64,struct,subprocess,collections
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
F=Path('F:/FPSGAMEData')
CD='F/Content/ColdSteelData/'
SRC='Source/FPSGAME/'
KEEP_CODE={'.py','.ps1','.h','.cpp','.inl','.hlsl','.ush','.usf'}
KEEP_DATA={'.json','.fbx','.blend','.glb','.wav','.ogg','.npz','.npy','.png','.tga','.exr','.obj','.t3d','.tif','.hdr','.jpg','.jpeg','.mp3','.hem','.bin'}
HIST=re.compile(r'^(?:before|previous|backup|retired|old[_-]|after_|work$|trash$|saved$|intermediate$|draft|rollback|candidates?|reviews?|previews?|captures?|visibilityprobe|golden_before|temp$|__pycache__|\.git)',re.I)
def need(v,msg):
    if not v:raise ValueError(msg)
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def hashed(data):return hashlib.sha256(data).hexdigest()
def save(p,d):
    with p.open('x',encoding='utf8',newline='\n')as f:json.dump(d,f,sort_keys=True,ensure_ascii=False,indent=1,allow_nan=False)
def path(key):
    need(not Path(key).is_absolute() and '..'not in Path(key).parts and not Path(key).drive,key)
    p=(F/key[2:] if key.startswith('F/')else ROOT/key)
    need(p.resolve()==p and not p.lstat().st_file_attributes&1024,p)
    need(any(key.startswith(prefix) for prefix in ('Source/','Tools/','SourceAssets/','F/Content/','F/ArtProduction/')),key)
    return p
def files(base):
    d=path(base)
    if d.is_file():
        yield base,d
        return
    for h,ds,fs in os.walk(d):
        z=Path(h)
        ds[:]=sorted(n for n in ds if (base.startswith('F/Content/') or not HIST.match(n)) and not (z/n).lstat().st_file_attributes&1024)
        for n in sorted(fs):
            p=z/n
            if p.lstat().st_file_attributes&1024 or (not base.startswith('F/Content/')and HIST.match(n)):continue
            if p.suffix.lower()not in KEEP_DATA|KEEP_CODE|{'.uasset'}:continue
            if not base.startswith('F/Content/') and p.suffix.lower()=='.uasset':continue
            yield base+'/'+p.relative_to(d).as_posix(),p
def integer(b,at):return struct.unpack_from('<i',b,at)[0]
def string(b,p):
    n=integer(b,p);p+=4;k=abs(n)*(2 if n<0 else 1)
    need(k<=len(b)-p,p)
    return b[p:p+k].decode('utf-16-le' if n<0 else 'latin-1').rstrip('\0'),p+k
def registry(p):
    # The UE 5.8 serialized package Asset Registry data precedes the export payloads.
    with p.open('rb')as f:
        h=f.read(64)
        if h[:4]!=b'\xc1\x83\x2a\x9e' or integer(h,4)>-9:return {}
        size=integer(h,44)
        if not 64<size<=min(p.stat().st_size,24<<20):return {}
        h+=f.read(size-64)
    name=p.stem.encode('ascii','ignore')+b'\0'
    tag=struct.pack('<i',len(name))+name
    for m in reversed(list(re.finditer(re.escape(tag),h))):
        try:
            cls,i=string(h,m.end());num=integer(h,i);i+=4
            if not cls.startswith('/Script/')or not 0<=num<2049:continue
            labels={}
            for _ in range(num):
                k,i=string(h,i);v,i=string(h,i);labels[k]=v
            data={'class':cls.split('.')[-1]}
            for key in ('Dimensions','LODs','Triangles','Bones','MorphTargets','Skeleton','SkeletonName','Number of Frames','Source Frame Rate','SampleRate','Duration','NumChannels','SourceCompression','SourceFormat'):
                if key in labels:data[key]=labels[key]
            if labels.get('AssetImportData'):
                try:src=json.loads(labels['AssetImportData'])
                except ValueError:src=[]
                data['import']=[{'file':Path(x.get('RelativeFilename','')).name,'md5':x.get('FileMD5','').lower()}for x in src if isinstance(x,dict)]
            return data
        except (ValueError,UnicodeError,struct.error):continue
    return {}
def select(k,settings):
    route=settings['routes'][k];skill=route['skill']
    bank={};texts={};images={};tables={};pins={};headers={}
    labels=['skills.json','skill-tree.json','Skills/fireball_hand_pose.json']
    for prefix in route['sources']:
        for n,p in files(prefix):
            if n in bank:continue
            need(p.resolve()==p and p.is_file(),p)
            suffix=p.suffix.lower()
            if suffix not in KEEP_CODE|KEEP_DATA|{'.uasset'}:continue
            if '/Icons/Raw/'in n and skill:
                stem=re.sub(r'(?<!^)(?=[A-Z])','_',skill).lower()
                if not p.name.lower().startswith(stem+'_'):continue
            z=p.stat()
            raw=suffix in KEEP_CODE or (n.startswith(CD)and n[len(CD):]in labels)or n.endswith('SkillIconsNormalize_20261223/backup_sha256.json')or n.startswith('SourceAssets/SkillIconUnified20261013/')or(n.startswith(CD)and suffix=='.png')
            if raw:
                b=p.read_bytes();h=hashed(b)
                if suffix=='.png':images[n]=base64.b64encode(b).decode()
                elif suffix=='.json':tables[n]=json.loads(b)
                else:texts[n]=b.decode('utf-8-sig')
            else:h=sha(p)
            if suffix=='.uasset':headers[n]=registry(p)
            if suffix in ('.fbx','.glb','.wav','.jpg','.png','.tga','.exr')and not n.startswith(CD):
                with p.open('rb')as f:md5=hashlib.file_digest(f,'md5').hexdigest()
            else:md5=None
            need(p.stat().st_size==z.st_size and p.stat().st_mtime_ns==z.st_mtime_ns,p)
            bank[n]={'sha256':h,'bytes':z.st_size}
            if md5:bank[n]['import_md5']=md5
            pins[p.as_posix()]=h
    need(bank and CD+'skills.json'in tables and CD+'skill-tree.json'in tables,k)
    return {'id':k,'skill':skill,'scope':route['scope'],'catalog':bank,'sources':texts,'images':images,'tables':tables,'headers':headers,
            'ice_symbols':settings['ice_symbols'],'ice_owner':settings['ice_owner']},pins
def build(k,target,settings):
    payload,pins=select(k,settings)
    need(not target.exists()and target.resolve()==target,target)
    target.mkdir(parents=True)
    # The isolated process has a copy of the code but receives its source data only through stdin.
    worker=target/'craft.py';src=HERE/'craft.py'
    with worker.open('xb')as f:f.write(src.read_bytes())
    with (target/'production.log').open('xb')as log:
        reply=subprocess.run([sys.executable,'-B','-I','-X','utf8',worker.name],cwd=target,input=json.dumps(payload,ensure_ascii=False,sort_keys=True,allow_nan=False).encode('utf8'),stdout=log,stderr=subprocess.STDOUT,
            env=dict(os.environ,TEMP=str(target),TMP=str(target),PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1'),
            creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    need(reply.returncode==0,(k,(target/'production.log').read_text(encoding='utf8',errors='replace')[-1300:]))
    r=json.loads((target/'result.json').read_bytes())
    need(r['id']==k and all(sha(target/n)==h for n,h in r['products'].items()),k)
    need(all(sha(Path(p))==h for p,h in pins.items()),k+' changed during production')
    save(target/'inputs.json',pins)
    save(target/'producer.json',{p.name:sha(p)for p in (HERE/'sources.json',src,Path(__file__))})
    print(k,'inputs',len(pins),'products',len(r['products']),'controls',r['totals'],flush=True)
def main():
    out=Path(sys.argv[1]);keys=sys.argv[2:]
    need(out.is_absolute()and out.resolve()==out and out.is_relative_to(ROOT/'Work')and not out.exists(),out)
    need(ROOT==Path.cwd().resolve()and(ROOT/'FPSGAME.uproject').is_file(),ROOT)
    config=json.loads((HERE/'sources.json').read_bytes())
    need(keys and len(keys)==len(set(keys))and set(keys)<=set(config['routes']),keys)
    for k in keys:build(k,out/k,config)
if __name__=='__main__':main()
