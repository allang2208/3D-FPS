"""Read the six editor-header layouts used by this edition without starting an engine.
Exports and import owners determine object roles. Name-table hints alone never become dependencies.
No reading a stored disk path, native object construction or deserialization of executable code.
"""
from collections import Counter,defaultdict
import hashlib,json,struct,re

LAYOUTS={
 # (legacy, UE4, UE5): custom version count offset, import stride, export stride
 (-7,514,0):(20,28,104), (-7,522,0):(20,36,104),
 (-8,522,1008):(24,40,96), (-8,522,1009):(24,40,96),
 (-9,522,1017):(48,40,112),(-9,522,1018):(48,40,112)
}
def need(x,v):
    if not x:raise ValueError(v)
def num(q,p):return struct.unpack_from('<i',q,p)[0]
def string(q,p):
    n=num(q,p);j=p+4
    k=j+(n if n>0 else -2*n)
    need(0<=p<=j<=k<=len(q),(p,n))
    return q[j:k].decode('latin1'if n>=0 else'utf-16-le').rstrip('\0'),k
def layout(q):
    need(q[:4]==b'\xc1\x83*\x9e','header')
    legacy=num(q,4);ue4=num(q,12);ue5=num(q,16)if legacy<=-8 else 0
    l=(legacy,ue4,ue5);need(l in LAYOUTS,l)
    start,istep,estep=LAYOUTS[l];n=num(q,start)
    need(0<=n<=1024,n)
    c=start+4+20*n
    return l,c,istep,estep
def header_length(q):
    l,c,_,_=layout(q)
    return num(q,44 if l[0]==-9 else c)
def registry(q,stem,kind):
    # Find a top-level AssetRegistry metadata record, not the similarly named FName.
    b=stem.encode('ascii')+b'\0';marker=struct.pack('<i',len(b))+b
    for hit in reversed(list(re.finditer(re.escape(marker),q))):
        try:
            cls,pos=string(q,hit.end())
            if cls.rsplit('.',1)[-1]!=kind:continue
            cnt=num(q,pos);pos+=4
            if cnt<0 or cnt>4096:continue
            tags={}
            for _ in range(cnt):
                k,pos=string(q,pos);v,pos=string(q,pos)
                need(k and k not in tags,'tag');tags[k]=v
            return cls,tags
        except (ValueError,UnicodeError,struct.error):continue
    return None,{}
def clean_tags(tags):
    data={}
    # Keep import provenance, not machine-specific paths or giant trace blobs.
    for k in ['Triangles','Vertices','LODs','Bones','MaxBoneInfluences','MorphTargets','Number of Keys',
              'Source Frame Rate','Duration','NumChannels','SampleRate','CompressionSettings','SRGB',
              'Dimensions','SourceFormat','SourceCompression','TextureGroup','BlendMode','LightingModel',
              'ShadingModel','TwoSided','MaterialDomain','Parent','Skeleton','PhysicsAsset','NaniteEnabled',
              'EffectType','NumEmitters','NumGPUSims','NumCPUSims','Looping','bLooping','bAutoDeactivate']:
        if k in tags and len(tags[k])<512:data[k]=tags[k]
    source=[]
    try:archive=json.loads(tags.get('AssetImportData') or '[]')
    except ValueError:archive=[]
    if isinstance(archive,list):
        for rec in archive:
            if not isinstance(rec,dict):continue
            path=rec.get('RelativeFilename','').replace('\\','/')
            pieces=path.split('/')
            hints=next((i for i,p in enumerate(pieces)if p in ('SourceAssets','ArtProduction','Tools')),None)
            if path:source.append(dict(file=pieces[-1],hint='/'.join(pieces[hints:]) if hints is not None else None,import_md5=rec.get('FileMD5')or None))
    if source:data['imported_from']=source
    return data
