"""Read the serialized editor asset registry for the exact packages already registered in this batch.
A native import string is provenance only. It cannot select an authoring input by itself."""
from catalog import *
import struct
def i32(b,p):return struct.unpack_from('<i',b,p)[0]
def string(b,p):
    n=i32(b,p);p+=4;size=n if n>=0 else -n*2
    require(0<=size<=len(b)-p,(n,p))
    v=b[p:p+size].decode('utf-16-le'if n<0 else'latin1').rstrip('\0')
    return v,p+size
def tags(p):
    with p.open('rb')as f:
        head=f.read(64);require(head[:4]==b'\xc1\x83\x2a\x9e' and i32(head,4)<=-9,p)
        n=i32(head,44)
        require(64<n<=min(24<<20,p.stat().st_size),p)
        data=head+f.read(n-64)
    stem=p.stem.encode('ascii')+b'\x00'
    marker=struct.pack('<i',len(stem))+stem
    for match in reversed(list(re.finditer(re.escape(marker),data))):
        at=match.end()
        try:
            cls,at=string(data,at)
            if not cls.startswith('/Script/'):continue
            count=i32(data,at);at+=4
            if count<0 or count>2048:continue
            props={}
            for _ in range(count):
                k,at=string(data,at);v,at=string(data,at)
                require(k and k not in props,k)
                props[k]=v
            return cls,props
        except (ValueError,UnicodeError,RuntimeError,struct.error):continue
    raise ValueError(p)
def declared(import_name,src):
    # Prefer only sources under recognized author roots. Never follow saved network or workstation paths.
    path=Path(import_name)
    if import_name.startswith(('//','\\\\'))or path.drive not in ('','D:','F:'):return None
    if path.is_absolute():candidate=path
    else:candidate=ROOT/'Content'/src.relative_to(UE).parent/path
    candidate=Path(os.path.abspath(candidate))
    if not any(candidate.is_relative_to(d) for d in (D,ROOT/'Tools',F)):return None
    p=candidate.resolve()
    if not any(p.is_relative_to(d) for d in (D,ROOT/'Tools',F))or not p.is_file()or not plain(p):return None
    return p
def digest_import(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'md5').hexdigest()
def describe(src):
    cls,t=tags(src)
    out=dict(kind=cls.split('.')[-1],tags=t)
    if t.get('AssetImportData'):
        try:items=json.loads(t['AssetImportData'])
        except ValueError:items=[]
        for a in items:
            n=a.get('RelativeFilename','')
            p=declared(n,src) if n else None
            if p is not None:
                match=digest_import(p)==a.get('FileMD5','').lower()
                out.setdefault('source_files',[]).append(dict(author=rel(p),registered_match=match,sha256=sha(p)))
    return out
def main(tag):
    inv=load(REC/'CORE/release-scope.json')
    result={};fail=[];distinct={}
    for g,rows in inv['table'].items():
        selected={}
        for n,t in rows.items():
            q=disk(n)
            try:
                require(sha(q)==t['sha'],n)
                v=describe(q)
                for p in v.get('source_files',[]):
                    if p['registered_match']:distinct[p['author']]=p['sha256']
                selected[n]=dict(**v,package_sha256=t['sha'])
            except Exception as e:fail.append((n,str(e)[:152]))
        result[g]=selected
    d=WORK/'PackageInfo'/tag
    dump(d/'sources.json',distinct);dump(d/'catalog.json',result);dump(d/'held.json',fail)
    data=[v for q in result.values()for v in q.values()]
    print('classes',collections.Counter(t['kind']for t in data),'unreadable',len(fail),fail[:3])
    print('imports',sum(bool(t['tags'].get('AssetImportData'))for t in data),'exact path matches',len(distinct),sum(actual(n).stat().st_size for n in distinct)>>20)
if __name__=='__main__':main(sys.argv[1])
