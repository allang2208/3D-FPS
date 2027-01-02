"""Separate comparator, run after all authoring children exit."""
import array
from collections import Counter
import hashlib
import json
import math
import re
import struct
import sys
import types

import numpy as np
from rebuild import ROOT, OUT, BLENDER, HERE, MOTION, SPOON, TOOL, load, sha, check

def fbx_profile(file):
    lib=types.ModuleType('io_scene_fbx')
    lib.__path__=[str(BLENDER.parent/'5.1/scripts/addons_core/io_scene_fbx')]
    sys.modules['io_scene_fbx']=lib
    from io_scene_fbx.parse_fbx import parse
    scene,version=parse(str(file))
    objects=next(x for x in scene.elems if x.id==b'Objects')
    connections=next(x for x in scene.elems if x.id==b'Connections')
    refs={obj.props[0]:(idx,obj.id,obj.props[1:])for idx,obj in enumerate(objects.elems)}
    links=[(n.props[0],refs[n.props[1]],refs.get(n.props[2],0),*n.props[3:])for n in connections.elems]
    attrs=[];arrays={}
    def read(node,label):
        for n,value in enumerate(node.props):
            key=label+':'+str(n)
            if isinstance(value,array.array):
                arrays[key]=(value.typecode,len(value),hashlib.sha256(value.tobytes()).hexdigest())
            else:
                if isinstance(value,bytes):
                    for folder in (file.parent,file.parent.parent):
                        value=value.replace(str(folder).encode(),b'{ROOT}').replace(folder.as_posix().encode(),b'{ROOT}')
                attrs.append((key,node.props_type[n],value))
        seen=Counter()
        for c in node.elems:
            seen[c.id]+=1
            read(c,label+'/'+c.id.decode()+'#'+str(seen[c.id]))
    for i,obj in enumerate(objects.elems):
        for j,c in enumerate(obj.elems):
            read(c,str(i)+'/'+c.id.decode()+'#'+str(j))
    return (version,list(refs.values()),links,attrs),arrays

def ue_inputs(pkg):
    blob=pkg.read_bytes()
    refs=set()
    for text in [blob.decode('latin1'),blob.decode('utf-16-le','ignore'),blob[1:].decode('utf-16-le','ignore')]:
        refs.update(re.findall(r'"RelativeFilename"\s*:\s*"([^"]+)"[^}]*?"FileMD5"\s*:\s*"([^"]+)"',text))
    return refs

def spoon(job):
    ref=SPOON/'Export'
    built=job/'Prop/Export'
    meshes={};png={}
    package=ROOT/'Content/Building/CookingWorkbench20261207'
    def metadata(source):
        for row in source['lods']:
            row['file']=row['file'].replace('\\','/').split('/')[-1]
        return source
    spec='eating_spoon_manifest.json'
    meta='eating_spoon_meta.json'
    authoring=metadata(load(ref/spec)['assets']['SM_EatingSpoon'])
    check(authoring==metadata(load(built/spec)['assets']['SM_EatingSpoon']),spec)
    mount=metadata(load(SPOON/'EatingSpoon'/meta))
    check(mount==metadata(load(job/'Prop/EatingSpoon'/meta)),meta)
    receipt=load(SPOON.parents[3]/'CookingWorkbench20261207/ue_import_eating_spoon_receipt.json')
    cooked=receipt['imported'][0]
    check(cooked['asset'].endswith('/SM_EatingSpoon') and cooked['tris']==[q['tris']for q in authoring['lods']]==[6848,2070,744] and cooked['size_cm']==authoring['size_cm'] and cooked['slots']==len(authoring['slots']),cooked)
    for lod,row in enumerate(authoring['lods']):
        name=row['file']
        a,x=fbx_profile(ref/name)
        b,y=fbx_profile(built/name)
        if a!=b:
            for i,(u,v) in enumerate(zip(a,b)):
                if u!=v:
                    print('structure',i,str(next(((s,t)for s,t in zip(u,v) if s!=t),None))[:230])
            raise ValueError(name)
        check(x==y and len(x)>0,(name,[k for k in set(x)|set(y) if x.get(k)!=y.get(k)]))
        meshes[name]=dict(approved=sha(ref/name),generated=sha(built/name),arrays=x,structureExact=True)
        if lod==0:
            p=package/'Props/SM_EatingSpoon.uasset'
            md=hashlib.md5((ref/name).read_bytes()).hexdigest()
            check(any(h.lower()==md and n.endswith(name)for n,h in ue_inputs(p)),p)
            meshes[name].update(ue=sha(p),importMD5=md)
    for key in ['BC','N','ORM']:
        name='T_Cook_EatingSpoon_'+key
        raw=SPOON/'EatingSpoon'/(name+'.png')
        p=package/'Textures'/(name+'.uasset')
        md=hashlib.md5(raw.read_bytes()).hexdigest()
        check(any(h.lower()==md and n.endswith(raw.name)for n,h in ue_inputs(p)),p)
        check(sha(raw)==sha(job/'Prop/EatingSpoon'/raw.name),name)
        png[name]=dict(sha256=sha(raw),importMD5=md,ue=sha(p))
    return dict(meshes=meshes,arraysExact=sum(len(x['arrays'])for x in meshes.values()),
                textureBytesExact=png,importRecord=cooked,material=sha(package/'Materials/M_CookingEatingSpoon_PBR.uasset'),
                binding=mount,manifest=authoring)

