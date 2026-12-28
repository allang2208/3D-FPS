import unreal as u,os,json,collections,itertools,math,hashlib,time
from pathlib import Path
out=Path(os.environ['FACILITY_OUT'])
world=u.EditorLoadingAndSavingUtils.load_map('/Game/GameMaps/L_Dungeon_Randomized')
g,=u.GameplayStatics.get_all_actors_of_class(world,u.AuthoredDungeonGenerator)
full=g.get_editor_property('module_catalog_json')
(out/'snapshot.json').write_text(full,'utf8')
c=json.loads(full); cores=c['themed_routes']['routes']
t={row['id']:row['sequence'] for row in cores}
cases=[(s,None) for s in [92247,1327166464,1380107440,0,-1,2147483647,-2147483648]+list(range(1,int(os.environ['FACILITY_COUNT'])+1))]
for order in itertools.permutations(sorted(t)):
    if order[0]<order[2]<order[4]:cases.append((130000+len(cases),order))
# Boundary repro from the 128-seed sweep. Exercise it even when the base count changes.
if not any(s==130229 for s,order in cases):
    cases.append((130229,['freight','treatment','power','ecology','staff_living','medical']))
modules={m['id']:m for m in c['modules']}
draws=collections.Counter(); issues=[];sizes=collections.Counter();failures=collections.Counter(); covered=set(); times=[];counts=collections.Counter()
plans={}
for idx,(seed,order) in enumerate(cases):
    if order:
        c['facility_flow']['probe_pair_order']=order
        g.set_editor_property('module_catalog_json',json.dumps(c,ensure_ascii=False,separators=(',',':')))
    g.set_editor_property('preview_seed',seed)
    g.call_method('GeneratePreview')
    r=json.loads(g.get_editor_property('layout_description'))
    P=r['pieces'];err=[]
    if idx<6 or seed==130229 or (not r['success'] and sum(failures.values())<3):
        (out/('layout-%s.json'%seed)).write_text(json.dumps(r,ensure_ascii=False),'utf8')
    if not r['success']:
        failures[r['failure']]+=1;err.append(['solver',r['failure'],r['probe_rejects']])
    else:
        assert r['layout_solver']=='facility_diamond_v2'
        times.append(r['plan_ms'])
        doors=collections.defaultdict(list)
        graph=collections.defaultdict(set)
        for i,p in enumerate(P):
            for d in p['ports']:doors[tuple(round(v,2) for v in d['position'])].append((i,d))
        seam={}
        for pos,items in doors.items():
            if len(items)==1 and math.dist(pos,c['start_position'])<.05:continue
            if len(items)!=2:err.append(['open',pos]);continue
            (i,a),(j,b)=items
            graph[i].add(j);graph[j].add(i)
            seam[(min(i,j),max(i,j))]=(pos,a)
            counts['mated_ports']+=1
            if max(abs(x+y) for x,y in zip(a['normal'],b['normal']))>.01 or (a['width'],a['height'])!=(b['width'],b['height']):err.append(['mismatch',i,j])
        cells=sorted((cell['min'][0],i,cell['min'],cell['max']) for i,p in enumerate(P) for cell in p['cells'])
        active=[]
        for left,i,lo,hi in cells:
            active=[x for x in active if x[2][0]>left+8.001]
            for j,other,upper in active:
                if i==j:continue
                counts['cell_pairs']+=1
                if any(min(hi[k],upper[k])-max(lo[k],other[k])<=8.001 for k in (1,2)):continue
                contact=seam.get((min(i,j),max(i,j)))
                if not contact:err.append(['volume_overlap',i,j]);continue
                center,door=contact;ax=0 if abs(door['normal'][0])>.9 else 1
                thick=max(45 if 'Treasure' in [P[i]['module'],P[j]['module']] else 30,*[modules[P[n]['module']].get('port_seam_depth_cm',0) for n in (i,j)])
                for k,limit in ((ax,thick),(1-ax,door['width']/2+30)):
                    if max(lo[k],other[k])<center[k]-limit-.12 or min(hi[k],upper[k])>center[k]+limit+.12:err.append(['deep_seam',i,j])
            active.append((i,lo,hi))
        reached=set();Q=[0]
        for i in Q:
            if i in reached:continue
            reached.add(i);Q+=list(graph[i]-reached)
        if len(reached)!=len(P):err.append(['disconnected',len(reached),len(P)])
        used=[]
        for route in ['Route1','Route2','Route3']:
            rooms=sorted((p for p in P if p['route']==route and p['combat']),key=lambda x:x['mission_depth'])
            ids=[p['module'] for p in rooms];sizes[len(ids)]+=1
            zones=[z for name in ids for z in t if t[z][0]==name];used.extend(zones)
            if len(zones)!=2:err.append(['zones',route,ids]);continue
            draws['>'.join(zones)]+=1
            if ids.index(t[zones[1]][0])-ids.index(t[zones[0]][2])!=2:err.append(['airlock',ids])
            for z in zones:
                seq=t[z]
                if modules[seq[2]]['encounter_role']!='zone_lord':err.append(['lord',z])
                for a,b in zip(seq,seq[1:]):
                    gap=ids[ids.index(a)+1:ids.index(b)]
                    if len(gap) not in [1,2] or any(modules[n].get('zone')!=z for n in gap):err.append(['gap',a,b,gap])
                if abs(rooms[ids.index(seq[0])]['origin'][2]-rooms[ids.index(seq[2])]['origin'][2])>.1:err.append(['height',z])
            covered.update(ids)
        if err:(out/('bad-layout-%s.json'%seed)).write_text(json.dumps(r,ensure_ascii=False),'utf8')
        if not order:plans[str(seed)]=sorted(p["module"] for p in P if p['module'].startswith('B9_'))
        if sorted(used)!=sorted(t):err.append(['missing',used])
        if not all(e['realized'] for e in r['mission_edges'] if not e['optional']):err.append(['mission'])
    if err:issues.append(dict(seed=seed,forced=order,errors=err))
    if idx%20==0 or idx+1==len(cases):
        stats=dict(measurements=counts,done=idx+1,planned=len(cases),failures=failures,bad=len(issues),examples=issues[:6],route_counts=sizes,ordered_pairs=draws,unique_branch_modules=len(covered),max_ms=max(times,default=0))
        (out/'summary.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2),'utf8')
        u.log('FacilityR10 %d layouts %d failed'%(idx+1,len(issues)))
(out/'plans.json').write_text(json.dumps(plans),'utf8')
(out/'issues.json').write_text(json.dumps(issues,ensure_ascii=False),'utf8')
