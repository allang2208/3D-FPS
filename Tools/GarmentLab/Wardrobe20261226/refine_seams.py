"""Repair invalid tangent frames on staged non-simulated garment surfaces. Only keep strictly improved results."""
from pathlib import Path
import sys,struct,os,gc
sys.path.insert(0,str(Path(__file__).resolve().parent))
from author import *
from array import array
def counts(obj,level):
    tmp=work/'normal_readback.bin'
    if not u.GuardPoseLibrary.dump_wear(obj,str(tmp)):raise RuntimeError('Mesh probe')
    with tmp.open('rb')as fp:
        def unpack(fmt):
            return struct.unpack('<'+fmt,fp.read(struct.calcsize('<'+fmt)))
        magic,bones=unpack('2i')
        for i in range(bones):
            n,=unpack('i');fp.seek(n+44,1)
        lods,=unpack('i')
        for i in range(lods):
            screen,faces,nuv,nv,nt,ns=unpack('f5i')
            fp.seek(ns*24,1)
            if i==level:
                n=sum(x*x+y*y+z*z<.8 for x,y,z in struct.iter_unpack('<12x3f8x',fp.read(nv*32)))
                return n,faces
            fp.seek(nv*32+nt*4,1)
            w,=unpack('i')
            fp.seek(w*12,1)
    raise RuntimeError('LOD '+str(level))
def make():
    previous=read(review/'ReviewR1/metrics.json')
    old=read(batch/'WorldR1/saved.json')
    rows=read(root/'results.json')if (root/'results.json').exists()else {}
    audit=read(root/'second_pass.json') if (root/'second_pass.json').exists() else {}
    def severity(h):
        return sum(s['invalid_normals'] for s in previous.get(key(h),{}).get('lods',[]))
    for h,rec in sorted(old.items(),key=lambda a:-severity(a[0])):
        if severity(h)==0 or rec.get('change')!='world' or h not in rows or rows[h]['saved'] or h in audit:continue
        test=rows[h]
        if test['level']!=0 or test['after'] or test['before']<10:continue
        level=2 if 'knit_cuff'in rec.get('reason',[])else 0
        ref=rec['path'];k=key(h)
        baseline=previous[k]['lods'][level]
        if not baseline['invalid_normals']:continue
        if sha(disk(h))!=rec['sha256']:raise RuntimeError(h)
        folder=dest+'/Seams';name='SK_Frame_'+k
        src=load(ref)
        if src.get_editor_property('mesh_clothing_assets'):raise RuntimeError('Cloth '+ref)
        obj=completed(folder+'/'+name,rec['sha256'])
        if not obj:
            obj=A.duplicate_asset(name,folder,src)
            fixed=u.GuardPoseLibrary.normal_frame(obj,level)
            if fixed<0:raise RuntimeError((h,fixed))
            after,tri=counts(obj,level)
            if after==0 and abs(tri-baseline['render'])<=max(5,baseline['render']*.002) and obj.skeleton==src.skeleton and [q.material_interface for q in src.materials]==[q.material_interface for q in obj.materials]:
                persist(obj,rec['sha256'],source=ref,original=rec['source'],reason=['normal_frame']+rec.get('reason',[]),change='world',level=level,
                    before=baseline['invalid_normals'],after=after,fixes=fixed)
            else:u.log_warning('WARD_NO_GAIN '+name+' '+str((baseline['invalid_normals'],after,baseline['render'],tri)))
        else:
            after,tri=counts(obj,level)
        audit[h]=dict(before=baseline['invalid_normals'],after=after,render=tri,level=level,saved=folder+'/'+name in saved)
        save(root/'second_pass.json',audit)
        del obj,src
        if len(audit)%3==0:gc.collect();u.GuardPoseLibrary.free_batch()
    save(root/'complete.json',dict(attempted=len(rows),saved=len(saved),revisited=len(audit)))
make()
