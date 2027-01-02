"""Offline recovery of the two pre-change copies. No emitter or shader compilation."""
from pathlib import Path
import hashlib, json, struct, sys, zlib
def sha(b):
    return hashlib.sha256(b).hexdigest()

def rebuild(raw, asset):
    # Only the approved UE 5.8 layouts are accepted. Keep opaque Niagara exports intact.
    def i32(p):
        return struct.unpack_from('<i',raw,p)[0]
    def string(p):
        size=i32(p)
        assert size!=0 and abs(size)<16000
        end=p+4+abs(size)*(2 if size<0 else 1)
        coding='utf-16-le' if size<0 else 'latin1'
        value=raw[p+4:end].decode(coding)
        assert value[-1]=='\0'
        return value[:-1],coding,end
    assert raw[:4]==b'\xc1\x83\x2a\x9e' and i32(4)==-9
    package,_,at=string(52+20*i32(48))
    assert package==asset
    count,start=struct.unpack_from('<ii',raw,at+4)
    assert 0<count<6000 and start<i32(44)
    cursor=start; names=[]; encoded=[]
    for _ in range(count):
        name,coding,cursor=string(cursor)
        names.append(name)
        data=(name+'\0').encode(coding)
        length=len(data) if coding=='latin1' else -(len(data)//2)
        encoded.append(struct.pack('<i',length)+data+raw[cursor:cursor+4])
        cursor+=4
    # Package header string can be empty.
    opt=at+20; c=(opt+4 if not i32(opt) else string(opt)[2])
    ec,eo,ic,io=struct.unpack_from('<4i',raw,c+8)
    assert eo-io==40*ic and i32(c+28)-eo==112*ec and cursor<=io
    stream=bytearray(raw[:start]+b''.join(encoded)+raw[cursor:eo])
    assert len(stream)==eo
    exports=[]
    for n in range(ec):
        pos=eo+112*n
        label=names[i32(pos+16)]
        length,offset=struct.unpack_from('<qq',raw,pos+28)
        assert length>=0 and i32(44)<=offset<=offset+length<=len(raw)
        packed=zlib.compress(raw[offset:offset+length])
        exports.append((offset,length,label,n,packed))
        stream.extend(raw[pos:pos+28]+bytes(16)+raw[pos+44:pos+112])
    stream.extend(raw[len(stream):i32(44)])
    hashes=[]
    for offset,length,label,n,packed in sorted(exports):
        if offset<len(stream):raise ValueError('Overlapping exports')
        stream.extend(raw[len(stream):offset])
        payload=zlib.decompress(packed)
        struct.pack_into('<qq',stream,eo+112*n+28,len(payload),len(stream))
        hashes.append((label,length,sha(payload)))
        stream.extend(payload)
    stream.extend(raw[len(stream):])
    assert len(stream)==len(raw) and stream==raw
    return bytes(stream),dict(package=package,bytes=len(stream),sha256=sha(stream),names=count,imports=ic,exports=ec,
                              serializedNames=sha(b''.join(encoded)),exportHash=sha(json.dumps(hashes).encode()),
                              references=sorted(set(k for k in names if k.startswith('/Game/'))))

def recover(root,receipt,destination):
    data=json.loads(receipt.read_bytes())
    destination.mkdir(parents=True,exist_ok=False)
    if destination.resolve()!=destination:raise ValueError('Reparse point in recovery directory')
    results=[]
    for row in data['files']:
        p=root/row['retained']
        if p.resolve()!=p:raise ValueError('Retained path is no longer independent')
        old=p.read_bytes()
        if sha(old)!=row['sha256']:raise ValueError('Retained version changed')
        payload,evidence=rebuild(old,row['asset'])
        out=destination/(Path(row['asset']).name+'.uasset')
        with out.open('xb') as f:f.write(payload)
        if sha(out.read_bytes())!=row['sha256']:raise IOError(out)
        results.append(evidence)
    return results
if __name__=='__main__':
    here=Path(__file__).resolve().parent
    project=here.parents[3]
    out=Path(sys.argv[1]).absolute()
    if not out.is_relative_to(project/'Work') or out.resolve()!=out:raise ValueError('Use a new Project/Work subdirectory')
    print(json.dumps(recover(project,here/'index.json',out),indent=2))
