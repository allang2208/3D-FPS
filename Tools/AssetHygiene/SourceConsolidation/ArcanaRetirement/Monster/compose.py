"""Private offline assembly compiler. Only the staged tables and Python's standard library are visible."""
from pathlib import Path
import sys,os,math,struct,hashlib,json,re,collections,zipfile
sys.path.insert(0,str(Path(__file__).resolve().parent))
from formats import need,digest,rebuild_rig

def encoded(v):return json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf8')
def load(p):return json.loads(Path(p).read_bytes())
def put(path,value):
    with Path(path).open('xb')as f:f.write(encoded(value))
def package(ref):
    if not ref:return ''
    x=re.search('/Game/[A-Za-z0-9_/-]+',ref)
    return x[0]if x else''
def type_for(k):
    if k in ('StaticMesh','SkeletalMesh','Skeleton','PhysicsAsset','IKRigDefinition','IKRetargeter'):return 'rig_or_mesh'
    if k.startswith(('Anim','BlendSpace','PoseAsset')):return 'animation'
    if k.startswith(('Material','Texture','Subsurface')):return 'surface'
    if k.startswith(('Sound','MetaSound')):return 'audio'
    if k.startswith(('Niagara','Particle','VectorField')):return 'effects'
    if k.startswith('Blueprint'):return 'blueprint'
    return 'support'
def matching(paths,pattern):
    if pattern.endswith('/')and '%' not in pattern:return []
    # A format span and a name predicate are potential dispatch paths, not observed gameplay.
    spec=pattern.split('.',1)[0]
    tokens=[]
    for seg in re.split(r'(%[0-9]*[dsu])',spec):
        if re.fullmatch(r'%[0-9]*[du]',seg):tokens.append(r'[0-9]+')
        elif seg=='%s':tokens.append(r'[A-Za-z0-9_]+')
        else:tokens.append(re.escape(seg))
    if spec.endswith('_'):tokens.append(r'[A-Za-z0-9_]+')
    rex=re.compile(''.join(tokens))
    return sorted(p for p in paths if rex.fullmatch(p))
def donor_links(routes):
    roots={}
    for i,t in routes.items():
        for p in t['source_roots']:
            if not p.startswith('FData/Content/'):continue
            q='/Game/'+p.removeprefix('FData/Content/').removesuffix('.uasset')
            roots.setdefault(q,set()).add(i)
    return roots
def consumers(roots,item,current):
    if item.startswith('/Game/Skills/'):return ['FX-CORE-R01','FX-ENEMY-R01']
    for q in [item,*[p.as_posix()for p in Path(item).parents]]:
        if q in roots:
            return sorted(roots[q]-{current})
    return []
def resolved_profile(cfg,creature,actor,inheritance):
    # Same key fallback table as the current profile code. Values precede LargeBody trait multiplication.
    if creature=='MonsterPreloadRegistry':return dict(type='shared',data=cfg)
    key=creature
    if actor.startswith('BP_')and any(x.endswith('.NurseZombie') for x in inheritance):
        key='nurse'
    if creature=='obelisk_researcher':key='blue_crystal_researcher'
    if creature=='eyeless_watcher':key='chain_watcher'
    rows=cfg['species'].get(key,{})
    if not rows and not any('NurseZombie'in x for x in inheritance):return dict(source='no explicit species record',candidate=key)
    result={}
    for r,values in cfg['ranks'].items():
        v=rows.get(r,values['default_maximum'])
        result[r]=dict(requested=v,tier_before_traits=0 if v<=0 else 200*max(1,min(5,math.floor(v/200+.5))),
            origin='species'if r in rows else 'rank')
    return dict(source=key,types=result,dynamic_traits='MonsterTraits::ToughnessMultiplier applied at runtime')
def bones(raw):
    data=rebuild_rig(raw)
    # Regenerate compact component-space rest translations, retaining original scale/rotation as local data.
    # Spatial reconstruction uses local matrices multiplied in hierarchy order, in centimetres.
    world=[]
    for idx,row in enumerate(raw['poses']):
        x,y,z,w,tx,ty,tz,sx,sy,sz=row
        m=[[(1-2*(y*y+z*z))*sx,2*(x*y-z*w)*sy,2*(x*z+y*w)*sz,tx],
           [2*(x*y+z*w)*sx,(1-2*(x*x+z*z))*sy,2*(y*z-x*w)*sz,ty],
           [2*(x*z-y*w)*sx,2*(y*z+x*w)*sy,(1-2*(x*x+y*y))*sz,tz]]
        parent=raw['rows'][idx][1]
        if parent>=0:
            a=world[parent]
            m=[[sum(a[j][k]*m[k][i]for k in range(3))+(a[j][3] if i==3 else 0.)for i in range(4)]for j in range(3)]
        world.append(m)
    return data,dict(stream=raw['stream'],names=[t[0]for t in raw['rows']],parents=[t[1]for t in raw['rows']],local=raw['poses'],
                world_cm=[[round(m[i][3],6)for i in range(3)]for m in world])
