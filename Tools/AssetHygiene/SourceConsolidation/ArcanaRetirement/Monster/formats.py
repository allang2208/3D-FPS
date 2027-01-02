"""Read-only package readers for pre-existing FPSGAME editor assets.
The reference skeleton is indexed in the asset's own order. The animation sidecar
retains UE channel order and tick times. No renderer, engine, cache or registry process."""
import struct,hashlib,re,math,json
from pathlib import Path

def need(x,m):
    if not x:raise ValueError(m)

def digest(b):return hashlib.sha256(b).hexdigest()
def u32(b,p):return struct.unpack_from('<i',b,p)[0]
def string(b,p):
    n=u32(b,p);p+=4
    size=abs(n)*(2 if n<0 else 1)
    need(0<=size<=len(b)-p and size<67108864,(p,n))
    return b[p:p+size].decode('utf-16-le'if n<0 else 'latin1').rstrip('\0'),p+size

def package_names(b):
    need(b[:4]==b'\xc1\x83\x2a\x9e' and u32(b,4)==-9,'format')
    _,start=string(b,52+20*u32(b,48))
    q=start+4
    count,offset=struct.unpack_from('<ii',b,q)
    need(0<count<=1000000 and 0<offset<u32(b,44),count)
    names=[]
    for _ in range(count):
        value,offset=string(b,offset)
        offset+=4;names.append(value)
    return names,q

def fname(b,at,names):
    i,n=struct.unpack_from('<ii',b,at)
    need(0<=i<len(names) and n>=0,(at,i,n))
    return names[i]+('_'+str(n-1)if n else'')

def properties(b,stem):
    raw=(stem+'\0').encode('utf8')
    for match in reversed(list(re.finditer(re.escape(struct.pack('<i',len(raw))+raw),b))):
        try:
            cls,pos=string(b,match.end())
            if not cls.startswith('/Script/'):continue
            count=u32(b,pos);pos+=4
            need(0<=count<=16384,count)
            row={}
            for _ in range(count):
                key,pos=string(b,pos)
                val,pos=string(b,pos)
                need(key and key not in row,key)
                row[key]=val
            return cls.split('.')[-1],row
        except (struct.error,UnicodeError,ValueError):continue
    raise ValueError('no package record '+stem)

def imports(b,names,q):
    # 5.8 editor package. Detect serialized localization GUID rather than assume
    # its presence. Use import object outers, not arbitrary /Game text matches.
    candidates=[q+16]
    if 0<=u32(b,q+16)<=257:
        candidates.insert(0,string(b,q+16)[1])
    for base in candidates:
        count,at=struct.unpack_from('<ii',b,base+16)
        x=u32(b,base+12)
        if 0<=count<500000 and 0<at<=x<=len(b) and x-at==40*count:break
    else:raise ValueError('unsupported import table')
    entries=[]
    for i in range(count):
        p=at+40*i
        entries.append((fname(b,p+8,names),fname(b,p+20,names),u32(b,p+16),fname(b,p+28,names)))
    edges={};symbols=set()
    for k,(kind,name,outer,package) in enumerate(entries):
        if kind=='Package':continue
        key=k;guard=set()
        while outer<0:
            need(outer not in guard and -outer<=len(entries),'import graph cycle')
            guard.add(outer);key=-1-outer;outer=entries[key][2]
        top=entries[key][1]
        p=top if top.startswith('/') else package
        if p.startswith('/Game/'):edges.setdefault(p,set()).add(kind)
        elif p=='/Script/FPSGAME':symbols.add(name)
    soft_count,soft_at=struct.unpack_from('<ii',b,base+48)
    need(0<=soft_count<500000 and (not soft_count or 0<soft_at<=len(b)-8*soft_count),'soft package entries')
    soft=set()
    for i in range(soft_count):
        p=fname(b,soft_at+i*8,names)
        if p.startswith('/Game/'):soft.add(p)
    return {s:sorted(edges[s])for s in sorted(edges)},sorted(soft),sorted(symbols)

def rigs(b,names,expected):
    """Extract full FReferenceSkeleton info, preserving local translation in cm."""
    head=u32(b,44)
    marker=b'\0\0....\0\0\0\0\xff\xff\xff\xff'
    # Package editor streams can exceed 1GB. The anchor only needs the FName index of bone zero.
    matches=re.compile(marker,re.S).finditer(b,head)
    for m in matches:
        start=m.start()-2
        if start<head:continue
        count=u32(b,start)
        if not 0<count<=8192 or expected and count!=expected:continue
        try:
            labels=[];slots=[];cursor=start+4
            for j in range(count):
                i,number,parent=struct.unpack_from('<iii',b,cursor)
                need(0<=i<len(names)and 0<=number<1000000 and (-1 if not j else 0)<=parent<j,'bone')
                export,pos=string(b,cursor+12)
                need(len(export)<8192,'bone label')
                label=names[i]+('_'+str(number-1)if number else'')
                labels.append(label)
                slots.append([label,parent,export,i,number,u32(b,cursor+12)])
                cursor=pos
            need(u32(b,cursor)==count and len(set(labels))==count,'bind array')
            cursor+=4
            poses=[]
            for j in range(count):
                v=struct.unpack_from('<10d',b,cursor);cursor+=80
                need(all(math.isfinite(f)for f in v) and abs(sum(q*q for q in v[:4])-1)<.002,'rotation')
                poses.append(list(v))
            return dict(rows=slots,poses=poses,offset=start,bytes=cursor-start,stream=digest(b[start:cursor]))
        except (ValueError,UnicodeError,struct.error):continue
    raise ValueError('missing reference skeleton')

