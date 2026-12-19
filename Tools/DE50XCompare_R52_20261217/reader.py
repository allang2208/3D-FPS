"""Read-only, in-memory preview of the selected local workshop package. No extraction or scene export."""
import sys,os,struct,json,re,binascii,hashlib
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS']='2'
import numpy as np
from scipy.spatial.transform import Rotation
from localmeta import lib,work
db={}
def mount(n):
    g=lib/str(n)/'gmpublisher.gma'
    if not g.is_file():return
    with g.open('rb') as f:
        def read(fmt):return struct.unpack('<'+fmt,f.read(struct.calcsize('<'+fmt)))[0]
        def string():
            s=bytearray()
            while len(s)<1000000:
                c=f.read(1)
                if not c:raise EOFError
                if c==b'\0':return s.decode('utf8','replace')
                s+=c
            raise ValueError
        if f.read(5)!=b'GMAD\x03':raise ValueError
        f.seek(21)
        while string():pass
        title=string();string();string();read('I')
        offset=0;items=[]
        while read('I'):
            k=string().replace('\\','/').lower();size=read('Q');crc=read('I')
            items.append((k,offset,size,crc));offset+=size
        head=f.tell()
        for k,pos,size,crc in items:db[k]=(g,head+pos,size,crc)
def get(k):
    k=k.lower().replace(chr(92),'/')
    if k in vpk:
        f,p,n,pre=vpk[k]
        with f.open('rb') as r:r.seek(p);return pre+r.read(n)
    f,p,n,h=db[k.lower().replace('\\','/')]
    with f.open('rb') as a:a.seek(p);b=a.read(n)
    if len(b)!=n or (h and binascii.crc32(b)!=h):raise ValueError(k)
    return b
for a in (2459720887,3529121373,3529260905):mount(a)
vpk={}
def index_game(d):
    with d.open('rb') as f:
        version=struct.unpack('<3I',f.read(12))
        if version[0]!=0x55aa1234:raise ValueError('not a VPK')
        if version[1]==2:f.seek(28)
        data=f.read(version[2]);start=f.tell()
    k=0
    def string():
        nonlocal k
        i=k;k=data.index(0,k)+1
        return data[i:k-1].decode('utf8','replace').lower()
    while ext:=string():
        while folder:=string():
            while label:=string():
                h,sz,archive,offset,n,end=struct.unpack_from('<IHHIIH',data,k);k+=18
                pre=data[k:k+sz];k+=sz
                if ext not in ('mdl','vtx','vvd','vmt','vtf'):continue
                ident=folder+'/'+label+'.'+ext
                if archive==0x7fff:r=d;offset+=start
                else:r=d.with_name(d.name[:-8]+'_%03d.vpk'%archive)
                vpk[ident]=(r,offset,n,pre)
game=Path(os.environ.get('FPS_GMOD_ROOT','E:/SteamLibrary/steamapps/common/GarrysMod'))
for path in (game/'garrysmod/garrysmod_dir.vpk',game/'sourceengine/hl2_textures_dir.vpk',game/'sourceengine/hl2_misc_dir.vpk'):
    if path.is_file():index_game(path)
def S(b,p):
    e=b.index(0,p)
    return b[p:e].decode('utf8','replace').lower()
def I(b,p):return struct.unpack_from('<i',b,p)[0]
def U(b,p):return struct.unpack_from('<H',b,p)[0]
def rel(b,p,k=0):return S(b,p+I(b,p+k))
def parts(b,p,n):
    return [I(b,p+4)+j*n for j in range(I(b,p))]
def listinfo(k):
    b=get(k)
    bones=parts(b,156,216)
    print(k,len(b),'bones',len(bones),'meshes',[(rel(b,p), I(b,p+4),[I(b,p+I(b,p+12)+j*148+80) for j in range(I(b,p+4))]) for p in parts(b,232,16)])
    print('materials', [rel(b,p) for p in parts(b,204,64)][:22], [S(b,I(b,p)) for p in parts(b,212,4)])
    print('bone names',[(j,rel(b,p)) for j,p in enumerate(bones) if j<7 or ('tag' in rel(b,p) or 'root' in rel(b,p))][:25])
    print('attachments',[rel(b,p) for p in parts(b,240,92)])
key='models/zeron/v_decho.mdl'
if __name__=='__main__':
    for k in db:
        if k.endswith('.mdl') and re.search('decho|/rigs?/|/arms/|gloves?|c_arms',k) and not 'att_wm' in k: print(k)
    listinfo(key)
