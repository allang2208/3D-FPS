"""Offline wildlife assembly compiler, runs exclusively in a disposable workspace."""
from pathlib import Path
import os,sys,hashlib,wave,json,struct,re,ast,runpy
import numpy as np
import cv2
from PIL import Image
from scipy.ndimage import distance_transform_edt,gaussian_filter,map_coordinates

HOME=Path(__file__).resolve().parent
need_root=HOME.parent
sys.dont_write_bytecode=True
sys.path.insert(0,str(HOME))
from formats import need,string,u32,package_names,rebuild_rig,channels
from native import CODEC,parse_asset,positions,unpack_chunks
from legacy_mesh import geometry
from compare import compare
Image.init()
root=Path.cwd().resolve()
need(root==need_root and HOME.name=='Compiler',root)
pkg=root/'FData/Content'
tool=root/'Project/Tools/Wildlife'
src=root/'Project/SourceAssets'
out=root/'Author'
seen=set()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def dump(p,v):
    p.parent.mkdir(exist_ok=True,parents=True)
    with p.open('x',encoding='utf8',newline='\n')as f:
        json.dump(v,f,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)


def guard(event,args):
    if event in ('socket.connect','os.system','subprocess.Popen'):raise PermissionError(event)
    if event=='ctypes.dlopen'and args[0] and Path(args[0]).resolve()!=CODEC.resolve():raise PermissionError(args[0])
    if event!='open'or not isinstance(args[0],(str,bytes)):return
    p=Path(os.fsdecode(args[0])).resolve()
    if p.is_relative_to(root):
        seen.add(p.relative_to(root).as_posix())
    elif not p.is_relative_to(Path(sys.base_prefix).resolve()):raise PermissionError(p)


def site(path):
    return '/Game/'+path.relative_to(pkg).with_suffix('').as_posix()


def local(name):
    need(name.startswith('/Game/') and '..' not in Path(name).parts,name)
    return pkg/(name[6:]+'.uasset')


def original_map():
    code=ast.parse((tool/'create_wildlife_assets.py').read_text('utf8'))
    assigns={q.targets[0].id:q.value for q in code.body if isinstance(q,ast.Assign) and isinstance(q.targets[0],ast.Name)}
    profile={}
    for dic in assigns['SPECIES'].elts:
        spec={ast.literal_eval(k):ast.literal_eval(v) for k,v in zip(dic.keys,dic.values)if ast.literal_eval(k)!='source'}
        profile[spec['id']]=spec
    return profile,ast.literal_eval(assigns['SLOTS'])


def material_refs(path):
    b=path.read_bytes()
    need(u32(b,4)==-7,path)
    size=u32(b,24+u32(b,20)*20)
    need(0<size<=len(b),path)
    return sorted({s.decode()for s in re.findall(rb'/Game/AnimalVarietyPack/[A-Za-z0-9_/]+',b[:size]) if s.decode()!=site(path)})


def available_files(cfg):
    return {key:root/key for key in cfg['sources']}


def native_shape(path,row):
    shape=out/'BoarAppearance'
    shape.mkdir()
    raw=path.read_bytes()
    need(row['kind']=='SkeletalMesh'and 'binding'in row and 'surfaces'in row,path)
    pose=row['binding'];data=rebuild_rig(pose)
    need(data==raw[pose['offset']:pose['offset']+pose['bytes']],'boar rest data')
    dump(shape/'Bind.json',pose)
    for j,layer in enumerate(row['surfaces']):
        part=shape/('LOD%d'%j)
        points=positions(raw,layer['offset'])
        unpacked=b''.join(unpack_chunks(raw,layer['offset']))
        need(len(unpacked)==struct.unpack_from('>Q',raw,layer['offset']+16)[0] and digest(points)==layer['position_sha256'],path)
        np.save(part.with_suffix('.npy'),points,allow_pickle=False)
        need(digest(np.load(part.with_suffix('.npy'),allow_pickle=False))==digest(points),'native vertex stream')
        with part.with_suffix('.meshdescription').open('xb')as f:f.write(unpacked)
        layer['source_digest']=digest(unpacked)
    dump(shape/'Mesh.json',row['surfaces'])
    return [v['vertices']for v in row['surfaces']]


