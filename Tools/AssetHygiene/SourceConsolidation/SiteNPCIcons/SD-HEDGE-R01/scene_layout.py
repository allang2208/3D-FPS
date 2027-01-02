"""Compile exchange layouts from the two saved UE 5.8 subjects and the windmill site.
Input is the current map plus source routing. No cooked package, UE, or backup access.
The result preserves UE local component and instance space, not world-space gameplay.
"""
from pathlib import Path
import sys,re,struct,json,math,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parent))
from formats import package_names,string,fname,u32
def digest(raw):return hashlib.sha256(raw).hexdigest()
def parse(raw,kind):
    names,q=package_names(raw)
    _,c=string(raw,q+16)
    ec,eo,ic,io=struct.unpack_from('<4i',raw,c+8)
    assert eo-io==40*ic and u32(raw,c+28)-eo==112*ec,(kind,c,ec,eo,ic,io)
    imports={-j-1:(fname(raw,io+j*40+20,names),fname(raw,io+j*40+8,names),u32(raw,io+j*40+16))for j in range(ic)}
    exports={j+1:(u32(raw,eo+j*112),fname(raw,eo+j*112+16,names),u32(raw,eo+j*112+12),*struct.unpack_from('<qq',raw,eo+j*112+28)) for j in range(ec)}
    def classname(k):return imports[k][0] if k in imports else exports[k][1] if k in exports else 'None'
    def prop(r,s):
        if s not in names:return -1
        return r.find(struct.pack('<ii',names.index(s),0))
    def vector(r,s):
        pos=prop(r,s)
        if pos>=0 and pos+73<=len(r) and u32(r,pos+44)==24 and fname(r,pos+8,names)=='StructProperty':
            return struct.unpack_from('<ddd',r,pos+49)
    def label(r):
        if 'ActorLabel' not in names:return ''
        marker=struct.pack('<ii',names.index('ActorLabel'),0)
        for m in re.finditer(re.escape(marker),r):
            at=m.start()
            if at+29<=len(r) and u32(r,at+8)==names.index('StrProperty'):
                value,end=string(r,at+25)
                if end-at==25+u32(r,at+20):return value
        return ''
    members={};entries=[];labels={};used=set()
    for idx,(k,n,parent,size,offset)in exports.items():
        r=raw[offset:offset+size];cls=classname(k)
        if kind=='WIND' and 'Windmill' not in cls and 'Windmill' not in n:continue
        item=label(r)
        if item:labels[idx]=item
        if kind=='WIND' and ('Windmill' in cls or 'Windmill' in n):used.add(idx)
    for idx,(k,n,parent,size,offset)in exports.items():
        cls=classname(k)
        if kind=='WIND' and idx not in used and parent not in used:continue
        r=raw[offset:offset+size]
        record={'export':idx,'class':cls,'name':n,'outer':parent}
        if idx in labels:record['label']=labels[idx]
        if parent in labels:record['ownerLabel']=labels[parent]
        for key in ('RelativeLocation','RelativeRotation','RelativeScale3D'):
            v=vector(r,key)
            if v:record[key]=v
        if 'MeshComponent' in cls:
            pos=prop(r,'StaticMesh')
            if pos>=0 and u32(r,pos+20)==4:
                mesh=u32(r,pos+25)
                if mesh in imports and imports[mesh][1]=='StaticMesh':
                    pkg=imports[imports[mesh][2]][0]
                    record['mesh']=pkg;members.setdefault(pkg,[]).append(idx)
            if 'InstancedStaticMeshComponent' in cls:
                groups=[]
                for m in re.finditer(re.escape(struct.pack('<i',128)),r):
                    off=m.start()+8
                    if off>len(r):continue
                    count=u32(r,off-4)
                    if not (0<count<=(len(r)-off)//128):continue
                    matrices=list(struct.iter_unpack('<16d',r[off:off+128*count]))
                    if not all(p[3]==p[7]==p[11]==0 and p[15]==1 and all(map(math.isfinite,p))for p in matrices):continue
                    groups.append(matrices)
                assert len(groups)<=1,(idx,len(groups))
                if groups:record['localInstanceMatrices']=groups[0]
        entries.append(record)
    return {'mapHash':digest(raw),'imports':sorted(i[0]for i in imports.values()if i[0].startswith('/Game/') and(kind!='WIND'or 'Windmill' in i[0])),'meshUsers':members,'entities':entries}
if __name__=='__main__':
    root=Path(__file__).resolve().parent
    kind=sys.argv[1]
    cfg=json.loads((root/'recipe.json').read_bytes())
    result=parse((root/'level.umap').read_bytes(),kind)
    source=(root/'generator.cpp').read_text(encoding='utf-8-sig')
    result['routes']=sorted(set(re.findall(r'TEXT\("((?:(?:HM_|CAV_|VillageWindmill\.)[a-zA-Z0-9_.]*|[MT][0-9]+))"\)',source)))
    result['references']=sorted(set(re.findall(r'/Game/[a-zA-Z0-9_/]+',source)))
    result['generatorHash']=digest((root/'generator.cpp').read_bytes())
    (root/'exchange.json').write_text(json.dumps(result,separators=(',',':'),ensure_ascii=False,sort_keys=True,allow_nan=False),encoding='utf-8')
