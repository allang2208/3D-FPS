"""Recover portable static geometry, package bindings and local scene transforms.

Reads only the pinned physical input tree. Exchange files never replace UE packages.
The active UE assets remain authoritative for collision, effects, material graphs,
lighting, external actor loading and procedural spawning.
"""
from pathlib import Path
import argparse,hashlib,sys,json,struct,os,re,math
HERE=Path(__file__).resolve().parent
TOOLS=HERE.parent
for source in ('ArcanaRetirement/Monster','SiteNPCIcons/SD-HEDGE-R01','FieldWorks','WeaponCloseout'):
    sys.path.insert(0,str(TOOLS/source))
from formats import package_names,string,fname,u32
from blocks import blocks,decode
from recover_mesh import rebuild,sha
from scene_layout import parse as scene
def serialize(v):
    return json.dumps(v,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
def safe(root,name):
    if '\\'in name or ':'in name or name.startswith('/') or any(t in ('..','.','')for t in name.split('/')):raise ValueError(name)
    f=root/name
    if f.resolve()!=f:raise ValueError('Refusing links: '+str(f))
    return f
def inspect_current(raw,name):
    names,pos=package_names(raw)
    _,off=string(raw,pos+16)
    ec,eo,ic,io=struct.unpack_from('<4i',raw,off+8)
    if eo-io!=40*ic or u32(raw,off+28)-eo!=112*ec:raise ValueError((name,'package summary'))
    imp={-j-1:(fname(raw,io+j*40+20,names),fname(raw,io+j*40+8,names),u32(raw,io+j*40+16))for j in range(ic)}
    exp={j+1:(u32(raw,eo+j*112),fname(raw,eo+j*112+16,names),u32(raw,eo+j*112+12),*struct.unpack_from('<qq',raw,eo+j*112+28))for j in range(ec)}
    def cls(k):return imp[k][0] if k in imp else exp[k][1] if k in exp else 'None'
    deps=sorted(set(p[0]for p in imp.values() if p[0].startswith('/Game/')))
    kinds=[cls(v[0]) for v in exp.values()]
    kind='map' if name.endswith('.umap')else 'mesh' if 'StaticMesh'in kinds else 'external' if name.startswith('__ExternalActors__/')else 'package'
    row=dict(file=name,sha=sha(raw),kind=kind,dependencies=deps,exportCount=len(kinds))
    return row
def old_surface(raw,name,write):
    import zlib
    key=struct.pack('<QQ',0x9e2a83c1,131072)
    if raw.count(key)!=1:raise ValueError('Legacy block not unique')
    pos=raw.index(key)
    packed,unpacked=struct.unpack_from('<QQ',raw,pos+16)
    if not 0<unpacked<2**30:raise ValueError('Size limit')
    count=(unpacked+131071)//131072
    parts=[struct.unpack_from('<QQ',raw,pos+32+i*16)for i in range(count)]
    offset=pos+32+16*count
    if sum(a for a,b in parts)!=packed or sum(b for a,b in parts)!=unpacked:raise ValueError('Broken block')
    chunks=[]
    for a,b in parts:
        body=zlib.decompress(raw[offset:offset+a])
        if len(body)!=b:raise ValueError(name)
        chunks.append(body)
        offset+=a
    rebuilt=b''.join(chunks)
    write(name+'.source.bin',rebuilt)
    write(name,raw)
    return dict(unpacked=unpacked,blocks=len(parts),sourceSHA=sha(rebuilt),format='UE4 legacy source stream',original=sha(raw))
def exchange(raw,name,write):
    version=struct.unpack_from('<i',raw,4)[0]
    if version in (-7,-8):
        marker=20 if version==-7 else 24
        meta=marker+4+20*u32(raw,marker)
        _,q=string(raw,meta+4)
        count,offset=struct.unpack_from('<ii',raw,q+4)
        if not 0<count<100000 or not 0<offset<u32(raw,meta):raise ValueError('Unsupported legacy table')
        names=[]
        for _ in range(count):
            v,offset=string(raw,offset);offset+=4
            names.append(v)
        row=dict(file=name,sha=sha(raw),kind='mesh',dependencies=sorted(set(v for v in names if v.startswith('/Game/'))),legacy=version)
        if version==-7:
            row.update(kind='legacySource',legacyData=old_surface(raw,name,write))
            return row
    else:
        row=inspect_current(raw,name)
    kind=row['kind']
    if kind in ['map','external']:
        result=scene(raw,'SITE')
        row.update(entities=len(result['entities']),components=sum('mesh'in e for e in result['entities']),instances=sum(len(e.get('localInstanceMatrices',[]))for e in result['entities']))
        blob=serialize(result)
        row['layout']=sha(blob)
        write(name+'.layout.json',blob)
    if kind=='mesh':
        meshes=[]
        for block in blocks(raw):
            parts=decode(raw,block)
            first=next(parts)
            if not first.startswith(b'\x07\x00\x00\x00\x09\x00\x00\x00Vertices\x00'):continue
            data=first+b''.join(parts)
            from recover_mesh import header
            start,desc=header(data,'ImportedMaterialSlotName')
            count=desc[2]
            view=data
            if version==-8:
                if desc[:6]!=(6,1,count,1,1,count):raise ValueError('Unknown old material names')
                view=data[:start+24]+struct.pack('<I',count)+data[start+24:]
            elif desc[-1]==1 and count>1:
                null=struct.pack('<i',5)+b'None\0'
                if desc!=(6,1,count,1,1,count,1) or data[start+28:]!=null*2+struct.pack('<i',32):
                    raise ValueError(('Unexpected compact import names',name))
                # UE serializes an all-default attribute once. Expand only in memory.
                view=data[:start+24]+struct.pack('<I',count)+null*count+null+struct.pack('<I',32)
            glb,details=rebuild(view,Path(name).stem+'_LOD'+str(len(meshes)))
            if view is not data:
                details.update(nativeDigest=sha(data),compactSlotNames=(version!=-8),legacyNameTable=(version==-8))
            del view
            write(name+'.LOD'+str(len(meshes))+'.glb',glb)
            meshes.append(details)
            del glb,data
        if not meshes:raise ValueError((name,'no editable LOD stream'))
        row['meshes']=meshes
        row['sourceTags']=list(dict.fromkeys(re.findall(r'"RelativeFilename"\s*:\s*"([^"]+)"',raw[:240000].decode('latin1'))))
    return row
def derive(index,root,dest=None):
    index=json.loads(Path(index).read_bytes());root=Path(root).absolute()
    if root.resolve()!=root:raise ValueError(root)
    if dest:
        dest=Path(dest).absolute()
        if dest.parent!=HERE.parents[3]/'Work' or dest.exists() or dest.resolve()!=dest:raise ValueError('New direct Work subdirectory required')
        dest.mkdir()
    def write(name,raw):
        if dest:
            f=safe(dest,name);f.parent.mkdir(parents=True,exist_ok=True)
            with f.open('xb')as file:file.write(raw)
            if sha(f.read_bytes())!=sha(raw):raise IOError(f)
    rows=[];failed=[]
    for name,item in index['packages'].items():
        raw=safe(root,name).read_bytes()
        if sha(raw)!=item['sha']:raise ValueError('Changed source: '+name)
        try:
            out=exchange(raw,name,write)
            if 'contract'in item and sha(serialize(out))!=item['contract']:raise ValueError('Different export')
            rows.append(out)
        except Exception as exc:
            failed.append(dict(file=name,error=str(exc)[:280]))
    return dict(id=index['id'],records=rows,failures=failed)
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('index',type=Path)
    ap.add_argument('physical_content',type=Path)
    ap.add_argument('--output',type=Path)
    args=ap.parse_args()
    result=derive(args.index,args.physical_content,args.output)
    sys.stdout.buffer.write(serialize(result))
    if result['failures']:sys.exit(2)
