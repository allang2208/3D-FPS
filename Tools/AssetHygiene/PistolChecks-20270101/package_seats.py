"""Read just the serialized UE 5.8 socket/slot name properties. Do not infer a socket from a name-map hit alone."""
from inventory import *
from struct import pack,unpack_from
from math import dist
def readmesh(p):
    b=path(p).read_bytes()
    def i(at):return unpack_from('<i',b,at)[0]
    check(i(4)==-9 and i(16)==1018,p)
    count=i(48)
    off=52+count*20
    size=i(off)
    off+=8+(size if size>=0 else -2*size)
    n,at=unpack_from('<ii',b,off)
    check(0<n<100000 and at<len(b),p)
    names=[]
    for j in range(n):
        size=i(at);at+=4
        width=size if size>0 else -2*size
        check(0<=width<=16384,(p,width))
        names.append(b[at:at+width].decode('utf-16-le'if size<0 else'utf-8').rstrip('\0'))
        at+=width+4
    def fn(name):return pack('<ii',names.index(name),0)
    def props(key):
        if key not in names or 'NameProperty'not in names:return
        prefix=fn(key)+fn('NameProperty')+pack('<iiB',0,8,0)
        for m in re.finditer(re.escape(prefix),b):
            idx,num=unpack_from('<ii',b,m.end())
            check(0<=idx<n and 0<=num<100000,p)
            yield names[idx]+('_'+str(num-1)if num else ''),m.end()+8
    seats={}
    for name,pos in props('SocketName'):
        check(name not in seats,(p,name))
        if 'RelativeLocation'in names and b[pos:pos+8]==fn('RelativeLocation'):
            check(b[pos+8:pos+16]==fn('StructProperty') and b[pos+20:pos+28]==fn('Vector')and i(pos+44)==24 and b[pos+48]==8,p)
            location=list(unpack_from('<ddd',b,pos+49))
            check(all(math.isfinite(q)and abs(q)<1e5 for q in location),p)
        else:location=None
        seats[name]=location
    return dict(sockets=seats,slots=sorted(set(n for key in ['MaterialSlotName','ImportedMaterialSlotName']for n,_ in props(key))),nameCount=n)
def run():
    d=load(TEMP/'matrix.json');source=load(OUT/'native/Assets.json')
    results={};problems={}
    for p,err in source['errors'].items():
        check("Property 'Sockets'" in err,p)
        try:
            results[p]=readmesh(p)
        except Exception as exc:problems[p]=str(exc)
    tactical={}
    for cid,v in d['options'].items():
        if cid.split('/')[2]not in ('laser','flashlight','blessed_laser'):continue
        p=v['resources'][0];pts=results.get(p,{}).get('sockets',{})
        if pts.get('Emitter')is not None and pts.get('AimGuide')is not None:
            direction=[b-a for a,b in zip(pts['Emitter'],pts['AimGuide'])]
            length=dist(pts['Emitter'],pts['AimGuide'])
            check(length>.001,cid)
            tactical[cid]=dict(resource=p,emitter=pts['Emitter'],lengthCm=length,direction=[v/length for v in direction])
    print('meshes',len(results),'failed',len(problems),'tactical',len(tactical),'sockets',sum(len(z['sockets']) for z in results.values()),'slots',sum(len(z['slots']) for z in results.values()))
    print('unparsed',list(problems.items())[:3])
    save(TEMP/'serialized.json',dict(properties=results,errors=problems,tactical=tactical))
if __name__=='__main__':run()
