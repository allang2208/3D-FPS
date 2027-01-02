"""Extract serialized native UE 5.8 author channel data without running or writing to UE."""
from package_info import *
from collections import Counter
def names(b):
    require(i32(b,4)<=-9,'header')
    p=48+4+20*i32(b,48)
    _,p=string(b,p)
    count,pos=struct.unpack_from('<ii',b,p+4)
    require(0<count<200000 and 0<pos<i32(b,44),'names')
    labels=[]
    for _ in range(count):
        name,pos=string(b,pos);labels.append(name);pos+=4
    return labels
def hits(data,key):
    return [a.start() for a in re.finditer(re.escape(struct.pack('<ii',key,0)),data)]
def display(p):
    buf=disk(p).read_bytes();s=names(buf);b=buf[i32(buf,44):]
    print(p,'labels',len(s))
    for n in ('TransformParameterNamesAndCurves','ParameterName','TransformParameterNameAndCurves','Translation','Rotation','Scale','MovieSceneFloatChannel','None','StructProperty','NameProperty'):
        if n not in s:print(n,'missing');continue
        v=hits(b,s.index(n))
        print(n,s.index(n),len(v),v[:4])
        if n in ('Translation','Rotation','ParameterName','TransformParameterNamesAndCurves')and v:print(b[v[0]:v[0]+132].hex(' ',4))
def parse(buf):
    labels=names(buf);b=buf[i32(buf,44):]
    def idx(n):return labels.index(n)
    def label(p):
        i,num=struct.unpack_from('<ii',b,p)
        require(0<=i<len(labels)and num>=0,(p,i,num))
        return labels[i]+('_'+str(num-1)if num else'')
    points=hits(b,idx('TransformParameterNamesAndCurves'))
    matches=[p for p in points if label(p+8)=='ArrayProperty'and label(p+20)=='StructProperty'and label(p+32)=='TransformParameterNameAndCurves']
    require(len(matches)==1,('data model sections',len(matches)))
    pos=matches[0];start=pos+61;end=start+i32(b,pos+56)
    require(b[pos+60]==0 and end<=len(b),'section boundaries')
    n=i32(b,start);require(0<n<4000,n)
    p=start+4;curves=[]
    for j in range(n):
        props={};bone=''
        while label(p)!='None':
            prop=label(p)
            if prop=='ParameterName':
                require(label(p+8)=='NameProperty'and i32(b,p+20)==8 and b[p+24]==0,(prop,label(p+8)))
                bone=label(p+25)
                p+=33
                continue
            require(prop in ('Translation','Rotation','Scale')and label(p+8)=='StructProperty' and label(p+20)=='MovieSceneFloatChannel'and label(p+32)=='/Script/MovieScene',(p,prop))
            size=i32(b,p+44);mode=b[p+48];require(mode in (8,9),mode)
            axis=i32(b,p+49)if mode==9 else 0
            require(0<=axis<=2 and (prop,axis)not in props,axis)
            p+=49+4*(mode==9)
            block=b[p:p+size]
            width,num=struct.unpack_from('<ii',block,2)
            require(width==4 and 0<=num<1000000 and size==38+num*32,('format',width,num,size))
            require(struct.unpack_from('<ii',block,10+4*num)==(28,num),'values')
            time=block[10:10+4*num];values=block[18+4*num:-20]
            default,has,numrate,den,show=struct.unpack('<fiiii',block[-20:])
            require(has in (0,1) and show in (0,1) and den>0,('controls',has,numrate,den,show))
            props[prop,axis]=(p-start,num,block[:2],time,values,block[-20:])
            p+=size
        require(bone and len(props)==9,(bone,len(props)))
        curves.append((bone,props))
        p+=8
    require(p==end and len({k for k,_ in curves})==len(curves),(p,end,n))
    return b[start:end],curves
def scan(output):
    data=load(WORK/'PackageInfo/Stage01/catalog.json');results={};held={}
    for group,assets in data.items():
        for n,t in assets.items():
            if t['kind']!='AnimSequence':continue
            try:
                b=disk(n).read_bytes();require(digest(b)==t['package_sha256'],n)
                stream,tracks=parse(b)
                sizes=Counter(c[1]for _,m in tracks for c in m.values())
                results[n]=dict(controls=len(tracks),sizes=sizes,sha256=digest(stream),bytes=len(stream),group=group)
            except Exception as e:held[n]=str(e)[:180]
    dump(WORK/'PackageInfo'/(output+'.json'),dict(covered=results,held=held))
    print(len(results),'controls',sum(x['controls']for x in results.values()),'MiB',sum(x['bytes']for x in results.values())>>20,'held',len(held))
    print(Counter(held.values()).most_common(8));print(list(held.items())[:2])
if __name__=='__main__':scan(sys.argv[1])