def obj(p):
    check(p.startswith('/Game/'),p)
    return ROOT/'Content'/(p[6:].split('.')[0]+'.uasset')

def fp(p):
    return {'path':p.relative_to(ROOT).as_posix(),'sha256':sha(p),'bytes':p.stat().st_size}

def lines(p,keys):
    f=ROOT/'Source/FPSGAME'/p
    content=f.read_text(encoding='utf-8-sig').splitlines()
    indices={k:[i for i,line in enumerate(content,1)if k in line]for k in keys}
    check(all(indices.values()),(p,indices))
    return dict(**fp(f),lines=indices)

def serialized_markers(blob,clip):
    """Read the legacy FName tags of these UE 5.8 packages. Refuse a changed layout."""
    version=blob.rfind(b'++UE5+Release-5.8',0,1024)
    offset=blob.find(b'/Game/',version)-4
    check(version>0 and offset>version,'UE 5.8 FName table not found')
    names=[]
    while offset+8<len(blob):
        size,=struct.unpack_from('<i',blob,offset)
        if not 1<=size<=4096 or offset+size+3>=len(blob) or blob[offset+size+3]:
            break
        names.append(blob[offset+4:offset+size+3].decode())
        offset+=8+size
    def tag(key,kind,size):
        return struct.pack('<IIIIIIB',names.index(key),0,names.index(kind+'Property'),0,0,size,0)
    target={'NativeConsumeArm':0.,'NativeTwoHandConsume':0.,
            'Contact':clip['times']['contact'],'Release':clip['times']['release']}
    records={}
    for m in re.finditer(re.escape(tag('MarkerName','Name',8)),blob):
        pos=m.end()
        name_index,instance=struct.unpack_from('<II',blob,pos)
        name=names[name_index]
        check(instance==0 and name in target and name not in records,name)
        pos+=8
        check(blob[pos:pos+25]==tag('Time','Float',4),name)
        seconds,=struct.unpack_from('<f',blob,pos+25)
        check(math.isclose(seconds,target[name],abs_tol=1e-6),name)
        pos+=29
        check(blob[pos:pos+25]==tag('TrackIndex','Int',4),name)
        index,=struct.unpack_from('<i',blob,pos+25)
        records[name]=dict(time=seconds,track=index,offset=m.start())
    check(records.keys()==target.keys() and len({r['track']for r in records.values()})==1,records)
    length,=[struct.unpack_from('<f',blob,m.end())[0]for m in re.finditer(re.escape(tag('SequenceLength','Float',4)),blob)]
    check(math.isclose(length,clip['duration'],abs_tol=1e-6),length)
    return dict(sequenceLength=length,markers=records)

