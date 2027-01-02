"""Read legacy editor package variants that occur only in this joined source inventory.
All adjustments stay in the private producer process. Data outside the selected header is never parsed."""
from collections import defaultdict
import struct
import ue_meta as ue
from ue_meta import need,num,string
ue.LAYOUTS.update({
    (-7,510,0):(20,28,96), (-7,516,0):(20,28,104), (-6,505,0):(20,28,72),
    (-8,522,1004):(24,40,108), (-8,522,1013):(24,40,112), (-9,522,1016):(48,40,112)
})
def header_size(raw):
    size=ue.header_length(raw)
    need(32<size<128*1024*1024,'outside supported source header range')
    return size
def decode(raw,key):
    version,at,i_width,e_width=ue.layout(raw)
    if version not in [(-7,510,0),(-6,505,0),(-9,522,1016)]:
        return ue.parse(raw,key)
    legacy,ue4,ue5=version
    need(header_size(raw)==len(raw),key)
    stored,at=string(raw,at if legacy==-9 else at+4)
    _,nc,noff=struct.unpack_from('<iii',raw,at);at+=12
    soft=None
    if ue5>=1008:soft=struct.unpack_from('<ii',raw,at);at+=8
    if ue4>=516:_,at=string(raw,at)
    ec,eoff,ic,ioff=struct.unpack_from('<iiii',raw,at+8)
    dep,sc,soff=struct.unpack_from('<iii',raw,at+(44 if ue5>=1016 else 24))
    need(0<nc<=1000000 and 0<ec and 0<=ic and at<noff<=ioff<=eoff<=dep<=len(raw),key)
    need(ic*i_width==eoff-ioff and ec*e_width==dep-eoff,key)
    table=[]
    for i in range(nc):
        val,noff=string(raw,noff);table.append(val);noff+=4
    def label(offset):
        j,count=struct.unpack_from('<ii',raw,offset)
        need(0<=j<nc and count>=0,key)
        return table[j]+('_'+str(count-1) if count else '')
    slots=[]
    for i in range(ic):
        pos=ioff+i*i_width
        slots.append((label(pos+8),num(raw,pos+16),label(pos+20),label(pos+28)if i_width>=36 else None,num(raw,pos+36) if i_width>=40 else 0))
    edges=defaultdict(set);external=set()
    def add(name,how):
        if not name or not name.startswith('/')or name.startswith('/Script/')or name==key:return
        if name.startswith('/Game/'):edges[name].add(how)
        else:external.add(name)
    owners=[]
    for i,(cls,_,_,explicit,optional)in enumerate(slots):
        owner=explicit if explicit and explicit.startswith('/')else None
        current=-i-1;seen=set()
        while current<0:
            need(current not in seen and -current<=ic,key)
            seen.add(current)
            typ,current,name,over,_=slots[-current-1]
            if typ=='Package'and name.startswith('/'):owner=name;break
            if over and over.startswith('/'):owner=over;break
        owners.append(owner)
        add(owner,('optional:'if optional else'import:')+cls)
    need(0<=sc<=nc,key)
    for i in range(sc):
        if ue4<=510:
            n,soff=string(raw,soff)
            add(n.split('.')[0],'legacy-soft-string')
        else:add(label(soff+8*i),'soft-package')
    if soft:
        count,off=soft
        need(0<=count<1000000 and (not count or off==noff),key)
        for i in range(count):
            add(label(off),'soft-object')
            _,off=string(raw,off+16)
    shift=4 if ue4<=505 else 0
    classes=[];primary=[];stem=key.rsplit('/',1)[1]
    for i in range(ec):
        pos=eoff+e_width*i
        cls=num(raw,pos);parent=num(raw,pos+12-shift);obj=label(pos+16-shift)
        need(-ic<=cls<=ec and -ic<=parent<=ec,key)
        typ=slots[-cls-1][2] if cls<0 else (label(eoff+(cls-1)*e_width+16-shift) if cls else 'Class')
        classes.append(typ)
        if parent==0 and obj.casefold()==stem.casefold():primary.append((obj,typ))
    need(len(primary)==1,key)
    obj,kind=primary[0];reg,tags=ue.registry(raw,obj,kind)
    use=defaultdict(set)
    cursor=dep
    for c in classes:
        n=num(raw,cursor);cursor+=4
        need(0<=n<=ic+ec and cursor+n*4<=len(raw),key)
        for ident, in struct.iter_unpack('<i',raw[cursor:cursor+n*4]):
            need(-ic<=ident<=ec,key)
            if ident<0 and owners[-ident-1]in edges:use[owners[-ident-1]].add(c)
        cursor+=n*4
    row=dict(type=kind,registry_class=reg,format=list(version),import_count=ic,export_count=ec,
             attributes=ue.clean_tags(tags),dependencies={k:sorted(v)for k,v in edges.items()},
             consumers={k:sorted(v)for k,v in use.items()},external=sorted(external),
             name_only=sorted(set(k for k in table if k.startswith('/Game/')and k!=key and k not in edges)))
    if stored.startswith('/') and stored!=key:row['stored_package_name']=stored
    return row
