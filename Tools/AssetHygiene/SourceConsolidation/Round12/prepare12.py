"""Build standalone candidates. Run only after matching Originals and Inputs receipts."""
from survey12 import *
import zlib,collections
from rebuild import Writer,load_codec
from restore_collection import rehydrate
from checkout import checkout
PRIMARY={
 'Viper':['PitViper_V2_single.blend','PitViper_V2_l.blend','PitViper_V2_r.blend','Viper_Rear_mixed.blend','Viper_Tang_v5.blend'],
 'HK416':['HK416_Gameplay_Editable.blend','HK416_Modular_Editable.blend','HK416_drum_Animations_Editable.blend','ue_hk416.blend'],
 'Eclipse':['EclipseSignal.blend','EclipseSignal_Reload.blend','EclipseSignal_ReloadLong.blend','EclipseX_Long.blend'],
 'Spellbook':['Spellbook_Alchemy.blend','Spellbook_16Pages.blend','Spellbook_Focus.blend','Spellbook_Recover.blend','PalmUpOpeningV24/Spellbook_PalmUp_Preview.blend']}
def eligible(g,table,rows):
    held={};links={}
    for rel,item in table.items():
        rec=rows[rel]
        if rel not in TARGETS[g] or item['risks'] or len(item['libraries']) not in (0,2) or rec['links']!=1 or rec['attr']&(1|1024|2048|4096|16384|262144) or any(v['stream'] and v['path']==rec['path'] for v in rows.values()):
            held[rel]='outside reviewed scope, retained unmodified'
            continue
        if any(k.lower() in rel.lower().split('/') for k in ('before','beforeassets','backup','recovery','archive','originals','vendor','raw')):
            held[rel]='original backup'
            continue
        deps=[]
        if item['libraries']:
            libs={rig_relative(rel,path,g) for path in item['libraries']}
            require(len(libs)==2,rel)
            deps.extend(rig_target(g,n) for n in rig)
        for kind,name,path in item['external']:
            if path.startswith('//') or (kind=='image' and Path(path).is_absolute()):
                p=(((base(g)/rel).parent/path[2:]) if path.startswith('//') else Path(path)).resolve()
                if p.is_relative_to(base(g)) and p.relative_to(base(g)).as_posix() in rows:
                    deps.append(p.relative_to(base(g)).as_posix())
                    continue
            held[rel]='external input not portable: '+path
        if rel not in held:links[rel]=sorted(set(deps))
    return links,held