def parse(q,package):
    l,c,istep,estep=layout(q)
    need(header_length(q)==len(q),package)
    legacy,ue4,ue5=l
    if legacy!=-9:c+=4
    stored,c=string(q,c)
    flags,count,off=struct.unpack_from('<iii',q,c)
    c+=12;soft_paths=None
    if ue5>=1008:
        soft_paths=struct.unpack_from('<ii',q,c);c+=8
    if ue4>=516:_,c=string(q,c)
    ec,ep,ic,ip=struct.unpack_from('<iiii',q,c+8)
    dep_at=c+(44 if ue5>=1017 else 24)
    dep,soft_n,soft_p,search=struct.unpack_from('<iiii',q,dep_at)
    need(0<count<=1000000 and c<off<=ip<=ep<=dep<=len(q),package)
    need(0<=ic and 0<ec and ep-ip==ic*istep and dep-ep==ec*estep,(package,ic,ec))
    names=[]
    for _ in range(count):
        v,off=string(q,off);off+=4;names.append(v)
    def fname(pos):
        ix,no=struct.unpack_from('<ii',q,pos);need(0<=ix<count and no>=0,(ix,no))
        return names[ix]+('_'+str(no-1)if no else'')
    imports=[]
    for j in range(ic):
        a=ip+j*istep
        imports.append((fname(a),fname(a+8),num(q,a+16),fname(a+20),
                        fname(a+28)if istep>=36 else'None',num(q,a+36)if istep>=40 else 0))
    links=defaultdict(set);external=set()
    def edge(key,how):
        if not key or key==package or key.startswith('/Script/') or not key.startswith('/'):return
        if key.startswith('/Game/'):links[key].add(how)
        else:external.add(key)
    # FPackageIndex negative values reference import slots. Follow the outer chain to the package.
    owners=[]
    for j,(script,cls,outer,obj,explicit,optional)in enumerate(imports):
        owner=explicit if explicit.startswith('/')else None
        ref=-(j+1);seen=set()
        while ref<0:
            need(-ref<=ic and ref not in seen,(ref,package));seen.add(ref)
            _,parent_type,ref,name,over,_=imports[-ref-1]
            if parent_type=='Package'and name.startswith('/'):owner=name;break
            if over.startswith('/'):owner=over;break
        owners.append(owner)
        edge(owner,('optional:'if optional else'import:')+cls)
    need(0<=soft_n<=count and (not soft_n or 0<soft_p<=len(q)-soft_n*8),package)
    for j in range(soft_n):edge(fname(soft_p+8*j),'soft-package')
    if soft_paths:
        size,at=soft_paths
        need(0<=size<=1000000 and (not size or at==off),package)
        for _ in range(size):
            key=fname(at);attr=fname(at+8);sub,at=string(q,at+16)
            edge(key,'soft-object')
    classes=Counter();roots=[];signatures=[]
    for j in range(ec):
        a=ep+j*estep;ref=num(q,a);outer=num(q,a+12);name=fname(a+16)
        need(-ic<=ref<=ec,package)
        cls=imports[-ref-1][3] if ref<0 else (fname(ep+(ref-1)*estep+16)if ref else'Class')
        classes[cls]+=1
        if not outer:roots.append((name,cls,j))
        if cls.startswith(('MaterialExpression','NiagaraEmitter','NiagaraRenderer','NiagaraScript','NiagaraSystem','NiagaraSprite','NiagaraMesh','NiagaraRibbon','NiagaraLight','NiagaraComponent','NiagaraDecal','NiagaraDataInterface')):
            signatures.append((name,cls,j))
    stem=package.rsplit('/',1)[-1]
    own=[r for r in roots if r[0].casefold()==stem.casefold()]
    need(len(own)==1,(package,roots[:4]))
    kind=own[0][1];cls,tags=registry(q,own[0][0],kind)
    # The DependsMap is one array of import/export indices per serialized export.
    # Annotate links to emitters, materials and renderers without claiming runtime residency.
    use=defaultdict(set)
    if dep and ep<dep and dep<len(q):
        at=dep
        for j in range(ec):
            a=ep+j*estep;ref=num(q,a)
            cname=imports[-ref-1][3] if ref<0 else 'local'
            cnt=num(q,at);at+=4
            need(0<=cnt<=ec+ic and at+cnt*4<=len(q),(package,j,cnt))
            for (idx,)in struct.iter_unpack('<i',q[at:at+4*cnt]):
                need(-ic<=idx<=ec,package)
                if idx<0:
                    target=owners[-idx-1]
                    if target in links:use[target].add(cname)
            at+=4*cnt
        if soft_n:need(at<=soft_p,(at,soft_p,package))
    hints=sorted(set(s for s in names if s.startswith('/Game/')and s!=package and s not in links))
    row=dict(type=kind,format=[legacy,ue4,ue5],export_count=ec,import_count=ic,registry_class=cls,
        attributes=clean_tags(tags),dependencies={k:sorted(v) for k,v in links.items()},consumers={k:sorted(v)for k,v in use.items()},
        external=sorted(external),name_only=hints)
    if stored not in ('','None',package):row['stored_package_name']=stored
    if signatures:
        row['components']=dict(sorted(Counter(t for _,t,_ in signatures).items()))
        row['controls']=sorted(set(s for s in names if s.startswith('User.')and len(s)<140))
    return row
