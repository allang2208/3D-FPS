"""Isolated production of the later approved seal and M16 sprint layers."""
import sys,os,struct,array,json,math,hashlib
from pathlib import Path
import numpy as np
base=Path(sys.argv[-1]).resolve(strict=True)
out=base/'Output';out.mkdir()
seen=set();denied=[]
def need(v,m):
    if not v:raise RuntimeError(str(m))
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,v):
    with p.open('x',encoding='utf8')as f:json.dump(v,f,ensure_ascii=False,sort_keys=True)
def guard(e,a):
    if e in ('socket.connect','os.system','subprocess.Popen'):raise RuntimeError(e)
    if e!='open'or not isinstance(a[0],(bytes,str)):return
    p=os.path.normcase(os.path.abspath(os.fsdecode(a[0])))
    if p.startswith(os.path.normcase(str(base))+'\\'):
        seen.add(os.path.relpath(p,base).replace('\\','/'));return
    if p.startswith(('d:\\','f:\\','y:\\','\\\\')):
        denied.append(p);raise RuntimeError(p)
sys.addaudithook(guard)
cfg=read(base/'assets.json')
for n,h in cfg['assets'].items():need(sha(base/n)==h,n)
d=base/cfg['current'];report={}
if cfg['id']=='C-06':
    import bpy
    from mathutils import Vector
    path=base/next(n for n in cfg['assets']if n.endswith('step4_seal_all_weapons_blender.py'))
    source=path.read_text(encoding='utf-8-sig')
    # Use only the static geometry serializer. No seal modifier, socket mutation, or package write.
    exec(compile(source[source.index('def export_ue_bin_from_obj('):source.index('def seal_static_asset(')],str(path),'exec'))
    for variant,v in read(d/'seals.json').items():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        need('FINISHED'in bpy.ops.import_scene.fbx(filepath=str(d/(variant+'.fbx')),use_anim=False,use_image_search=False),variant)
        obj,=[p for p in bpy.data.objects if p.type=='MESH']
        target=out/(variant+'.bin')
        head=export_ue_bin_from_obj(obj,target,v['slots'])
        need(head['triangles']==v['tris'][0] and len(obj.data.materials)==len(v['slots']),[variant,head,v])
        report[variant]=dict(**head,hash=sha(target),sockets=v['sockets'],approved_lods=v['tris'])
    save(out/'sockets.json',{k:v['sockets']for k,v in report.items()})
else:
    # Source frames are the actual 60 Hz uncompressed authoring arrays registered in the current library.
    # Recreate controller tracks in bone order, including the later PRX-7H updates on the vertical donor.
    cat_path=base/cfg['catalog'];cat=read(cat_path);active=read(d/'reference.json')
    grip=np.load(d/'prism_channels.npz',allow_pickle=False)
    for group,b in cat.items():
        for clip in b['clips']:
            if 'sprint_' not in clip['key']:continue
            key=group+'/'+clip['key'];meta=active[key];key2=key.replace('/','__')
            source=cat[meta['donor']]if group.endswith('_prism')else b
            row=next(s for s in source['clips']if s['key']==clip['key'])
            file=cat_path.parent/row['file']
            need(sha(file)==row['sha256']and meta['path']==clip['path'],key)
            with np.load(file,allow_pickle=False)as r:
                values=np.concatenate([r[n]for n in ('pos','rot','scl')],axis=2).astype('<f4')
                fps=int(r['fps'][0])
            if group.endswith('_prism'):
                values[:,grip[key2+'_bones'],:]=grip[key2+'_curves']
                need(hashlib.sha256(values.tobytes()).hexdigest()==meta['pose_digest'],key)
            need(fps==meta['fps'] and values.shape==(meta['frames'],len(b['bones']),10) and np.isfinite(values).all(),key)
            # Flatten the keyed controller payload. Reopen it and require a lossless round trip.
            fn=out/(key2+'.npz')
            fields=dict(pos=values[:,:,:3],rot=values[:,:,3:7],scl=values[:,:,7:],fps=np.array([fps],dtype='<i4'))
            np.savez_compressed(fn,**fields)
            with np.load(fn,allow_pickle=False)as chk:
                need(all(np.array_equal(chk[s],r)for s,r in fields.items()),fn)
            report[key]=dict(source=row['path'],asset=meta['path'],keys=len(values),bones=len(b['bones']),fps=fps,digest=hashlib.sha256(values.tobytes()).hexdigest())
    grip.close()
    families={}
    for key,row in read(d/'profile_channels.json').items():
        group,role=key.split('/')
        data=[]
        for bone,(times,values)in row['tracks'].items():
            need(len(times)>0 and len(values)==10*len(times)and np.isfinite(values).all()and np.all(np.diff(times)>0),bone)
            data.append(dict(bone=bone,times=times,values=values))
        basepath=row['base']
        families.setdefault(group,[]).append(dict(base=basepath+'.'+basepath.split('/')[-1],duration=row['duration'],tracks=data))
    need(len(families)==5 and len(report)==108,'count')
    for group,clips in families.items():
        need(len(clips)==3,group)
        # These patches cover only the three sprint roles; never replace unrelated profile entries.
        save(out/(group+'-sprint.json'),dict(family=group,clips=clips))
need(not denied,denied)
save(base/'observed.json',dict(seen=sorted(seen),denied=denied))
save(base/'result.json',report)
print('LAYER COMPLETE',len(report),flush=True)
