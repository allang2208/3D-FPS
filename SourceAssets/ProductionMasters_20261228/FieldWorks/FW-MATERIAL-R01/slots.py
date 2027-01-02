"""Read saved UE 5.8 StaticMaterials in array order, preserving repeated slots."""
from pathlib import Path
import hashlib, struct, re, json

def slots(raw):
    def check(value,why):
        if not value:raise ValueError(why)
    def I(pos):return struct.unpack_from('<i',raw,pos)[0]
    def string(pos):
        n=I(pos)
        size=abs(n)*(2 if n<0 else 1)
        check(0<=pos and pos+4+size<=len(raw),'String outside package')
        return raw[pos+4:pos+4+size].decode('utf-16-le' if n<0 else 'latin1').rstrip('\0'),pos+4+size
    check(raw[:4]==b'\xc1\x83*\x9e' and I(4)==-9,'Unexpected package format')
    _,pos=string(52+20*I(48))
    q=pos+4
    names=[];pos=I(q+4)
    for _ in range(I(q)):
        s,pos=string(pos);pos+=4;names.append(s)
    def name(pos):
        n=I(pos+4)
        return names[I(pos)]+('_'+str(n-1) if n else '')
    _,c=string(q+16)
    ec,eo,ic,io=struct.unpack_from('<4i',raw,c+8)
    check(eo-io==40*ic,'Unexpected import table')
    imports={-i-1:(name(io+i*40+20),I(io+i*40+16))for i in range(ic)}
    def token(*fields):return b''.join(struct.pack('<ii',names.index(s),0)for s in fields)
    blocks=[h.start() for h in re.finditer(re.escape(token('StaticMaterials','ArrayProperty')),raw)]
    check(len(blocks)==1,'Missing or ambiguous StaticMaterials')
    start=blocks[0];end=start+61+I(start+56);count=I(start+61)
    check(name(start+20)=='StructProperty' and name(start+32)=='StaticMaterial' and start+65<end<=len(raw),'Bad material array')
    answer=[]
    for h in re.finditer(re.escape(token('MaterialInterface','ObjectProperty')),raw[start+65:end]):
        at=start+65+h.start()
        check(I(at+20)==4 and name(at+29)=='MaterialSlotName' and name(at+37)=='NameProperty','Unrecognized slot')
        mat,owner=imports[I(at+25)]
        answer.append(dict(index=len(answer),slot=name(at+54),material=imports[owner][0]+'.'+mat))
    check(len(answer)==count,(len(answer),count))
    return answer