def prepare(g,label):
    rows=originals(g);tab=load(REC/g/'survey.json')
    allowed,held=eligible(g,tab,rows)
    require(set(allowed)==set(TARGETS[g]),[(n,held.get(n)) for n in TARGETS[g] if n not in allowed])
    upstream={}
    if g in ('Eclipse','HK416'):
        for source,descriptor in rig.items():
            n=rig_target(g,source)
            donor=D/descriptor['source']
            require(sha(donor)==descriptor['sha256'],n)
            upstream[n]=donor
            rows[n]=dict(sha256=descriptor['sha256'],bytes=donor.stat().st_size)
    root=WORK/g/label/'SourceAssets'
    require(not root.exists(),root)
    lib=base(g)/LIB
    require(not (lib/'Editions'/(edition(g)+'.json')).exists(),'edition exists')
    groups=collections.defaultdict(list)
    for rel in allowed:
        for im in tab[rel]['images']:groups[im['sha']].append(im)
    keys={h for h,ims in groups.items() if len(ims)>1 and sum(x['used'] for x in ims)>ims[0]['size']+8192}
    shared={};sources={};images={};branches=collections.defaultdict(list);before=0;after=0
    codec=load_codec()
    for rel,deps in allowed.items():
        item=tab[rel];to_edit=[im for im in item['images'] if im['sha'] in keys]
        if not to_edit:continue
        p=base(g)/rel; row=rows[rel]
        require(plain(p) and all(row[key]==v for key,v in ident(p).items()),rel)
        scene=Scene(p);b=scene.raw
        require(digest(scene.encoded)==row['sha256'] and item==parse(scene),rel)
        edits=[];refs=[];rebase=[]
        for path in item['libraries']:
            dep=rig_relative(rel,path,g)
            if path.startswith('//') and (p.parent/path[2:]).resolve()==base(g)/dep:continue
            at,=[i+408 for code,t,ptr,i,n,count in blocks(b)
                 if code==b'LI\0\0' and t==15 and n==1472 and field(b,i+408,1024)==path]
            new='//'+os.path.relpath(base(g)/dep,p.parent).replace('\\','/')
            require(len(new.encode())<1024 and (p.parent/new[2:]).resolve()==base(g)/dep,path)
            edits.append((at,1024,new.encode().ljust(1024,b'\0'),None))
            rebase.append([at,path,new])
        for kind,name,path in item['external']:
            if path.startswith('//'):continue
            require(kind=='image' and Path(path).is_relative_to(base(g)),path)
            at,=[i+416 for code,t,ptr,i,n,count in blocks(b)
                 if code==b'IM\0\0' and t==242 and field(b,i+42,256)==name and field(b,i+416,1024)==path]
            new='//'+os.path.relpath(Path(path),p.parent).replace('\\','/')
            require(len(new.encode())<1024 and (p.parent/new[2:]).resolve()==Path(path),path)
            edits.append((at,1024,new.encode().ljust(1024,b'\0'),None))
            rebase.append([at,path,new])
        for im in to_edit:
            h=im['sha'];path=LIB+'/Textures/'+h[:2]+'/'+h+'.'+im['kind']
            tex=root/path
            payload=b[im['payload']:im['end']-56]
            require(len(payload)==im['size'] and digest(payload)==h,path)
            if not tex.exists():
                tex.parent.mkdir(parents=True,exist_ok=True)
                with tex.open('xb') as o:o.write(payload)
                require(sha(tex)==h,path)
                images[path]=dict(bytes=len(payload),sha256=h)
            relpath='//'+os.path.relpath(tex,(root/rel).parent).replace('\\','/')
            data=relpath.encode('utf8')
            require(len(data)<1024 and (p.parent/relpath[2:]).resolve()==base(g)/path,relpath)
            edits.extend([(im['path'],1024,data.ljust(1024,b'\0'),None),(im['pack'],24,bytes(24),None),
                          (im['first'],im['end']-im['first'],b'',path)])
            refs.append([im['name'],path,im['original'],im['size']])
        target=root/rel;target.parent.mkdir(parents=True,exist_ok=True)
        splices=[];old=at=0
        with target.open('xb') as fp:
            writer=Writer(fp)
            pending=bytearray()
            def send(v):
                for k in range(0,len(v),1048576):
                    pending.extend(v[k:k+1048576])
                    if len(pending)>=1048576:
                        writer.encode(bytes(pending));pending.clear()
            for start,length,data,path in sorted(edits):
                require(start>=old,rel)
                send(b[old:start]);at+=start-old
                if path:
                    head=b[start:start+1120];tail=b[start+length-56:start+length]
                    require(length==1120+images[path]['bytes']+56,path)
                else:head=b[start:start+length];tail=b''
                splices.append([at,len(data),head.hex(),path,tail.hex()])
                send(data);at+=len(data);old=start+length
            send(b[old:])
            if pending:writer.encode(bytes(pending))
            writer.finish()
        new=sha(target)
        meta=dict(scene=rel,backup_sha256=row['sha256'],original_stream=digest(b),images=refs,actions=item['actions'],
                  libraries=[],size=len(b),new_size=at+len(b)-old,splices=splices,editable=new)
        del b,scene,payload
        recipe=LIB+'/Recipes/'+rel+'.rebuild'
        recipepath=root/recipe
        recipepath.parent.mkdir(parents=True,exist_ok=True)
        with recipepath.open('xb') as f:f.write(zlib.compress(json.dumps(meta,ensure_ascii=False,separators=(',',':')).encode('utf-8'),9))
        spec=dict(sha256=new,original=row['sha256'],original_stream=meta['original_stream'],bytes=target.stat().st_size,recipe=recipe,
                  recipe_sha256=sha(recipepath),images=len(refs),dependencies=deps)
        if rebase:spec['rebase']=rebase
        for dep in deps:
            if dep not in shared:
                savecopy(upstream.get(dep,base(g)/dep),root/dep,rows[dep]['sha256'])
                shared[dep]=dict(source=dep,sha256=rows[dep]['sha256'],bytes=rows[dep]['bytes'])
        sources[rel]=spec
        branches[next(key for key in GROUPS[g] if rel.startswith(key+'/'))].append(rel)
        before+=row['allocated'];after+=alloc(target)
        if spec['bytes']>=row['bytes']:print('No space gain for individual scene',rel,flush=True)
    require(not(set(shared)&set(sources)),g)
    require(set(sources)==set(TARGETS[g]),sorted(set(TARGETS[g])-set(sources)))
    plan=dict(project=edition(g),revision=BATCH,description='Round 12 '+g,
              primary=[x for x in sources if any(x.endswith(y) for y in PRIMARY[g])],sources=sources,shared=shared,groups=branches,
              images=images,held=held,companions=[rel for rel in tab if rel not in sources],
              roots=GROUPS[g],recovery=str(NAS/g),inputs={})
    dump(root/indexfile(g),plan)
    print(now(),g,len(sources),len(images),sum(x['images'] for x in sources.values()),'paths',len(shared),'preserved',len(plan['companions']),'gross',before-after,flush=True)
    print('retained unchanged',len(held),flush=True)
    checkout(edition(g),WORK/g/(label+'Check'),source_root=root)
    trial=WORK/g/(label+'Check')/'SourceAssets'
    proof={}
    for rel,row in sources.items():proof[rel]=rehydrate(trial,rel,row)
    dump(WORK/g/(label+'-repacked.json'),proof)
    print(now(),g,'complete streams',len(proof),flush=True)
if __name__=='__main__':
    for group in sys.argv[2:]:prepare(group,sys.argv[1])
