"""Shotgun-specific adapters. No UE, no data-table or package writes."""
import json, hashlib, struct, sys, zlib
from pathlib import Path
import numpy as np

import rebuild as r
from rebuild import stage, adapt, run, bl, need, read, write, sha, src, ART, TPS

CLAMP='Super90_TacticalClamp_20261223/'
DEVICE=TPS+CLAMP+'build_super90_clamp_blender.py'
COMMON=[ART+x+'/Model_R2/'+y+'_Master.blend' for x,y in [
        ('Flashlight_20261220','FL01'),('RedLaser_20261219','RL01'),('BlessedLaser_20261219','BL01')]]
SUPER=[DEVICE]+COMMON
SG1REF=[ART+CLAMP+x for x in ('super90_clamp_manifest.json','super90_clamp_import_receipt.json')]
M870='M870_MW19_GMod_20261221/'
ARC=ART+M870+'Game_R1/Attachments_Fix/'
TOOL='Tools/M870_MW19_Game_20261222/build_m870_attachments_fix.py'
FLASH=ART+'Flashlight_20261220/Model_R2/'
RAILS=[TOOL,TPS+'ResonanceGrip_20261220/Model_R2/rg_tangents.py',
       FLASH+'FL01_manifest.json']+[FLASH+f'FBX/M870_1/SM_FL01_M870_1_LOD{j}.fbx' for j in range(3)]
RAILS += [ART+x+'/Model_R2/'+y+'_Master.blend' for x,y in [
    ('ResonanceGrip_20261220','HRX8M_Compact'),('CantedGrip_20261220','KAG45M'),
    ('VerticalGrips_20261220','VerticalGrips'),('PrismHandstop_20261220','PRX7H')]]
SG3REF=[ARC+x for x in ('attachments_fix_manifest.json','ue_attachments_receipt.json')]
BATCH='S12KDirectFit_20261220/'
S12=TPS+BATCH
PROD='FData/ArtProduction/'
S12PROD=PROD+BATCH+'Game_R3/'
S12SOURCE=S12PROD+'Source/'
S12KEYS=['RL1','RL2','BL1','BL2','FL1','FL2','vertical','tactical_vertical','prism','angled','canted']
S12MATCH=['mount_limits.json','parts.json']+[k+suffix for k in S12KEYS for suffix in
          ('.bin','.drop','.shift' if k.endswith(('1','2')) else '.xyz')]
S12IN=[S12+name+'.py' for name in ('core','shape','model','r3')]+[S12PROD+'jobs.json']
S12IN += [S12PROD+'Input/'+k+'.bin' for k in S12KEYS]
S12IN += [PROD+'S12KTacticalReview_20261220/Inputs/'+x+'.npz' for x in ('shell','guard')]
S12IN += [PROD+'QBZ191TacticalSeat_20261219/Contact_R1/Source/Textures/T_Q191_Seat_'+x+'.png' for x in ('BC','ORM','N_OpenGL')]
SG4REF=[S12PROD+'published.json']+[S12SOURCE+x for x in S12MATCH]
def arrays(path):
    """Compare FBX array properties only. FBX timestamps and object IDs vary."""
    b=path.read_bytes()
    need(b.startswith(b'Kaydara FBX Binary'),path)
    header=struct.Struct('<QQQB' if struct.unpack_from('<I',b,23)[0]>=7500 else '<IIIB')
    result={}
    def read_nodes(offset,end,chain):
        while offset+header.size<=end:
            stop,count,nbytes,keylen=header.unpack_from(b,offset)
            if stop==0: break
            need(stop>offset and stop<=end,path)
            i=offset+header.size
            key=chain+'/'+b[i:i+keylen].decode()
            i+=keylen
            code=b[i:i+1]
            if count==1 and code in (b'd',b'f',b'i',b'l',b'b',b'c'):
                n,c,size=struct.unpack_from('<III',b,i+1)
                payload=b[i+13:i+13+size]
                if c:payload=zlib.decompress(payload)
                result.setdefault(key,[]).append((code,n,payload))
            read_nodes(i+nbytes,stop,key)
            offset=stop
    read_nodes(27,len(b),'')
    need(any(k.endswith('/Vertices')for k in result),path)
    return result

def compare_fbx(new,ref):
    a,b=arrays(new),arrays(ref)
    need(a.keys()==b.keys(),new)
    delta={}
    for k in a:
        need(len(a[k])==len(b[k]),new)
        for j,(v,w) in enumerate(zip(a[k],b[k])):
            if v!=w:
                need(v[:2]==w[:2] and v[0] in (b'd',b'f'),(new,k,j))
                x,y=(np.frombuffer(t[2],dtype='<f8' if t[0]==b'd' else '<f4') for t in (v,w))
                delta[k+str(j)]=float(np.max(np.abs(x-y)))
    return dict(array_count=sum(map(len,a.values())),delta=delta,reference_sha256=sha(ref),rebuilt_sha256=sha(new))