def take_list(species):
    voice=[f'SW_{species}_{role}_{j+1:02}'for role,n in [('Alarm',2),('Hurt',2),('Death',1)]for j in range(n)]
    if species.startswith('deer_')or species=='boar':
        voice += ['SW_'+('deer'if species.startswith('deer_')else'boar')+'_Hoof_%02d'%n for n in range(1,5)]
    if species=='crow':voice+=['SW_crow_Wings_01','SW_crow_Wings_02']
    return voice


def animal(cfg,folder,active,packages,roster):
    species=cfg['species'];key=cfg['folder'];pack=cfg['pack']
    entries,slots=original_map()
    tracking={i['id']:i for i in read(src/'Wildlife20261022/authoring_manifest.json')['species']}
    source=entries[species]
    body=roster[species]
    bp=body['characterClass'].split('.')[0]
    da=body['animationSet'].split('.')[0]
    mesh='/Game/AnimalVarietyPack/'+pack+'/Meshes/SK_'+key
    skin=local(mesh)
    need(mesh in packages[da]['objects'] and mesh in packages[bp]['objects'],('blueprint or dataset revision',key))
    need(tracking[species]['mesh'].split('.')[0]==mesh and da in packages[bp]['objects'],key)
    shape=out/'Model';shape.mkdir()
    rig=geometry(skin.read_bytes(),shape,dump)
    donors={site(p):material_refs(p) for p in (pkg/'AnimalVarietyPack'/pack).rglob('*.uasset')if not p.stem.startswith('ANIM_')}
    missing_external=sorted({s for links in donors.values()for s in links if not local(s).is_file()})
    need(not missing_external,('unresolved model material',missing_external))
    records={}
    for p in sorted(active):
        n=site(p);row=packages[n]
        if row['kind']!='AnimSequence':continue
        b=p.read_bytes();names,_=package_names(b);motion=channels(b,names,True)
        registered=row['motion']
        need(motion['stream']==registered['stream'] and len(motion['tracks'])==registered['controls'],n)
        # Keep channel names, tangent bytes and individual time codes in the editable take.
        by_name={name.casefold():i for i,name in enumerate(rig['bones'])}
        motion['rig_map']={s:by_name.get(s.removesuffix('_CONTROL').casefold(),-1)for s in motion['tracks']}
        for k,v in motion['tracks'].items():
            need(sum(len(ch['values'])for ch in v.values())==registered['control_keys'][k],k)
        role=p.stem.removeprefix('A_WL_'+key+'_')
        spec=source['map'][role]
        supplier='/Game/AnimalVarietyPack/'+pack+'/Animations/ANIM_'+key+'_'+spec
        need(local(supplier).is_file(),supplier)
        _,loop,hold,terminal,next_key=slots[role]
        records[role]=dict(package=n,producer=supplier,in_saved_set=n in packages[da]['objects'],
                 controls=motion['controls'],keys=motion['samples'],source_digest=motion['stream'],recipe=dict(loop=loop,hold=hold,terminal=terminal,next_action=next_key))
        dump(out/'Motion'/(role+'.json'),motion)
    prior={z['slot']for z in tracking[species]['slots']}
    selected={role for role,v in records.items()if v['in_saved_set']}
    need(prior==selected,(prior,selected))
    additions=read(src/'HillsWildlifeGroups20261112/authoring_manifest.json')
    listed={a['slot'] for row in additions['species'] if row['id']==species for a in row['slots']}
    need(listed==set(records)-selected,('unmapped revisions',species,listed))
    need(all(name.encode()not in local(da).read_bytes()for name in listed),('check new DA slots',species))
    controls=dict(configuration=body,mesh=mesh,physics=site(next(folder.glob('PA*.uasset'))),
        species=species,blueprint=bp,dataset=da,mesh_data=rig,clips=records,extra_clips=sorted(set(records)-selected),
        appearance_candidates=[n for n,v in packages.items()if v['kind']=='SkeletalMesh'],external_inputs=donors,
        unresolved_original_links=missing_external,audio_edition='WL-SOUND-R01',audio_keys=take_list(species),loot_edition='WL-TROPHY-R01')
    counts=dict(lods=len(rig['lods']),bones=len(rig['bones']),clips=len(records),assigned=len(selected),
      samples=sum(x['keys']for x in records.values()),vertices=sum(layer['vertices']for layer in rig['lods']))
    if species=='boar':
        special='/Game/Monsters/Wildlife/Pig/Appearance/SK_WL_Boar'
        counts['appearance_vertices']=native_shape(local(special),packages[special])
        boar=src/'Wildlife/Boar'
        saved=out/'BoarAppearance'
        recipe=runpy.run_path(str(tool/'bake_boar_coat.py'))
        recipe['coat'](boar/'T_PigDirty_BaseColor.tga',boar/'coat_uv.npz',saved)
        recipe['mane_atlas'](saved)
        pixel={}
        for tag in ['T_WL_BoarCoat','T_WL_BoarMane']:
            name=tag+'.tga'
            candidate=Image.open(saved/name)
            original=Image.open(boar/name)
            need(candidate.size==original.size and candidate.mode==original.mode and candidate.tobytes()==original.tobytes(),name)
            pixel[name]=dict(size=original.size,sha256=digest(candidate.tobytes()))
        controls['coat']=pixel
        controls['appearance_policy']='Keep the separate variant; both saved Blueprint and animation set currently reference the stock mesh.'
    dump(out/'Assembly.json',controls)
    return dict(counts=counts,assembly=controls)