def assemble(raw,routes):
    controls=raw['definition'];task=raw['task'];key=controls['species'];actor=controls['actor'];shared=task=='MO-SHARED-R01'
    packs=raw['assets'];symbols=raw['code'];roots=donor_links(routes)
    edges={};bp={};entrypoints=set();direct={};templates=[];spells={};shape={};wear={};clips={};bind={};files={};rank=set();gaps={};controls_out={}
    dispatch={};traits={};source_by_asset={};player_donors={}
    for name,d in sorted(symbols.items()):
        for _,_,tag in d.pop('spells',[]):
            spells[tag]='MG-'+tag.upper()+'-R01'
        for line,func,asset,hs in d.get('objects',[]):
            direct.setdefault(asset,[]).append([name,line,func,d['relation'],hs])
            if asset in packs and d['relation']!='related_branch':entrypoints.add(asset)
        for line,func,pattern,status in d.get('templates',[]):
            candidates=matching(packs,pattern)if status=='pattern'else []
            templates.append(dict(path=name,line=line,func=func,expression=pattern,mode=status,possible=candidates))
        d.pop('objects',None);d.pop('templates',None);d.pop('tokens',None)
        for line,func,label,value in d.get('switches',[]):traits.setdefault(label,[]).append([value,name,line,func])
        for line,func,roles in d.get('methods',[]):
            for role in roles:dispatch.setdefault(role,[]).append([name,line,func])
        if key=='unknown_humanoid'or key=='mirror_phantom':
            if any(v in name.lower()for v in ('presentation','loadout','equipment','magic','melee','bow','spell','body')):
                player_donors[name]=sorted(set(v[1]or''for v in d.get('dispatch',[])))
    types=collections.Counter()
    for q,row in sorted(packs.items()):
        kind=row['kind'];a=row['attributes'];types[kind]+=1
        linked=set(row.get('objects',{}))|set(row.get('soft',[]))
        linked.update(p for k in ('Skeleton','PhysicsAsset','Parent','PreviewSkeletalMesh','ParentClass') if (p:=package(a.get(k))))
        edges[q]=sorted(linked)
        if kind.startswith('Blueprint'):
            parent=(a.get('NativeParentClass','').split("'")[-2]if "'"in a.get('NativeParentClass','')else a.get('NativeParentClass',''))
            name=q.rsplit('/',1)[-1]
            matches=actor.casefold()==name.casefold()or actor==parent.rsplit('.',1)[-1]
            if key=='witch':matches=matches or parent.rsplit('.',1)[-1]=='WitchRebuiltMonster'
            # RigPreview is a real native class in RootCrown and M66. Match only
            # the explicitly versioned M27 study branches and diagnostic variants.
            if re.search(r'(?<!P)ReviewV\d+|Prototype|ReviewShot|Debug|Test\d*$',name,re.I):matches=False
            bp[q]=dict(declared_parent=parent,selected_identity=matches,native_class=a.get('ParentClass'),generated=a.get('GeneratedClass'),
               imported_components={x:y for x,y in row.get('objects',{}).items() if any(k in ('SkeletalMesh','AnimSequence','PhysicsAsset','MaterialInstanceConstant','StaticMesh','NiagaraSystem')for k in y)})
            if matches:entrypoints.add(q);rank.add(parent)
        if 'binding'in row:
            t=row.pop('binding');data,rest=bones(t)
            rel='Bind/'+rest['stream']+'.bin';files[rel]=data
            bind.setdefault(rest['stream'],dict(**rest,archive=rel))
            row['pose']=dict(id=t['stream'],offset=t['offset'],bytes=len(data))
        if kind in ('StaticMesh','SkeletalMesh'):
            shape[q]=dict(class_name=kind,skeleton=package(a.get('Skeleton')),physics=package(a.get('PhysicsAsset')),
                  materials=sorted(p for p,kinds in row.get('objects',{}).items()if any('Material'in x for x in kinds)),
                  source_lods=row.pop('surfaces',[]),pose=row.get('pose',{}).get('id'))
        if kind.startswith('Material'):
            wear[q]=dict(parent=package(a.get('Parent')),maps=sorted(p for p,kinds in row.get('objects',{}).items()if any('Texture'in t for t in kinds)))
        if kind=='AnimSequence':
            curves=row.pop('motion',{})
            clips[q]=dict(skeleton=package(a.get('Skeleton')),duration=a.get('SequenceLength'),frames=a.get('Number of Frames'),
                rate=a.get('Source Frame Rate'),keys=a.get('Number of Keys'),source_control=curves)
        for k,v in row.items():
            if k.endswith('_limited'):gaps.setdefault(k,{})[q]=v
        for ref in row.get('source_records',[]):
            for src in ref.get('verified',[]):source_by_asset.setdefault(src,[]).append(q)
    reach=set(entrypoints);stack=sorted(reach)
    while stack:
        q=stack.pop()
        for obj in edges.get(q,[]):
            if obj in packs and obj not in reach:reach.add(obj);stack.append(obj)
    by_role={};possibly={p for t in templates for p in t['possible']}
    for n,t in sorted(packs.items()):
        status=('direct_or_class'if n in entrypoints else 'imported_or_soft_reference'if n in reach else
                'pattern_candidate'if n in possibly else 'retained_unclassified')
        by_role.setdefault(type_for(t['kind']),{}).setdefault(status,[]).append(n)
    # Build a deterministic animation-to-skin dispatch keyed by full skeleton path.
    # An exact skeleton name is one compatibility signal, not proof that the animation is selected.
    links={}
    for m,t in shape.items():
        if t['skeleton']:links.setdefault(t['skeleton'],dict(skins=[],clips=[]))['skins'].append(m)
    for m,t in clips.items():
        if t['skeleton']:links.setdefault(t['skeleton'],dict(skins=[],clips=[]))['clips'].append(m)
    for skeleton,t in links.items():
        rest=packs.get(skeleton,{}).get('pose',{}).get('id')
        if not rest:continue
        names={s.casefold():i for i,s in enumerate(bind[rest]['names'])}
        for skin in t['skins']:
            ident=shape[skin].get('pose')
            if not ident:continue
            indices=[names.get(name.casefold(),-1)for name in bind[ident]['names']]
            shape[skin]['mesh_to_skeleton']=indices
            shape[skin]['skeleton_pose']=rest
        for clip in t['clips']:
            channel=clips[clip]['source_control']
            if not channel:continue
            channels=channel['control_keys']
            channel['skeleton_pose']=rest
            channel['track_bindings']={k:names.get(k.removesuffix('_CONTROL').casefold(),-1)for k in channels}
    outside=sorted((set(n for xs in edges.values()for n in xs)|set(direct))-packs.keys())
    external={n:consumers(roots,n,task)for n in outside}
    # Clarify derived roles whose class-level paths would otherwise merge parent and child state.
    variant={}
    if key in ('small_hand','giant_hand'):variant=dict(native='A'+actor,profile_owner='AFleshHandMonster',selector='bMinion',required=key=='small_hand')
    if key=='eyeless_watcher':
        variant=dict(donor='MO-CHAIN-WATCHER-R01',body_source='GetBodyMeshPath',corpse_source='GetCorpseMeshPath',disabled=['bCanUseEyeLaser','bDropsHorrificEyeballOnDeath'])
        for prop in variant['disabled']:need(any(not v[0] for v in traits.get(prop,[])),prop)
        variant['branch_bodies']={n:'corpse'if 'CorpseFollow'in n else'body'for n in direct if '/ChainWatcher/Eyeless/'in n}
        need(set(variant['branch_bodies'].values())=={'body','corpse'},key)
        need(all('MO-CHAIN-WATCHER-R01'in external[n]for n in variant['branch_bodies']),key)
    if key=='obelisk_researcher':variant=dict(donor='MO-BLUE-CRYSTAL-RESEARCHER-R01',native='AObeliskResearcher',special='PostInitializeComponents')
    if key=='unknown_humanoid'or key=='mirror_phantom':variant=dict(runtime_outfit=True,sources=player_donors)
    if key in ('lantern_miner_zombie','hammer_miner_zombie'):variant=dict(donor='MO-MINER-ZOMBIE-R01',native='A'+actor)
    if actor.startswith('BP_'):variant=dict(blueprints=[p for p,v in bp.items()if v['selected_identity']],native_parents=sorted(rank))
    if key=='briar_hood_shotgun':variant=dict(donor='MO-BRIAR-HOOD-R01',weapon_state='shotgun')
    if key=='blue_crystal_severed_hand':variant=dict(donor='MO-BLUE-CRYSTAL-KNIGHT-R01',spawn='severed hand')
    profile=resolved_profile(raw['data']['monster-toughness.json'],key,actor,rank)
    wildlife=raw['data'].get('wildlife.json',{})
    if not shared and wildlife:
        wildlife={'source':wildlife.get('source'),'species':[x for x in wildlife.get('species',[])if x['id']==key]}
    # Export the declared keys as editable typed records, including source bindings and local retarget rows.
    out=dict(schema=1,id=task,owner=controls,selection=variant,profile=profile,attack_switches=traits,wildlife=wildlife,
      branch_bindings=dict(root=sorted(entrypoints),objects=direct,templates=templates,sources=symbols,by_role=by_role,blueprints=bp,skills=spells),
      assets=packs,mesh_layouts=shape,surfaces=wear,clips=clips,skeletons=bind,skin_dispatch=links,shared_inputs=external,
      production=dict(author_entries=raw['production'],author_documents=raw['author_sources'],source_properties=raw['source_properties'],exact_reimport=source_by_asset),
      boundaries=dict(unparsed=gaps,publication='Offline source/assembly export. Imported editor data is retained in the original packages.',
                      state='Definitions and package relations do not imply runtime activation. Path patterns and unsupported records remain explicit.'),
      counts=dict(packages=len(packs),classes=types,bodies=len(shape),animations=len(clips),poses=len(bind),reconstructed_control_tracks=sum(v['source_control'].get('controls',0)for v in clips.values()),
       keyed_values=sum(v['source_control'].get('samples',0)for v in clips.values()),exact_sources=len(source_by_asset),recognized_blueprints=sum(x['selected_identity']for x in bp.values()),
       source_files=len(symbols),author_scripts=len(raw['production']),unclassified=sum(len(v.get('retained_unclassified',[]))for v in by_role.values())))
    files['SkinMap.json']=encoded(links)
    files['CoreShapes.json']=encoded({p:[dict(vertices=layer['vertices'],min_cm=layer['min_cm'],max_cm=layer['max_cm'])for layer in shape[p]['source_lods']if 'vertices'in layer]for p in shape})
    files['SurfaceMap.json']=encoded(wear)
    files['Skeletons.json']=encoded(bind)
    files['Motion.json']=encoded(clips)
    files['Meshes.json']=encoded(shape)
    files['Blueprints.json']=encoded(bp)
    files['Sources.json']=encoded(dict(imports=source_by_asset,producers=raw['production'],roots=controls['source_roots']))
    files['Activation.json']=encoded(dict(declared=direct,classes=bp,controls=dispatch,templates=templates,roles=by_role,selection=variant,spells=spells))
    files['Assets.json']=encoded(packs)
    files['External.json']=encoded(external)
    return out,files

