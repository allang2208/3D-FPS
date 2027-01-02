"""Private data compiler. The input ZIP contains approved source records and one-hop headers only."""
from pathlib import Path
import os,sys,json,hashlib,zipfile,collections
from collections import defaultdict,Counter
BASE=Path.cwd().resolve()
sys.path.insert(0,str(BASE))
from external import decode,need
def digest(x):return hashlib.sha256(x).hexdigest()
def encoded(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf8')
def write(name,x):
    raw=encoded(x)
    with Path(name).open('xb')as f:f.write(raw)
    need(Path(name).read_bytes()==raw,name);return digest(raw)
def new():
    return dict(registered=[],spell={},monsters={},direct={},via_imports=[],indirect=[],reimport=[],authored_by=[])
def main():
    opened=set()
    def guard(k,args):
        if k in ('subprocess.Popen','os.system','socket.connect'):raise PermissionError(k)
        if k!='open'or not isinstance(args[0],(str,bytes)):return
        p=Path(os.fsdecode(args[0])).resolve()
        if p.is_relative_to(BASE):opened.add(p.relative_to(BASE).as_posix())
        elif not p.is_relative_to(Path(sys.base_prefix)):raise PermissionError(p)
    sys.addaudithook(guard)
    assets=defaultdict(new);routes={};magic={}
    monster_orphans=set();outside=[]
    with zipfile.ZipFile('Snapshot.zip')as z:
        data=json.loads(z.read('inventory.json'))
        members={'inventory.json'}
        for key,doc in data['inputs'].items():
            file='Sources/'+key+'.json';members.add(file)
            raw=z.read(file);need(digest(raw)==doc['sha256'],key);r=json.loads(raw)
            if key.startswith('FX-'):fx=r
            elif key.startswith('MO-'):
                local=set(r['assets'])
                roles=defaultdict(list)
                for label,groups in r['branch_bindings']['by_role'].items():
                    for how,package_names in groups.items():
                        for path in package_names:roles[path].append([label,how])
                routes[key]=dict(actor=r['owner']['actor'],role=r['owner']['scope'],selection=r['selection'],
                    source_roots=r['owner']['source_roots'],direct_and_derived=r['branch_bindings']['root'],
                    templates=r['branch_bindings']['templates'],skills=r['branch_bindings']['skills'],roles=r['branch_bindings']['by_role'],
                    declared=r['shared_inputs'],unresolved=r['boundaries'])
                need(key==r['id'],key)
                for package,v in r['assets'].items():
                    t=assets[package];t['registered'].append(key);t['type']=v['kind']
                    if roles[package]:t.setdefault('branch_roles',{})[key]=roles[package]
                    for path,how in v.get('objects',{}).items():
                        if path.startswith('/Game/')and path!=package:
                            assets[path]['monsters'].setdefault(key,{})[package]=how
                    for path in v.get('soft',[]):
                        if path.startswith('/Game/')and path!=package:
                            assets[path].setdefault('monster_soft',{}).setdefault(key,[]).append(package)
                for package,owners in r['shared_inputs'].items():
                    assets[package].setdefault('monster_scope',{})[key]=owners
                    if not owners:monster_orphans.add(package)
                for src,keys in r['production']['exact_reimport'].items():
                    for package in keys:
                        if package in assets and src not in assets[package]['reimport']:assets[package]['reimport'].append(src)
                for src,q in r['production']['author_entries'].items():
                    for package in q.get('game',[]):
                        if package in local or package in r['shared_inputs']:
                            if src not in assets[package]['authored_by']:assets[package]['authored_by'].append(src)
            elif key.startswith('MG-'):
                tid=r['skill']['skill'];m=r['preparation'];outside_names=m['boundary']['outside_registered_package_roots']
                magic[tid]=dict(edition=key,tree_nodes=len(r['skill']['specialization']['nodes']),preload=m['preload'],
                   ordered=[t['path']for t in m['ordered_bindings']],cross=outside_names)
                for pos,bind in enumerate(m['ordered_bindings']):
                    path=bind['path'];meta=m['metadata'].get(path,{})
                    spec=assets[path]['spell'].setdefault(tid,dict(edition=key,bindings=[],owner=meta.get('supply_route'),declared=meta.get('ownership'),
                                  source=meta.get('matched_imports',[]),script_hints=meta.get('recipe_mentions',[])))
                    spec['bindings'].append(dict(slot=pos,source=bind['use']))
                for path in outside_names:
                    need(tid in assets[path]['spell'],path);outside.append((tid,path))
        need(set(fx['spell_bundles'])==set(magic)and len(routes)==76 and len(magic)==17,'coverage')
        for p,owner in fx['owners'].items():assets[p]['registered'].append(owner)
        for p,uses in fx['uses'].items():assets[p]['direct']=uses
        for p,row in fx['parents'].items():assets[p]['via_imports']=row
        for p,row in fx['outside_imports'].items():assets[p]['via_imports']=row
        for p,row in fx['template_candidates'].items():assets[p]['template_candidates']=row
        for role,groups in fx['consumer_sets'].items():
            for path in groups['dependencies_only']:assets[path]['indirect'].append(role)
        for tid,row in fx['spell_bundles'].items():
            magic[tid]['fx_dependencies']=row['indirect']
            for p in row['indirect']:assets[p].setdefault('spell_dependencies',[]).append(tid)
        declared={p for p,t in assets.items()if t['registered']}
        names=(monster_orphans | set(fx['outside_imports'])|{p for _,p in outside})-declared
        need(set(data['packages'])==names,'snapshot diverged')
        sibling={};external={};counter=Counter();kind=Counter();legacy_versions=Counter()
        for p,spec in sorted(data['packages'].items()):
            state=spec['state'];counter[state]+=1
            e={k:v for k,v in spec.items()if k!='member'}
            if state=='parsed':
                raw=z.read(spec['member']);members.add(spec['member'])
                need(len(raw)==spec['header_bytes']and digest(raw)==spec['header_sha256'],p)
                details=decode(raw,p);e['header']=details;kind[details['type']]+=1
                legacy_versions[str(details['format'])]+=1
                assets[p]['type']=details['type']
                assets[p]['direct_source']=dict(path=spec['path'],import_hints=details['attributes'].get('imported_from',[]))
                for sub,how in details['dependencies'].items():
                    if sub in declared or sub in names:
                        assets[sub].setdefault('imported_by_external',{})[p]=how
                if 'stored_package_name'in details:sibling[p]=details['stored_package_name']
            external[p]=e
        need(members==set(z.namelist())and len(members)==len(z.infolist()),'archive membership');replayed=sorted(members)
    by_consumer=defaultdict(lambda:defaultdict(list))
    grouped=Counter();multi=[]
    for path,row in sorted(assets.items()):
        if path in external:row['resolution']=external[path]['state']
        elif row['registered']:row['resolution']='registered'
        elif path.startswith('/Engine/'):row['resolution']='engine'
        else:row['resolution']='outside_join'
        parties=set()
        for m in row.get('monster_scope',{}):
            by_consumer[m]['declared_donors'].append(path);parties.add(m)
        for m in row['monsters']:
            by_consumer[m]['imported_packages'].append(path);parties.add(m)
        for m in row.get('monster_soft',{}):
            by_consumer[m]['soft_paths'].append(path);parties.add(m)
        for m in row['direct']:
            key='FX-'+m+'-R01'
            by_consumer[key]['compiled_site_edges'].append(path);parties.add(key)
        for m in row['indirect']:by_consumer['FX-'+m+'-R01']['dependency_only'].append(path)
        for spell,v in row['spell'].items():by_consumer[v['edition']]['ordered_preload'].append(path);parties.add(v['edition'])
        for m in row['registered']:by_consumer[m]['registered'].append(path)
        row['consumers']=sorted(parties)
        if len(parties)>1:multi.append(path)
        grouped[row['resolution']]+=1
    crossing=[dict(spell=tid,path=p,resolved=assets[p]['resolution'],provider=assets[p]['registered'] or [assets[p]['spell'][tid]['owner']],
                   edition=assets[p]['spell'][tid]['owner'],sites=assets[p]['spell'][tid]['bindings'])for tid,p in sorted(outside)]
    need(len(crossing)==9 and all(v['resolved']in ('parsed','registered')for v in crossing),'unresolved magic binding')
    aim='/Game/Weapons/ThunderGodHammer20261028/JiLeiSeatV1/M_JiLeiAim'
    need(assets[aim]['spell']['thunderJudgment']['owner']=='WP-HM03-R01'and assets[aim]['resolution']=='parsed',aim)
    summary=dict(monster_branches=len(routes),spells=len(magic),specializations=sum(v['tree_nodes']for v in magic.values()),
       magic_external_references=len(outside),linked_to_fx=sum(p in fx['owners'] for t,p in outside),fx_external=len(fx['outside_imports']),
       monster_unmapped=len(monster_orphans),monster_resolved_in_fx=len(monster_orphans.intersection(fx['owners'])),
       external_names=len(names),external_state=counter,classes=kind,versions=legacy_versions,joined_state=grouped,
       multi_consumer_candidates=len(multi),multiple_source_roots=sum(len(x['registered'])>1 for x in assets.values()))
    members={'Packages.json':assets,'Consumers.json':by_consumer,'EditionSources.json':data['inputs'],'Spells.json':magic,
             'Species.json':routes,'External.json':external,'Shared.json':multi}
    products={n:write(n,v)for n,v in members.items()}
    mapping={p:dict(resolution=assets[p]['resolution'],consumers=assets[p]['consumers'],donor=assets[p]['registered'] or sorted({v['owner']for v in assets[p]['spell'].values()if v.get('owner')}),
                    dependent_actors=assets[p].get('monster_scope',{}),via=assets[p]['via_imports'],type=assets[p].get('type'),
                    archive=(external.get(p,{}).get('path',None)))for p in sorted(names|monster_orphans|{n for _,n in outside})}
    report=dict(id=data['edition'],summary=summary,magic_crossings=crossing,one_hop=mapping,aliases=sibling,
                outside_join={p:v.get('monster_scope',{}) for p,v in assets.items() if v['resolution']=='outside_join'},
                maps=[e['map_hint']for e in external.values()if e['state']=='map_name_present'],
                unresolved=[p for p,d in external.items()if d['state']=='missing'],products=products,
                boundaries=['Registered ownership is source scope, not proof of use. Consumers combine source references and package imports, not evaluated runtime events.',
                  'Template candidates, name-only strings, source file hints and optional package edges are not hard dependencies. Files outside the first hop are not traversed.',
                  'Map names are existence hints only. Their content was not opened. Missing historical routes and dynamic equipment are preserved, never removed.'],
                runtime_tested=False)
    write('result.json',report)
    write('reads.json',dict(local=sorted(opened),archive_members=replayed))
if __name__=='__main__':main()