def compare_group(d,folder,n):
    out={p.relative_to(d/folder).as_posix():compare_fbx(p,src(p.relative_to(d).as_posix())) for p in sorted((d/folder).rglob('*.fbx'))}
    write(d/'fbx_arrays.json',out)
    need(len(out)==n,(d,len(out)))
    for p,row in out.items():
        for k,err in row['delta'].items():
            need(('Tangent' in k or 'Binormal' in k) and err<=4*np.finfo('float32').eps,(p,k,err))
    return {k:v['array_count'] for k,v in out.items()}

def super90(d):
    stage(d,SUPER)
    adapt(d/DEVICE,dict(SRC_ROOT='Path('+repr(str(d/ART/CLAMP))+')',WORK_DIR="Path('Work')"))
    s=(d/DEVICE).read_text('utf8')
    for k in COMMON:
        old='r"'+str(src(k))+'"'
        need(s.count(old)==1,k)
        s=s.replace(old,repr(str(d/k)))
    (d/DEVICE).write_text(s,encoding='utf8')
    bl(d,'super90',DEVICE)
    rec=read(d/SG1REF[0])
    need(rec==read(src(SG1REF[0])),'clamp metadata')
    write(d/'compared.json',dict(metadata=rec,fbx=compare_group(d,ART+CLAMP,9)))

def m870(d):
    stage(d,RAILS)
    adapt(d/TOOL,dict(PRJ='Path('+repr(str(d))+')',SRC_ROOT='PRJ/'+repr(ART)))
    bl(d,'m870',TOOL)
    rec,prior=read(d/SG3REF[0]),read(src(SG3REF[0]))
    for report in (rec,prior):
        for part in [*report['foregrips'].values(),report['fl01']]:
            for row in part['files']:
                row['file']=Path(row['file']).name
    need(rec==prior,'M870 metadata')
    write(d/'compared.json',dict(metadata=rec,fbx=compare_group(d,ARC,18)))

def canonical(path):
    # Blender's bevel utility can permute the triangle stream in otherwise
    # equal exports. Preserve winding, vertex indices, normals and UVs together.
    with path.open('rb') as f:
        meta=json.loads(f.readline())
        n,t=meta['vertices'],meta['triangles']
        v=np.fromfile(f,'<f4',n*3).reshape(n,3)
        faces=np.fromfile(f,'<i4',t*3).reshape(t,3)
        normals=np.fromfile(f,'<f4',t*9).reshape(t,3,3)
        uv=np.fromfile(f,'<f4',t*6).reshape(t,3,2)
        need(f.read(1)==b'',path)
    row=np.arange(t)[:,None]
    col=(faces.argmin(1)[:,None]+np.arange(3))%3
    tri,no,tex=[a[row,col] for a in (faces,normals,uv)]
    order=np.lexsort(tri.T)
    return meta,v,tri[order],no[order],tex[order]

def saiga(d):
    stage(d,S12IN)
    adapt(d/S12/'core.py',dict(art='root/'+repr(PROD)))
    (d/'Work'/BATCH).mkdir(parents=True)
    run(d,'shell',[sys.executable,'-B','-s',d/S12/'shape.py'])
    bl(d,'saiga',S12+'model.py')
    result={}
    for k in S12MATCH:
        built=d/S12SOURCE/k
        ref=src(S12SOURCE+k)
        result[k]=dict(approved=sha(ref),rebuilt=sha(built),identical=sha(ref)==sha(built))
        if k.endswith('.bin'):
            left,right=canonical(ref),canonical(built)
            result[k]['equal_oriented_geometry']=left[0]==right[0] and all(
                np.array_equal(a,b) for a,b in zip(left[1:],right[1:]))
    write(d/'compared.json',result)
    need(all(row['identical'] or row.get('equal_oriented_geometry') for row in result.values()),'R3 source changed')

def extra725(d):
    out=d/'Work'/r.COMP/'Source'
    hashes={Path(k).name:sha(src(k)) for k in r.GOLD725[3:]}
    for k,h in hashes.items():
        need(sha(out/k)==h,k)
    fbxs={p.name:compare_fbx(p,src(ART+r.COMP+'Source/Meshes/'+p.name)) for p in (out/'Meshes').glob('*.fbx')}
    write(d/'additional.json',dict(published=hashes,grips=fbxs,fbx=compare_group(d,ART+r.SHELL+'Game_725',4)))
    need(len(fbxs)==5 and all(('Tangent' in k or 'Binormal' in k) and err<=4*np.finfo('float32').eps
         for item in fbxs.values() for k,err in item['delta'].items()),'725 fitted grips')

if __name__=='__main__':
    import argparse,re
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('name')
    p.add_argument('--gun',choices=['SG01','SG02','SG03','SG04','all'],default='all')
    p.add_argument('--blender',type=Path,default=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe'))
    a=p.parse_args()
    r.BLENDER=a.blender.resolve(strict=True)
    need(re.fullmatch(r'[A-Za-z0-9_-]{1,72}',a.name),'new working name required')
    base=r.PROJECT/'Work/LongGunCloseout-20270101/SG'/a.name
    need(base.resolve()==base,base)
    base.mkdir(parents=True)
    for gun,func in (('SG01',super90),('SG02',r.pheasant),('SG03',m870),('SG04',saiga)):
        if a.gun in ('all',gun):
            func(base/gun)
            if gun=='SG02':
                extra725(base/gun)
