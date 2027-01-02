"""Decode existing package metadata, editor bind/clip data, material-slot tables and import provenance."""
import os,re,io,math,struct,json,mmap,hashlib,ctypes
import numpy as np
from pathlib import Path
from formats import properties,package_names,imports,u32,string,channels,rigs,rebuild_rig,need,digest

FIELDS=('Skeleton','PreviewSkeletalMesh','SkeletalMesh','PhysicsAsset','Parent','NativeParentClass','ParentClass','GeneratedClass',
        'SkeletonGuid','LODSettings','SkinWeightProfiles','Bones','LODs','MorphTargets','MorphTargetNames','UVChannels','Triangles',
        'Vertices','MaxBoneInfluences','NaniteEnabled','SequenceLength','Number of Frames','Number of Keys','Source Frame Rate',
        'NumberOfSampledKeys','Target Frame Rate','Interpolation','AdditiveAnimType','bEnableRootMotion','AnimNotifyList','AnimSyncMarkerList',
        'BlendMode','ShadingModel','MaterialDomain','SavedMaterialVersion','MaterialParamNames','TwoSided','Dimensions','SourceFormat','SRGB',
        'NumChannels','SampleRate','Duration','SoundClass','CompressionSettings','DurationType','EmitterCount','NumEmitters','Looping','AssetImportData')
CODEC=Path(os.environ.get('FPSGAME_ENGINE_ROOT','E:/Program Files (x86)/UE_5.8/Engine'))/'Binaries/DotNET/CsvTools/runtimes/win-x64/native/oo2core.dll'
DLL=None

def decode(data,n):
    if len(data)==n:return data
    global DLL
    need(0<len(data)<n<=8388608,len(data))
    if not DLL:
        need(CODEC.resolve()==CODEC and CODEC.is_file(),CODEC)
        DLL=ctypes.CDLL(str(CODEC))
        f=DLL.OodleLZ_Decompress
        siz=ctypes.c_ssize_t;ptr=ctypes.c_void_p;i=ctypes.c_int
        f.argtypes=[ptr,siz,ptr,siz,i,i,i,ptr,siz,ptr,ptr,ptr,siz,i];f.restype=siz
    target=ctypes.create_string_buffer(n+256)
    got=DLL.OodleLZ_Decompress(data,len(data),target,n,1,1,0,None,0,None,None,None,0,3)
    need(got==n,('bulk',got,n))
    return target.raw[:n]

def unpack_chunks(b,start):
    method,_,_,exp,count,raw,packed=struct.unpack_from('>BBBBIQQ',b,start+8)
    need(0<raw and 64<=packed<=len(b)-start,'FCompressedBuffer length')
    if not method:
        need(raw+64==packed,'raw bulk size')
        for pos in range(0,raw,1<<20):
            yield b[start+64+pos:start+64+min(raw,pos+(1<<20))]
        return
    need(method==3 and 12<=exp<=23 and count==(raw+(1<<exp)-1)>>exp and 1<=count<200000,'compression mode')
    widths=struct.unpack_from('>'+str(count)+'I',b,start+64)
    need(64+4*count+sum(widths)==packed,'bulk size')
    pos=start+64+4*count
    for size in widths:
        width=min(1<<exp,raw)
        yield decode(b[pos:pos+size],width)
        pos+=size;raw-=width
    need(raw==0,'bulk tail')

