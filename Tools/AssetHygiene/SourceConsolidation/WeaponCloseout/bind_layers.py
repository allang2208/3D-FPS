"""Editable FReferenceSkeleton arrays. Mesh order has priority over Skeleton order for vertex weights."""
import re,struct,math
def need(x,m):
    if not x:raise ValueError(m)
def num(b,p):return struct.unpack_from('<i',b,p)[0]
def val(b,p):
    size=num(b,p);p+=4
    n=size if size>=0 else -size*2
    need(0<=n<8192 and p+n<=len(b),p)
    return b[p:p+n].decode('latin1' if size>=0 else 'utf-16-le').rstrip('\0'),p+n,size<0
def names(b):
    p=val(b,52+num(b,48)*20)[1]+4
    count=num(b,p);p=num(b,p+4)
    need(0<count<=500000,count)
    table=[]
    for _ in range(count):
        s,p,_=val(b,p);p+=4;table.append(s)
    return table
def skeleton(b,num_bones=None):
    table=names(b);out=[]
    for pat in re.finditer(b'\x00\x00....\x00\x00\x00\x00\xff\xff\xff\xff',b,re.S):
        p=pat.start()-2
        if p<num(b,44):continue
        cnt=num(b,p)
        if not 0<cnt<=4096 or num_bones and cnt!=num_bones:continue
        start=p;p+=4
        try:
            bones=[]
            for j in range(cnt):
                ix,ext,parent=struct.unpack_from('<iii',b,p);p+=12
                need(0<=ix<len(table) and 0<=ext<100000000 and (-1 if not j else 0)<=parent<j,j)
                orig,p,wide=val(b,p)
                k=table[ix]+('_'+str(ext-1)if ext else'')
                need(k and len(k)<512,k)
                bones.append(dict(key=k,name=table[ix],index=ix,number=ext,parent=parent,export=orig,wide=wide))
            need(num(b,p)==cnt,cnt);p+=4
            for rec in bones:
                t=struct.unpack_from('<10d',b,p);p+=80
                need(all(math.isfinite(v)for v in t) and abs(sum(x*x for x in t[:4])-1)<0.001,t)
                rec.update(xyzw=list(t[:4]),cm=list(t[4:7]),scale=list(t[7:]))
            segment=b[start:p]
            need(build(bones)==segment,'bind layer storage')
            out.append((start,bones,segment))
        except (ValueError,struct.error,UnicodeError):pass
    need(len(out)==1,('reference skeleton',num_bones,len(out)))
    return out[0]
def build(bones):
    data=bytearray(struct.pack('<i',len(bones)))
    for j,q in enumerate(bones):
        raw=(q['export']+'\0').encode('utf-16-le'if q['wide']else'latin1') if q['export']else b''
        need(q['key']==q['name']+('_'+str(q['number']-1) if q['number'] else'')and (-1 if not j else 0)<=q['parent']<j,q['key'])
        data.extend(struct.pack('<iiii',q['index'],q['number'],q['parent'],-len(raw)//2 if q['wide']else len(raw)))
        data.extend(raw)
    data.extend(struct.pack('<i',len(bones)))
    for q in bones:data.extend(struct.pack('<10d',*q['xyzw'],*q['cm'],*q['scale']))
    return bytes(data)
