"""Independent F archives with Zip64, ADS, physical identities and full member read-back."""
from r18 import *
class Writer:
    def __init__(self,f):self.f=f;self.hash=hashlib.sha256()
    def write(self,b):self.hash.update(b);return self.f.write(b)
    def tell(self):return self.f.tell()
    def flush(self):self.f.flush()
def archive(g,stem,sources):
    where=saved(g);require(where.resolve()==where,where);where.mkdir(parents=True,exist_ok=True)
    rec=record(g);require(rec.resolve()==rec,rec)
    require(shutil.disk_usage(RF).free>sum(p.stat().st_size for p in sources.values())+3*2**30,('space',g))
    tag={'Originals':'','Master':'master-','Inputs':'inputs-'}[stem]
    z=where/(stem+'.zip')
    mf=where/(tag+'manifest.json')
    vr=where/(tag+'verified.json')
    require(not any(x.exists() for x in (z,mf,vr,rec/vr.name)),(g,stem))
    rows={};count=0;extra=0
    print(now(),g,'backup',stem,len(sources),flush=True)
    with z.open('xb',buffering=4<<20) as fp:
        reader=Writer(fp)
        with zipfile.ZipFile(reader,'w',allowZip64=True) as dst:
            for rel,p in sorted(sources.items()):
                require(plain(p) and p.is_file() and not Path(rel).is_absolute() and '..' not in Path(rel).parts,p)
                before=ident(p);ads=streams(p)
                for suffix,size in {'':before['bytes'],**ads}.items():
                    name=rel if not suffix else '__streams__/'+str(extra)+'-'+digest((rel+suffix).encode())
                    if suffix:extra+=1
                    require(name not in rows,name)
                    src=Path(str(p)+suffix)
                    h=hashlib.sha256();n=0
                    zi=zipfile.ZipInfo(name,time.localtime(max(p.stat().st_mtime,315532800))[:6])
                    zi.compress_type=zipfile.ZIP_STORED if p.suffix.lower() in {'.png','.jpg','.jpeg','.npz','.zip','.mp4','.webp','.mov','.7z','.ogg'}else zipfile.ZIP_DEFLATED
                    zi._compresslevel=1
                    with src.open('rb') as a,dst.open(zi,'w',force_zip64=True) as b:
                        while packet:=a.read(4<<20):
                            h.update(packet);n+=len(packet);b.write(packet)
                    require(n==size,src)
                    rows[name]={**before,'path':str(p),'stream':suffix,'bytes':n,'sha256':h.hexdigest()}
                    count+=n
                require(ident(p)==before and streams(p)==ads,p)
        fp.flush();os.fsync(fp.fileno())
    dump(mf,rows)
    print(now(),g,'reading back from F',stem,count,flush=True)
    snapshot=load(mf);require(snapshot==rows,mf)
    expected=reader.hash.hexdigest()
    require(sha(z)==expected,z)
    with zipfile.ZipFile(z) as bundle:
        require(len(bundle.namelist())==len(rows) and set(bundle.namelist())==set(rows),z)
        for obj in bundle.infolist():
            row=snapshot[obj.filename]
            require(obj.file_size==row['bytes'],obj.filename)
            with bundle.open(obj) as src:
                require(hashlib.file_digest(src,'sha256').hexdigest()==row['sha256'],obj.filename)
    for rel,p in sources.items():
        require(all(rows[rel][k]==v for k,v in ident(p).items()),('live delta',p))
    receipt=dict(batch=BATCH,archive=str(z),verified=now(),manifestSHA256=sha(mf),sha256=expected,stored=z.stat().st_size,files=len(sources),streams=extra,bytes=count)
    dump(vr,receipt);require(load(vr)==receipt,vr)
    savecopy(mf,rec/mf.name,receipt['manifestSHA256'])
    dump(rec/vr.name,receipt)
    print(now(),g,stem,'VERIFIED',len(rows),count,extra,flush=True)

def receipt(g,tag=''):
    d=record(g);a=saved(g);f=tag+'verified.json';n=tag+'manifest.json'
    doc=load(d/f)
    require(doc==load(a/f)and Path(doc['archive']).parent==a and Path(doc['archive']).stat().st_size==doc['stored']and doc['batch']==BATCH,f)
    require(doc['manifestSHA256']==sha(a/n)==sha(d/n),n)
    return load(d/n)
def base(g):
    result=receipt(g)
    if (record(g)/'inputs-verified.json').is_file():
        b=receipt(g,'inputs-')
        require(not set(b)&set(result),g)
        result.update(b)
    return result
def first(g):
    require(not any(p.exists()for p in (saved(g),edition(g),fresh(g),record(g))),g)
    inc,skips=expand(g)
    if g=='AR03':
        for d in (ACCEPTED.parent.parent,U/'M4FamilyReloadAndTossFix_20261229',HAND):inc.update(walk(d,skips))
    inc.update([HAND.parent/'source_index.json',HAND.parent/'Results.json',T/'Round17.md'])
    if g in ('AR03','AR04','AR05'):inc.update(walk(OW/'M4A1_MW19_R8/Audio',skips))
    add_shared(inc)
    inc.update([HERE/'r18.py',HERE/'archive18.py',HERE/'paths18.py',HERE/'harvest.py',HERE/('read_'+g+'.py'),T/'Round8/r8.py'])
    require(all(plain(p)and p.is_file()for p in inc),g)
    rows={rel(p):p for p in inc}
    print(now(),g,len(rows),round(sum(p.stat().st_size for p in inc)/2**30,2),len(skips),flush=True)
    if 'backup'in sys.argv:
        record(g).mkdir(parents=True)
        dump(record(g)/'scope-start.json',scope(g));dump(record(g)/'exclusions.json',sorted(map(str,skips)))
        archive(g,'Originals',rows)
if __name__=='__main__':
    for g in sys.argv[1:]:
        if g in GUN:first(g)
