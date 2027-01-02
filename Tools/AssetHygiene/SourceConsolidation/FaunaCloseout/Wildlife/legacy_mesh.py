"""Decode the original AnimalVarietyPack editor meshes (legacy file version 510).
No private engine or DDC is used. Recover every source LOD, vertex, UV, binding and triangle.
"""
import hashlib
import re
import struct
import numpy as np
from formats import string,u32,need


def reference(b):
    need(struct.unpack_from('<ii',b,4)==(-7,864) and u32(b,12)==510,'unexpected package version')
    first=24+20*u32(b,20)
    _,p=string(b,first+4)
    count,offset=struct.unpack_from('<ii',b,p+4)
    names=[]
    for _ in range(count):
        label,offset=string(b,offset)
        names.append(label)
        offset+=4
    for m in re.compile(b'\x00\x00....\x00\x00\x00\x00\xff\xff\xff\xff',re.S).finditer(b,u32(b,first)):
        st=m.start()-2
        n,root=struct.unpack_from('<ii',b,st)
        if not 0<n<8192 or not 0<=root<len(names) or names[root]!='root':
            continue
        info=[];cursor=st+4
        rebuilt=bytearray(struct.pack('<i',n))
        for i in range(n):
            idx,suffix,parent=struct.unpack_from('<iii',b,cursor)
            size=u32(b,cursor+12)
            need(-1<=parent<i and (parent<0)==(i==0) and size>0,'reference parent')
            tag,cursor=string(b,cursor+12)
            bone=names[idx]+('_'+str(suffix-1) if suffix else '')
            info.append(dict(name=bone,parent=parent,export=tag))
            rebuilt.extend(struct.pack('<iiii',idx,suffix,parent,size)+(tag+'\0').encode('latin1'))
        need(n==u32(b,cursor),'reference pose count')
        rebuilt.extend(struct.pack('<i',n));cursor+=4
        for row in info:
            pose=struct.unpack_from('<10f',b,cursor)
            need(abs(sum(t*t for t in pose[:4])-1)<.002,'non-unit orientation')
            row['quat_xyz_w']=pose[:4];row['translation_cm']=pose[4:7];row['scale']=pose[7:]
            rebuilt.extend(struct.pack('<10f',*pose));cursor+=40
        need(b[st:cursor]==rebuilt and u32(b,cursor)==n,'reference pose reassembly')
        return info,cursor+4+n*12,[s for s in names if s.startswith('/Game/')]
    raise ValueError('No root bind')


# Editor soft vertices contain four UV channels, packed tangent frame, vertex colour
# and up to eight section-local bone influences.
ROW=np.dtype([('xyz','<3f'),('tangent','12u1'),('uv','<8f'),('color','4u1'),('bone','8u1'),('w','8u1')])
LOD=re.compile(b'\x00\x00[\x01-\x05]\x00\x00\x00\x00\x00..\x00\x00\x00\x00....\x00\x00\x00\x00.\xff\xff',re.S)


def geometry(payload,folder,dump):
    skel,base,refs=reference(payload)
    n=u32(payload,base);layers=[]
    for marker in LOD.finditer(payload,base+4):
        p=marker.start()
        if p+40>=len(payload):continue
        section_count=u32(payload,p+2)
        p+=6
        sections=[];faces=vertices=0;arrays={}
        for i in range(section_count):
            slot,first,count=struct.unpack_from('<HII',payload,p+2)
            start,num=struct.unpack_from('<II',payload,p+28)
            need(first==faces*3 and start==vertices and 1<=num<=200000,'LOD start')
            poses=np.frombuffer(payload,dtype=ROW,count=num,offset=p+36)
            end=p+36+num*ROW.itemsize
            bone_count=u32(payload,end)
            mapping=np.frombuffer(payload,dtype='<u2',count=bone_count,offset=end+4)
            need(mapping.max()<len(skel)and np.all(poses['w'].sum(1)==255),'invalid weights')
            need(np.all(poses['bone'][poses['w']!=0]<bone_count),'section bone mapping')
            need(np.isfinite(poses['xyz']).all()and np.isfinite(poses['uv']).all(),'vertex')
            local='section'+str(i)+'_'
            for field in ROW.names:
                arrays[local+field]=poses[field]
            arrays[local+'bone_table']=mapping
            arrays[local+'skeleton_indices']=mapping[np.where(poses['w']>0,poses['bone'],0)]
            arrays[local+'weights']=poses['w'].astype('f4')/255
            exact=np.empty(len(poses),dtype=ROW)
            for field in ROW.names:exact[field]=arrays[local+field]
            need(exact.tobytes()==payload[p+36:end],'vertex stream')
            sections.append(dict(material=slot,first_vertex=start,vertices=num,first_index=first,triangles=count,
                                 source_sha256=hashlib.sha256(exact).hexdigest()))
            p=end+4+bone_count*2
            need(num==u32(payload,p),'section vertex count')
            p+=24;faces+=count;vertices+=num
        need(payload[p]==2 and u32(payload,p+1)==2 and u32(payload,p+5)==faces*3,'triangle header')
        indices=np.frombuffer(payload,dtype='<u2',count=faces*3,offset=p+9).reshape(-1,3)
        for rec in sections:
            i=rec['first_index']//3
            part=indices[i:i+rec['triangles']]
            need(part.min()>=rec['first_vertex']and part.max()<rec['first_vertex']+rec['vertices'],'section triangles')
        arrays['triangles']=indices
        target=folder/('LOD%d.npz'%len(layers))
        np.savez_compressed(target,**arrays)
        with np.load(target,allow_pickle=False)as f:
            need(set(f.files)==set(arrays)and all(f[k].tobytes()==v.tobytes()for k,v in arrays.items()),'mesh array export')
        layers.append(dict(file=target.name,vertices=vertices,triangles=faces,sections=sections))
    need(len(layers)==n,'LOD coverage')
    dump(folder/'Bind.json',skel)
    dump(folder/'Mesh.json',layers)
    return dict(lods=layers,bones=[q['name']for q in skel],links=refs)
