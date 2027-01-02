"""Offline editor bulk-data reader for the registered 5.8 production packages.
Uses only the installed standalone CPU decompression codec. No engine process, DDC, network or asset writes."""
from pathlib import Path
import os,ctypes as ct,struct,re,sys,hashlib
def need(v,s):
    if not v:raise ValueError(s)
dll=None
def codec():
    global dll
    if dll:return dll
    engine=Path(os.environ.get('FPSGAME_ENGINE_ROOT','E:/Program Files (x86)/UE_5.8/Engine'))
    path=engine/'Binaries/DotNET/CsvTools/runtimes/win-x64/native/oo2core.dll'
    need(path.is_file()and path.resolve()==path,path)
    dll=ct.CDLL(str(path))
    dec=dll.OodleLZ_Decompress
    i=ct.c_ssize_t;p=ct.c_void_p;b=ct.c_int
    dec.argtypes=[p,i,p,i,b,b,b,p,i,p,p,p,i,b];dec.restype=i
    return dll
def blocks(data):
    for m in re.finditer(b'\xb7\x75\x63\x62',data):
        start=m.start()
        if start+64>len(data):continue
        method,compressor,level,exp,count,raw,packed=struct.unpack_from('>BBBBIQQ',data,start+8)
        if method not in (0,3)or not 0<raw<=1536<<20 or not 64<=packed<=len(data)-start:continue
        if method==3:
            if not 12<=exp<=23 or not 0<count<=65536 or count!=(raw+(1<<exp)-1)>>exp:continue
            sizes=struct.unpack_from('>'+str(count)+'I',data,start+64)
            header=64+4*count
            if header+sum(sizes)!=packed:continue
        else:
            if packed!=raw+64:continue
            sizes=[raw];header=64
        yield dict(offset=start,method=method,raw=raw,packed=packed,exp=exp,sizes=sizes,hdr=header,compressor=compressor,level=level)
def decode(data,h):
    p=h['offset']+h['hdr'];left=h['raw']
    for width in h['sizes']:
        n=left if not h['method'] else min(left,1<<h['exp'])
        need(0<width<=n and p+width<=len(data),(width,n))
        buf=data[p:p+width];p+=width
        if n==width:result=buf
        else:
            target=ct.create_string_buffer(n+256)
            size=codec().OodleLZ_Decompress(buf,len(buf),target,n,1,1,0,None,0,None,None,None,0,3)
            need(size==n,(n,size))
            result=target.raw[:n]
        left-=n
        yield result
    need(left==0 and p==h['offset']+h['packed'],'invalid data length')