def sound(cfg,folder,active,packages,roster):
    sample=src/'HillsWildlifeAudio'
    edits=read(sample/'edits.json')
    mapping={k:take_list(k)for k in roster if k not in ('grizzly_bear',)}
    need(set(edits)=={n for a in mapping.values()for n in a},'new sound consumer')
    mixes={};index={}
    code=ast.parse((tool/'import_hills_audio.py').read_text('utf8'))
    for node in ast.walk(code):
        if isinstance(node,ast.Call)and isinstance(node.func,ast.Name)and node.func.id=='make_mix':
            role,near,far,n=[ast.literal_eval(x)for x in node.args]
            mixes[role]=dict(near=near,falloff=far,max_count=n)
    for name,recipe in edits.items():
        path=sample/'Masters'/(name+'.wav')
        entry=site(folder/(name+'.uasset'));wave_row=packages[entry]
        need(wave_row['kind']=='SoundWave'and hashlib.md5(path.read_bytes()).hexdigest()==wave_row['imports'][0]['FileMD5'].lower(),name)
        role=name.split('_')[-2]
        pair={'ATT_Hills'+role,'CON_Hills'+role}
        need(role in mixes and pair=={Path(n).name for n in wave_row['objects']},role)
        with wave.open(str(path),'rb')as f:
            need(f.getnchannels()==1 and f.getsampwidth()==2 and f.getframerate()==48000,name)
            channels=f.readframes(f.getnframes())
        a=np.frombuffer(channels,dtype='<i2')
        floating=a.astype('f4')/32768
        writer=out/'Sound';writer.mkdir(exist_ok=True)
        np.save(writer/(name+'.npy'),floating,allow_pickle=False)
        pcm=np.rint(np.load(writer/(name+'.npy'),allow_pickle=False)*32768).astype('<i2').tobytes()
        need(pcm==channels,'PCM conversion changed master')
        with wave.open(str(writer/(name+'.wav')),'wb')as f:
            f.setparams((1,2,48000,len(a),'NONE','not compressed'))
            f.writeframes(pcm)
        with wave.open(str(writer/(name+'.wav')),'rb')as f:
            need(f.readframes(f.getnframes())==channels,name)
        index[name]=dict(edit=recipe,role=role,set=sorted(pair),pcm_sha256=digest(pcm),samples=len(a),consumers=sorted(k for k,v in mapping.items()if name in v))
    result=dict(voices=index,mixes=mixes,bindings=mapping)
    dump(out/'Assembly.json',result)
    return dict(counts=dict(takes=len(index),mixes=len(mixes),samples=sum(v['samples']for v in index.values())),assembly=result)


