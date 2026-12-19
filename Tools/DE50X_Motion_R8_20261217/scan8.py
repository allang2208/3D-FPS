from pathlib import Path
import struct,sys,os,hashlib,binascii,re,json
here=Path(__file__).resolve().parent
work=here.parents[1]/'Work'/here.name
arc=Path(os.environ.get('FPS_GMOD_PISTOLS','E:/SteamLibrary/steamapps/workshop/content/4000/3529260905/gmpublisher.gma'))
def catalog(archive):
    with archive.open('rb') as f:
        def word():
            b=bytearray()
            while len(b)<1048576:
                v=f.read(1)
                if not v:raise EOFError
                if v==b'\0':return b.decode('utf8','replace')
                b.extend(v)
            raise ValueError('Bad GMA')
        def num():return int.from_bytes(f.read(4),'little')
        if f.read(5)!=b'GMAD\x03':raise ValueError(archive)
        f.seek(21)
        while word():pass
        title=word();word();word();num()
        offset=0;entries={}
        while num():
            k=word().lower();size,crc=struct.unpack('<QI',f.read(12))
            entries[k]=(offset,size,crc);offset+=size
        base=f.tell()
    def data(key):
        loc,length,crc=entries[key]
        with archive.open('rb') as f:
            f.seek(base+loc);d=f.read(length)
        if len(d)!=length or crc and crc!=binascii.crc32(d):raise ValueError(key)
        return d
    return title,entries,data
title,items,get=catalog(arc)
def script(fn):return get('lua/weapons/mg_iw9_decho/'+fn+'.lua').decode('utf8','replace').replace('\r','')
if __name__=='__main__':
    files=[k for k in items if k.startswith('sound/')]
    print(title,len(files),len([k for k in files if 'decho' in k]))
    print([k for k in items if k.endswith('.lua') and ('decho' in k or 'sound' in k)][:22])
    print([k for k in files if 'decho' in k][:10])
    b=get('models/zeron/v_decho.mdl')
    I=lambda p:struct.unpack_from('<i',b,p)[0]
    H=lambda p:struct.unpack_from('<H',b,p)[0]
    F=lambda p:struct.unpack_from('<f',b,p)[0]
    name=lambda p:b[p:b.index(b'\0',p)].decode('ascii','replace')
    for j in range(I(188)):
        q=I(192)+j*212
        n=name(q+I(q+4))
        if not re.search('fire|shoot|reload|empty|inspect$|draw_first$',n):continue
        keys=[H(q+I(q+60)+2*x) for x in range(I(q+56))]
        a=I(184)+100*keys[0]
        print(n,keys,round(F(a+8),2),I(a+16),I(q+24),'events')
        if n in ['fire','fire1','reload','reload_empty','draw_first','inspect']:
            for x in range(I(q+24)):
                p=q+I(q+28)+80*x;print(round(F(p),4),I(p+4),name(p+12),name(p+I(p+76)) if I(p+76) else '-')