def build(d,routes):
    capture=load(d/'capture.json')
    need(capture['task']==d.name and routes[d.name]==capture['definition'],d)
    out,files=assemble(capture,routes)
    p=d/'Assembly.zip'
    with zipfile.ZipFile(p,'x',allowZip64=True)as z:
        for n,t in sorted(files.items()):
            info=zipfile.ZipInfo(n,(2026,12,31,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info._compresslevel=3
            z.writestr(info,t)
    with zipfile.ZipFile(p,'r')as z:
        need(set(files)==set(z.namelist()),d)
        for n,t in files.items():need(z.read(n)==t,n)
    out['products']={n:digest(t)for n,t in files.items()}
    put(d/'result.json',out)

def main():
    base=Path.cwd().resolve();opened=set()
    def guard(event,args):
        if event in ('subprocess.Popen','socket.connect','os.system'):raise PermissionError(event)
        if event!='open'or not isinstance(args[0],(str,bytes)):return
        p=Path(os.fsdecode(args[0])).resolve()
        if p.is_relative_to(base):opened.add(p.relative_to(base).as_posix())
        elif not p.is_relative_to(Path(sys.base_prefix)):raise PermissionError(p)
    sys.addaudithook(guard)
    routes=load('routing.json')
    for k in sys.argv[1:]:
        need(k in routes and re.fullmatch('[A-Z0-9-]+',k),k)
        build(base/k,routes)
        put(base/k/'reads.json',sorted(n for n in opened if n.startswith(k+'/')or n=='routing.json'))
        print('Exported',k,flush=True)
if __name__=='__main__':main()
