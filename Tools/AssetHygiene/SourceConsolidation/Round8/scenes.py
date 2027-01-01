"""Strict parser for the 5.1 SDNA used by the round 8 source families."""
from r8 import *
from rebuild import Scene
from collections import Counter
import re,math
def field(b,at,n):
    return bytes(b[at:at+n]).split(b'\0',1)[0].decode('utf-8')
def blocks(b):
    require(b[:17]==b'BLENDER17-01v0501','version')
    i=17
    while i+32<=len(b):
        code,t,ptr,n,cnt=struct.unpack_from('<4sIQQQ',b,i)
        require(i+32+n<=len(b),i)
        yield code,t,ptr,i+32,n,cnt
        i+=n+32
    require(i==len(b),('tail',len(b)-i))
def schema(dna):
    # Refuse any change to name sizes, packed list, pointers, block or source type.
    require(digest(dna)=='2941b77090de06aa18f1864d74c3ff1c091bdb78fc5eff7404a53c28db611d17',('SDNA',digest(dna)))
def check_kind(p):
    if p[:8]==b'\x89PNG\r\n\x1a\n' and p[-8:]==b'IEND\xaeB\x60\x82':return 'png'
    if p[:3]==b'\xff\xd8\xff' and p[-2:]==b'\xff\xd9':return 'jpg'
    if p[:4]==b'RIFF' and p[8:12]==b'WEBP' and struct.unpack_from('<I',p,4)[0]+8==len(p):return 'webp'
    return None
def parse(scene):
    b=scene.raw;tab=list(blocks(b))
    require(tab[-1][0]==b'ENDB','ENDB')
    dna,=[row for row in tab if row[0]==b'DNA1']
    schema(b[dna[3]:dna[3]+dna[4]])
    result=dict(images=[],external=[],actions=[],risks=[],libraries=[],excluded=[])
    start=0
    for k,(code,t,ptr,i,n,cnt) in enumerate(tab):
        if code not in [b'IM\0\0',b'AC\0\0',b'LI\0\0',b'SO\0\0',b'OB\0\0',b'ME\0\0',b'MA\0\0',b'AR\0\0',b'VF\0\0',b'MC\0\0',b'CF\0\0',b'VO\0\0']:continue
        name=field(b,i+42,256)
        if any(a in name.upper() for a in ('AKM','A762')):result['risks'].append(name)
        if code==b'AC\0\0':result['actions'].append(name)
        if code==b'LI\0\0':result['libraries'].append(field(b,i+408,1024))
        if code in (b'VF\0\0',b'CF\0\0',b'VO\0\0',b'MC\0\0'):result['risks'].append([code[:2].decode(),name])
        if code==b'SO\0\0' and not any(struct.unpack_from('<QQ',b,i+1432)):
            result['external'].append(['sound',name,field(b,i+408,1024)])
        if code!=b'IM\0\0':continue
        require(t==242 and n==1696 and cnt==1,name)
        file=field(b,i+416,1024)
        if 'AKM' in file.upper() or 'A762' in file.upper():result['risks'].append(file)
        source,itype=struct.unpack_from('<hh',b,i+1488)
        pack,first,last=struct.unpack_from('<QQQ',b,i+1504)
        if not first and not pack:
            if source in (1,2,3,6) and file:result['external'].append(['image',name,file])
            continue
        if source!=1 or itype!=0 or first!=last or not first or not pack or struct.unpack_from('<Q',b,i+24)[0]:
            result['excluded'].append([name,file,source,itype]);continue
        # Packed list node, raw image block, PackedFile. Only alter self-contained sequences.
        nxt=k+1
        while nxt<len(tab) and tab[nxt][0]==b'DATA' and tab[nxt][2]!=first:nxt+=1
        if nxt+2>=len(tab) or tab[nxt][2]!=first:
            result['excluded'].append([name,'list not owned']);continue
        a,v,z=tab[nxt:nxt+3]
        if not (a[0]==v[0]==z[0]==b'DATA' and a[1]==238 and a[4:]==(1056,1) and v[1]==0 and z[1]==696 and z[4:]==(24,1) and z[2]==pack):
            result['excluded'].append([name,'non-local data']);continue
        require(struct.unpack_from('<QQQ',b,a[3])==(0,0,pack),name)
        size,seek,ref,owner=struct.unpack_from('<iiQQ',b,z[3])
        require(size==v[4] and v[2]==ref and a[3]+1056+32==v[3] and v[3]+size+32==z[3],name)
        if size<65536:continue
        data=b[v[3]:v[3]+size]
        kind=check_kind(data)
        if not kind:
            result['excluded'].append([name,'unknown format']);continue
        while start<len(scene.frames) and scene.frames[start][1]<=v[3]:start+=1
        used=0
        for j in range(start,len(scene.frames)):
            lo,hi,c,d=scene.frames[j]
            if lo>=v[3]+size:break
            used+=(min(hi,v[3]+size)-max(lo,v[3]))*(d-c)/(hi-lo)
        result['images'].append(dict(name=name,original=file,sha=digest(data),size=size,kind=kind,used=round(used or size),
            path=i+416,pack=i+1504,first=a[3]-32,payload=v[3],end=z[3]+24))
    return result
def originals(g):
    require(g in GROUPS,g)
    out=REC/g;checks={}
    for prefix in ('','inputs-'):
        receipt=load(out/(prefix+'verified.json'))
        path=out/(prefix+'manifest.json')
        require(sha(path)==receipt['manifestSHA256'],path)
        checks[prefix]=load(path)
    return checks['']
def survey(g):
    records=originals(g)
    rows={}
    for rel,row in records.items():
        if not rel.endswith('.blend'):continue
        p=base(g)/rel
        require(row['path']==str(p) and all(row[k]==v for k,v in ident(p).items()),rel)
        try:
            s=Scene(p)
            require(digest(s.encoded)==row['sha256'],rel)
            meta=parse(s)
            del s
        except Exception as exc:
            print('HOLD',rel,str(exc)[:200]);meta=dict(images=[],risks=[str(exc)],libraries=[],external=[],excluded=[])
        rows[rel]=meta
    dump(REC/g/'survey.json',rows)
    print(g,len(rows),sum(len(x['images']) for x in rows.values()),'external',sum(len(x['external']) for x in rows.values()),'risks',sum(bool(x['risks'] or x['libraries']) for x in rows.values()),'special',sum(len(x['excluded']) for x in rows.values()),flush=True)
if __name__=='__main__':
    for g in sys.argv[1:]:survey(g)