def compare_anim(job):
    timing='Consume.EatBowlSpoon'
    src=ROOT/OUT
    one=load(job/MOTION)
    game=load(ROOT/MOTION)
    profiles=['bowl_spoon_meal','plate_spoon_meal']
    authored=load(job/OUT/'authored.json')
    ref=load(src/'authored.json')
    current=authored['clips'][timing]
    native=ref['clips'][timing]
    check(len(current['frames'])==232 and current['rate']==60 and len(authored['names'])==342,timing)
    a,b=np.asarray(current['frames']),np.asarray(native['frames'])
    check(a.shape==b.shape==(232,342,10),a.shape)
    difference=np.max(np.abs(a-b),axis=(0,1))
    check(np.array_equal(a,b) and authored==ref,('3P mismatch',difference))
    check(load(job/OUT/'author-fit.json')==load(src/'author-fit.json'),'3P solver history')
    shared=load(job/OUT/'fitted_hands_shared.json')
    check(shared==load(src/'fitted_hands_shared.json'),'1P/3P fit mismatch')
    check(all(one[k]==game[k] for k in profiles),'1P profile mismatch')
    check(set(one)=={'shoulder','elbow_pole',*profiles},'unexpected inputs')
    changes=[k for k,v in game[profiles[0]].items()if game[profiles[1]].get(k)!=v]
    check(changes==['digits'],changes)
    first={}
    for name in profiles:
        v=one[name]
        check(v['two_handed'] and v['independent_right_hand'],name)
        for k in v['times']:
            check(v['times'][k]==current['times'][k],k)
        for k in ('contact','release'):
            check(math.isclose(v['times'][k],current[k]*current['duration']),k)
        for side,prefix in [('left',''),('right','right_')]:
            for k,n in [('grip_in_palm','grip_in_palm'),('grip_in_object','grip_in_object'),('object_rotation','object_euler'),('palm_rotation','palm_euler')]:
                check(v[prefix+k]==shared[side][n],(name,side,k))
        first[name]=dict(exact=True,keys=[len(v['keys']),len(v['right_keys'])],
                         digits=[len(v['digits']),len(v['right_digits'])],
                         profileSHA256=hashlib.sha256(json.dumps(v,sort_keys=True).encode()).hexdigest(),
                         times=v['times'],secondSwallow=v['second_swallow_time'],bowlDrink=v['bowl_drink_time'])
    body=load(ROOT/'Content/ColdSteelData/player_body.json')
    saved=load(src/'assets-saved.json')
    jason=body['clips'][timing]
    kaitlin=body['body_variants']['kaitlin']['clips'][timing]
    suffix=hashlib.sha256(jason.encode()).hexdigest()[:10]
    check(jason==saved['jason'] and kaitlin==saved['kaitlin'],saved)
    check(kaitlin.split('.')[-1]=='K_'+suffix+'_'+jason.split('.')[-1],suffix)
    check(saved['duration_s']==current['duration'],saved)
    check(body['body_mesh']==authored['mesh'],'Jason mesh')
    install=ROOT/'SourceAssets/KaitlinPlayer20261023/native_install_receipt.json'
    kmesh,=[p for p in load(install)['skeletal_meshes'] if '/Body/SKM_MHC_Kaitlin_BodyMesh.' in p]
    paths={}
    for who,clip,mesh in [('jason',jason,authored['mesh']),('kaitlin',kaitlin,kmesh)]:
        asset=obj(clip)
        blob=asset.read_bytes()
        markers=set(saved['markers'])
        check(markers=={'Contact','Release','NativeConsumeArm','NativeTwoHandConsume'},markers)
        check(b'AuthoredSyncMarkers' in blob and b'ConsumeTiming' in blob and all(m.encode()in blob for m in markers),clip)
        check(mesh.split('.')[0].encode()in blob and clip.split('.')[0].encode() in blob,clip)
        if who=='jason':
            check(sha(src/'authored.json').encode() in blob,'Jason authoring hash')
        paths[who]=dict(package=fp(asset),target=fp(obj(mesh)),timing=serialized_markers(blob,current),animation=clip)
    routes={
        'runtime':lines('Items/FPSPotionUseComponent.cpp',['IsShallowPlateDish(Definition)','IsBowlDish(Definition)','dish_crystal_dumplings','dish_hunter_pot_stew','dish_tomato_scrambled_eggs','dish_tomato_stir_fry_pork','dish_vegetable_meat_soup','Motion.BowlDrinkTime','Motion.SecondSwallowTime','Spoon->AttachToComponent','Motion.Contact','Motion.Release']),
        'mount':lines('Characters/FPSPlayerBodyConsumable.cpp',['EatingSpoonMeshPath','BowlDish&&I==1','FVector(10.2,0.,0.05)']),
        'selector':lines('Characters/FPSPlayerBodyAnimInstance.cpp',['Consume.EatBowlSpoon','AuthoredSyncMarkers','ConsumeBowlDrinkWeight','NativeTwoHandConsume']),
        'pose':lines('Characters/FPSBodyConsumePose.inl',['ConsumeBowlDrinkWeight','ConsumePropContact','BowlLip'])}
    return dict(firstPerson=first,phaseDifferences=changes,sharedMounts=shared,translationRotationScaleMaxError=difference.tolist(),
                jasonSource=fp(src/'authored.json'),generatedSHA256=sha(job/OUT/'authored.json'),
                frameShape=list(a.shape),exact=True,clock=current['times'],mounts={k:current[k] for k in ('bowl_mount_hand_l','spoon_mount_hand_r','spoon_tip_local','bowl_near_lip_local')},
                animationPackages=paths,retargeter=fp(obj('/Game/Characters/KaitlinPlayer20261023/Motion/Rig/RTG_Jason_Kaitlin')),
                nativeInstall=fp(install),retargetScript=fp(TOOL/'save_bowl_spoon_eat_ue.py'),runtime=routes,
                historicalProfile=fp(src/'bowl_spoon_1p_profile.json'),
                observation='Both 1P profiles differ only in left digits. Shared timing and native clip include bowl-tip and bowl-drink sound on plates as well as soup. No change or gameplay test.',
                coverage='Numerical reconstruction of Jason authoring data. Package metadata and retarget linkage only for Kaitlin. No UE save, retarget or playback.')

def record(job):
    return dict(spoon=spoon(job),animation=compare_anim(job),ueRun=False,gameplayTested=False)
