"""Lossless UV and tangent channel profiles for the pinned Blender toolchain.
Only geometry attributes may be replaced. All other node payloads remain as exported.
"""
from pathlib import Path
import struct, zlib, hashlib, json
import numpy as np

def digest(b):return hashlib.sha256(b).hexdigest()

def stream(blob,delta=None):
    if blob[:23]!=b'Kaydara FBX Binary  \0\x1a\0':raise ValueError('Binary FBX required')
    big=struct.unpack_from('<I',blob,23)[0]>=7500
    header=struct.Struct('<QQQB'if big else'<IIIB')
    widths=dict(D=8,I=4,F=4,L=8,Y=2,C=1)
    out=bytearray(blob[:27]);values=[];early=delta is not None
    def node(pos,chain):
        end,num,span,cap=header.unpack_from(blob,pos)
        if not end:raise ValueError('Unexpected node terminator')
        start=len(out)
        post=pos+header.size
        name=blob[post:post+cap].decode()
        chain=chain+[name]
        out.extend(blob[pos:post+cap]);at=post+cap
        first=len(out)
        count=at+span
        for _ in range(num):
            before=at;t=chr(blob[at]);at+=1
            if t in 'SR':at+=4+struct.unpack_from('<I',blob,at)[0]
            elif t in widths:at+=widths[t]
            elif t in 'fdilbc':
                length,method,size=struct.unpack_from('<III',blob,at)
                at+=12;data=blob[at:at+size];at+=size
                if chain[:2]==['Objects','Geometry'] and name in ('Tangents','Binormals','UV','UVIndex'):
                    raw=zlib.decompress(data) if method else data
                    if early:
                        kind,attr,ln,value=delta[len(values)]
                        if attr!=name or kind!=t:raise ValueError('Different FBX structure')
                        values.append((kind,attr,ln,value))
                        block=zlib.compress(value,1)
                        out.extend(t.encode()+struct.pack('<III',ln,1,len(block))+block)
                        continue
                    values.append((t,name,length,raw))
            else:raise ValueError(t)
            out.extend(blob[before:at])
        if at!=count or end>len(blob):raise ValueError('Bad FBX length')
        props=len(out)-first
        while at+header.size<=end and header.unpack_from(blob,at)[0]:
            at=node(at,chain)
        if at>end:raise ValueError('Invalid nesting')
        out.extend(blob[at:end]);header.pack_into(out,start,len(out),num,props,cap)
        return end
    pos=27
    while header.unpack_from(blob,pos)[0]:pos=node(pos,[])
    if not early:return values
    if len(delta)!=len(values):raise ValueError('Unexpected FBX array count')
    # Preserve Blender's footer and its 16-byte alignment after updating all node offsets.
    out.extend(blob[pos:pos+header.size+16]);pos+=header.size+16
    out.extend(b'\0'*(16-len(out)%16))
    pos+=16-pos%16;out.extend(blob[pos:])
    return bytes(out)

def encode(original,trial,outfile):
    # Profiles keep only the four approved channels. These are artist inputs:
    # UV deduplication and tangent frames on collapsed UV islands can vary between exports.
    arrays=stream(original.read_bytes())
    header=[];data=[]
    for t,key,n,raw in arrays:
        vec=np.frombuffer(raw,dtype={'d':'<f8','f':'<f4','i':'<i4'}[t])
        packed=vec.astype('<f4')if t=='d'else vec
        if not np.array_equal(packed.astype(vec.dtype),vec):raise ValueError('Cannot pack basis losslessly')
        # Byte-plane differences preserve repeated coordinates and indices.
        if t=='i':
            encoded=np.diff(packed.view('<u4'),prepend=np.uint32(0)).view(np.uint8).reshape(-1,4).T.copy().tobytes()
        else:
            encoded=packed.tobytes()
        compressed=zlib.compress(encoded,4)
        header.append([t,key,n,len(compressed),digest(raw)])
        data.append(compressed)
    h=json.dumps(header).encode()
    outfile.write_bytes(struct.pack('<I',len(h))+h+b''.join(data))
    return dict(file=outfile.name,sha256=digest(outfile.read_bytes()),members=len(arrays),length=outfile.stat().st_size)

def restore(trial,patch,out):
    current=trial.read_bytes();head=patch.read_bytes()
    n=struct.unpack_from('<I',head)[0]
    plan=json.loads(head[4:4+n]);at=4+n;target=[]
    fresh=stream(current)
    if len(plan)!=len(fresh):raise ValueError('Different export structure')
    for (t,key,length,size,expected),(kind,k,count,raw) in zip(plan,fresh):
        # Index-to-direct UV tables may be stored in different order.
        if (kind,k)!=(t,key) or (k!='UV'and count!=length):raise ValueError(('Toolchain changed',trial.name,key))
        body=zlib.decompress(head[at:at+size]);at+=size
        arr=np.frombuffer(body,dtype=np.uint8).reshape(4,-1).T.copy().view('<u4').reshape(-1)
        vec=np.cumsum(arr,dtype='<u4') if t=='i' else np.frombuffer(body,dtype='<u4')
        if len(vec)!=length:raise ValueError('Invalid basis length')
        recovered=vec.view('<f4').astype('<f8').tobytes() if t=='d' else vec.tobytes()
        if digest(recovered)!=expected:raise ValueError('Basis checksum')
        target.append((t,key,length,recovered))
    if len(head)!=at:raise ValueError('Unexpected basis length')
    result=stream(current,target)
    if stream(result)!=target:raise ValueError('Unstable FBX rewrite')
    with out.open('xb')as f:f.write(result)
