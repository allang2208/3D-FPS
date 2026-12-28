"""Knee clearance refinement, initialized from tune.py with matched worst poses."""
start=json.loads((a/'crossover.json').read_bytes())
live=slice(70,None)
shell=surface('Coat')
tri=faces(shell[0][live],False).tolist()
cache=motions
tested=[]
def cost(cfg):
    p,w=controls(shell,second,cfg)
    q=flat(p[live],w[live])
    contacts=[]
    for i,T in enumerate(cache):
        cloth=tree(q@T,tri)
        contacts.append(len(cloth.overlap(legs[i]))+len(cloth.overlap(shoes[i])))
    hits=np.asarray(contacts)
    # Prioritise preserving clean original anchors, then contact amount and the worst single crumple.
    loss=float(hits.sum()+hits.max()*1.34+np.sum(hits>0)*32+hits[-6:].sum()*35.)
    loss+=cfg['tail_length']*4.+12.*abs(cfg['tail_edge']-.8) if 'tail_edge' in cfg else 0.
    tested.append(dict(config=cfg,contacts=contacts,cost=loss))
    return loss
cost(start)
def improve(options):
    seed=min(tested,key=lambda r:r['cost'])['config']
    for option in options:cost(dict(seed,**option))
    best=min(tested,key=lambda r:r['cost'])
    print('knee',best['cost'],best['contacts'][-6:],flush=True)
improve(dict(tail_edge=edge,tail_arc=arc,tail_carry=weight)for edge,arc,weight in itertools.product([-10.,-7.,-4.5,-2.,-1.,.8,5.,10.],[6.,11.,16.],[.64,.87,1.]))
improve(dict(tail_top=top,tail_run=run,back_support=spine) for top,run,spine in itertools.product([76.,80.,83.],[9.,14.,19.],[0.,.24,.58]))
improve(dict(tail_length=h,drape=d) for h,d in itertools.product([0.,1.6,2.5,3.56],[-1.,0.,1.36,2.4]))
improve(dict(knee=k,split_tail=s)for k,s in itertools.product([-.83,-.43,0.,.29,.68],[0.,.72]))
improve(dict(tail_edge=edge,tail_arc=arc,tail_carry=weight)for edge,arc,weight in itertools.product([-8.,-6.,-3.,.5],[5.,13.,19.],[.53,.78,1.]))
improve(dict(tail_length=h,rise=r,drape=d)for h,r,d in itertools.product([.0,2.8],[.4,1.88,3.38],[-1.2,.0,1.62]))
best=min(tested,key=lambda r:r['cost'])
name='envelope' if 'broad' in args else 'balanced'
(a/(name+'.json')).write_text(json.dumps(best['config'],indent=2))
(review/(name+'_clearance.json')).write_text(json.dumps(dict(frames=[list(q[:2]) for q in pick],variants=tested),indent=1))
print('Chosen',best,flush=True)