def positions(b,start):
    # Only the vertex section is needed to derive source bounds. Preserve the full
    # editor stream on demand for downstream geometry edits and UV extraction.
    first=bytearray();end=0;pos=0
    for block in unpack_chunks(b,start):
        first.extend(block)
        if not end and len(first)>=25:
            need(7<=u32(first,0)<=32 and first[8:17]==b'Vertices\x00' and u32(first,17)==1,'vertex table')
            rows=u32(first,21);need(0<rows<=15000000,'dimensions')
            p=25+4*((rows+31)//32)
            if len(first)<p+66:continue
            holes,n,num=struct.unpack_from('<iii',first,p);name,q=string(first,p+12)
            need(n==rows and 0<=holes<n and num>0 and name.strip()=='Position','position attribute')
            need(struct.unpack_from('<7i',first,q)==(1,1,rows,1,1,12,rows),'position storage')
            pos=q+28;end=pos+rows*12
        if end and len(first)>=end:break
    need(pos and len(first)>=end,'truncated positions')
    a=np.frombuffer(first,'<f4',count=rows*3,offset=pos).reshape(rows,3)
    need(np.isfinite(a).all(),'invalid source positions')
    if holes:
        bits=np.unpackbits(np.frombuffer(first,'u1',count=(rows+7)//8,offset=25),bitorder='little')[:rows].astype(bool)
        need(bits.sum()==rows-holes,'vertex holes')
        return a[bits]
    return a

def slots(b):
    """Only expand the MeshDescription tail around the polygon-group attributes."""
    found=[]
    for sig in re.finditer(b'\xb7\x75\x63\x62',b):
        start=sig.start()
        if start+64>len(b):continue
        method,_,_,exp,count,raw,packed=struct.unpack_from('>BBBBIQQ',b,start+8)
        if not (raw>=64 and 64<=packed<=len(b)-start):continue
        if method==0:
            if raw+64!=packed:continue
            tail=b[start+packed-min(raw,4<<20):start+packed]
        elif method==3:
            if not (12<=exp<=23 and count==(raw+(1<<exp)-1)>>exp and 1<=count<200000 and 64+count*4<=packed):continue
            widths=struct.unpack_from('>'+str(count)+'I',b,start+64)
            if 64+4*count+sum(widths)!=packed:continue
            tail=b'';p=start+packed;remaining=raw
            for j in range(count-1,-1,-1):
                size=widths[j];p-=size;rawsize=remaining-(j<<exp);remaining-=rawsize
                tail=decode(b[p:p+size],rawsize)+tail
                if len(tail)>=4<<20 or b'ImportedMaterialSlotName\x00'in tail:break
        else:continue
        key=b'ImportedMaterialSlotName\0'
        pos=tail.rfind(key)
        if pos<0:continue
        p=pos+len(key)
        if p+28>len(tail):continue
        kind,dim,n,planes,one,total,unique=struct.unpack_from('<7i',tail,p);p+=28
        if kind!=6 or dim!=1 or planes!=1 or one!=1 or total!=n or not 0<unique<=total<=65536:continue
        names=[]
        for _ in range(unique):
            s,p=string(tail,p);names.append(s)
        if total==unique:order=names
        elif unique==1:order=names*total
        else:
            code=tail[p];p+=1;need(code<3,'slot type')
            indices=struct.unpack_from('<'+str(total)+'BHI'[code],tail,p)
            need(max(indices)<len(names),'slot order')
            order=[names[x]for x in indices]
        row=dict(offset=start,import_slots=order)
        try:
            a=positions(b,start)
            row.update(vertices=len(a),position_sha256=digest(a),min_cm=a.min(axis=0).tolist(),max_cm=a.max(axis=0).tolist())
        except (ValueError,IndexError,struct.error,UnicodeError,OSError)as exc:
            row['position_limited']=str(exc)[:80]
        found.append(row)
    return found

def parse_asset(p,game):
    with p.open('rb')as stream,mmap.mmap(stream.fileno(),0,access=mmap.ACCESS_READ)as b:
        hdr=u32(b,44);need(48<hdr<=min(len(b),64<<20),p)
        header=b[:hdr];names,q=package_names(header)
        cls,info=properties(header,p.stem)
        row=dict(kind=cls,attributes={k:info[k]for k in FIELDS if k in info and info[k]not in ('None','',';','0','False','()')})
        raw=row['attributes'].pop('AssetImportData',None)
        if raw:row['imports']=json.loads(raw)
        try:
            edges,soft,native=imports(header,names,q)
            edges.pop(game,None)
            if edges:row['objects']=edges
            soft=[s for s in soft if s!=game and s not in edges]
            if soft:row['soft']=soft
            if native:row['native']=native
        except (ValueError,IndexError,struct.error,UnicodeError)as exc:
            row['import_limited']=str(exc)[:75]
            row['name_hints']=[s for s in names if s.startswith('/Game/')and s!=game]
        if cls in ('Skeleton','SkeletalMesh'):
            try:
                t=rigs(b,names,int(info.get('Bones','0')))
                rebuild_rig(t);row['binding']=t
            except (ValueError,IndexError,struct.error,UnicodeError)as exc:row['bind_limited']=str(exc)[:75]
        if cls in ('StaticMesh','SkeletalMesh'):
            try:
                descriptions=slots(b)
                if descriptions:row['surfaces']=descriptions
                else:row['surface_limited']='no polygon-group slot table in editor chunks'
            except (ValueError,IndexError,struct.error,UnicodeError,OSError)as exc:row['surface_limited']=str(exc)[:75]
        if cls=='AnimSequence':
            try:row['motion']=channels(b,names)
            except (ValueError,KeyError,IndexError,struct.error,UnicodeError)as exc:row['motion_limited']=str(exc)[:75]
        return row