def rebuild_rig(t):
    """Recompose the exported bind bytes from the physical numeric arrays."""
    rows=t['rows'];n=len(rows)
    need(n==len(t['poses'])and n>0,'bind row count')
    result=bytearray(struct.pack('<i',n))
    for j,(bone,parent,export,idx,suffix,ln)in enumerate(rows):
        need((-1 if not j else 0)<=parent<j and bone,'bone parent')
        data=(export+'\0').encode('utf-16-le'if ln<0 else 'latin1') if ln else b''
        need(len(data)==abs(ln)*(2 if ln<0 else 1),bone)
        result.extend(struct.pack('<iiii',idx,suffix,parent,ln))
        result.extend(data)
    result.extend(struct.pack('<i',n))
    for row in t['poses']:result.extend(struct.pack('<10d',*row))
    need(len(result)==t['bytes'] and digest(result)==t['stream'],'bind roundtrip')
    return bytes(result)

def channels(b,labels,export=False):
    """Read ControlRig TRS keys and regenerate channel headers/values, retaining all tangent bytes.
    Optional export records are compact JSON numeric arrays intended for editing."""
    required=['TransformParameterNamesAndCurves','ArrayProperty','StructProperty','TransformParameterNameAndCurves','None',
        'ParameterName','NameProperty','MovieSceneFloatChannel','Translation','Rotation','Scale']
    if not all(k in labels for k in required):raise ValueError('no transform channel model')
    ids={k:labels.index(k) for k in required}
    head=u32(b,44)
    ref=struct.pack('<ii',ids['TransformParameterNamesAndCurves'],0)
    chunks=[]
    for m in re.compile(re.escape(ref)).finditer(b,head):
        p=m.start()
        if p+61>len(b):continue
        if u32(b,p+8)==ids['ArrayProperty']and u32(b,p+20)==ids['StructProperty']and u32(b,p+32)==ids['TransformParameterNameAndCurves']:chunks.append(p)
    need(len(chunks)==1,'multiple or missing control models')
    tag=chunks[0];start=tag+61;end=start+u32(b,tag+56)
    n=u32(b,start);p=start+4
    need(b[tag+60]==0 and end<=len(b) and 0<n<8192,'model header')
    family={ids[k]:i for i,k in enumerate(('Translation','Rotation','Scale'))}
    curves={};total=0;first=None;last=None
    signature=hashlib.sha256();prior=start
    for j in range(n):
        ctrl=None;keys={};used=0
        while u32(b,p)!=ids['None']:
            code=u32(b,p)
            if code==ids['ParameterName']:
                need(u32(b,p+8)==ids['NameProperty']and u32(b,p+20)==8 and b[p+24]==0,'parameter')
                ctrl=fname(b,p+25,labels);p+=33;continue
            need(code in family and u32(b,p+8)==ids['StructProperty']and u32(b,p+20)==ids['MovieSceneFloatChannel'],'channel')
            size=u32(b,p+44);mode=b[p+48]
            need(mode in (8,9),'flags')
            axis=u32(b,p+49)if mode==9 else 0
            need(0<=axis<3,'axis')
            key='TRS'[family[code]]+'XYZ'[axis]
            need(key not in keys,key)
            p+=49+4*(mode==9)
            width,count=struct.unpack_from('<ii',b,p+2)
            need(width==4 and 0<=count<=1000000 and size==38+32*count and p+size<=end,'sample size')
            t0=p+10;v0=t0+4*count+8
            need(struct.unpack_from('<ii',b,v0-8)==(28,count),'key record size')
            default,has,num,den,show=struct.unpack_from('<fiiii',b,p+size-20)
            need(has in (0,1)and den>0 and show in (0,1) and math.isfinite(default),'rate')
            signature.update(b[prior:p+2]);signature.update(struct.pack('<ii',4,count))
            times=b[t0:v0-8];attr=b[v0:p+size-20]
            signature.update(times);signature.update(struct.pack('<ii',28,count));signature.update(attr)
            signature.update(struct.pack('<fiiii',default,has,num,den,show))
            if count:
                f0=u32(times,0);f1=u32(times,-4)
                first=min(first,f0)if first is not None else f0;last=max(last,f1)if last is not None else f1
            if export:
                item=dict(default=default,has_default=bool(has),rate=[num,den],tick=list(struct.unpack('<'+str(count)+'i',times)),
                          values=[v[0]for v in struct.iter_unpack('<f24x',attr)],handles=[attr[t+4:t+28].hex() for t in range(0,len(attr),28)],
                          extrapolation=list(b[p:p+2]),flags=show,offset=p-start)
                keys[key]=item
            else:keys[key]=count
            used+=count;total+=count;p+=size;prior=p
        need(ctrl and ctrl not in curves and len(keys)==9,'nine channels per control')
        curves[ctrl]=keys if export else used
        p+=8
    signature.update(b[prior:p])
    need(p==end and signature.hexdigest()==digest(b[start:p]),'animation stream mismatch')
    item=dict(offset=start,bytes=p-start,stream=signature.hexdigest(),controls=n,channels=n*9,samples=total,first_tick=first,last_tick=last)
    if export:item['tracks']=curves
    else:item['control_keys']=curves
    return item