def trophy(cfg,folder,active,packages,roster):
    # The original generator lives in an otherwise empty Work project. Its only
    # input is the retained recipe, not the FBXs or maps used for comparison.
    produced=src/'HillsWildlifeLoot'
    reference=root/'Reference'
    runpy.run_path(str(tool/'build_trophy_surfaces.py'))
    need(len(list(produced.glob('*.fbx')))==7,'trophy mesh output')
    need(len(list(produced.glob('*.png')))==14,'trophy map output')
    compare_mesh={}
    for p in sorted(produced.glob('*.fbx')):
        row=compare(p,reference/p.name)
        need(row['objects_matched']and not row['delta'],(p.name,row['delta']))
        compare_mesh[p.name]=dict(arrays=row['arrays'],signature=row['arrays_source'])
    maps={}
    for p in sorted(produced.glob('*.png')):
        expected=Image.open(reference/p.name);built=Image.open(p)
        need(expected.size==built.size and expected.mode==built.mode and expected.tobytes()==built.tobytes(),p.name)
        maps[p.name]=digest(built.tobytes())
    for n,p in packages.items():
        icon=reference/(Path(n).name+'.png')
        need(hashlib.md5(icon.read_bytes()).hexdigest()==p['imports'][0]['FileMD5'].lower(),icon)
    database=read(pkg/'ColdSteelData/items.json')
    loot={k:v['loot']for k,v in roster.items()}
    used={x['item'] for rows in loot.values()for x in rows}
    need(used<=set(database),'unknown wildlife item')
    detail={k:database[k]for k in sorted(used)}
    approved={}
    for ident,item in detail.items():
        name=item['world_mesh'].split('.')[0]
        obj=local(name);archive=parse_asset(obj,name)
        need(archive['kind']=='StaticMesh' and len(archive['surfaces'])==3,name)
        blobs=obj.read_bytes()
        author=root/'FData/ArtProduction/SourceAssets/Items/WildlifeLoot20261207'
        fbx=author/'Export'/(obj.stem+'.fbx')
        need(hashlib.md5(fbx.read_bytes()).hexdigest()==archive['imports'][0]['FileMD5'].lower(),obj)
        sub=out/'Items'/ident
        sub.mkdir(parents=True)
        for j,entry in enumerate(archive['surfaces']):
            path=sub/('LOD'+str(j))
            p=positions(blobs,entry['offset'])
            need(digest(p)==entry['position_sha256'],obj)
            np.save(path.with_suffix('.positions.npy'),p,allow_pickle=False)
            data=b''.join(unpack_chunks(blobs,entry['offset']))
            with path.with_suffix('.meshdescription').open('xb')as fp:fp.write(data)
            entry['source_digest']=digest(data)
        approved[ident]=dict(asset=name,source='FData/ArtProduction/SourceAssets/Items/WildlifeLoot20261207/Blends/'+obj.stem+'.blend',mesh=archive)
    result=dict(loot=loot,items=detail,active_meshes=approved,legacy_surfaces=maps,legacy_shapes=compare_mesh,
       packaged=sorted(packages),status='The historical pickup recipe is preserved. Current loot is bound to item IDs, not republished by this tool.')
    dump(out/'Assembly.json',result)
    return dict(counts=dict(meshes=len(compare_mesh),maps=len(maps),items=len(used),active_lods=sum(len(v['mesh']['surfaces'])for v in approved.values()),arrays=sum(v['arrays']for v in compare_mesh.values())),assembly=result)


def main():
    sys.addaudithook(guard)
    conf=read(root/'Job.json')
    folder=pkg/'Monsters/Wildlife'/conf['folder']
    active=sorted(folder.rglob('*.uasset'))
    need(len(active)==conf['count'],conf['id'])
    species=read(pkg/'ColdSteelData/wildlife.json')['species']
    roster={t['id']:t for t in species}
    parsed={site(p):parse_asset(p,site(p))for p in active}
    out.mkdir()
    build=animal if conf['pack'] else sound if conf['folder']=='Audio'else trophy
    product=build(conf,folder,active,parsed,roster)
    product.update(id=conf['id'],packages=parsed,package_count=len(parsed),runtime_tested=False)
    dump(root/'Result.json',product)
    dump(root/'Access.json',sorted(seen))
    print(conf['id'],len(parsed),product['counts'],flush=True)


if __name__=='__main__':main()
