"""Compare actual lower detail shapes without changing any body or pack recipe."""
from binding import *
from fit_scan import *
from paircheck import probe
from spans import mesh,posed,proposed as proposed_move
def evaluate(draft=False):
    jobs=read(ac/'R1/far_jobs.json');cs=contact_map('After')
    out=cache/('FarDraft'if draft else 'Far')
    out.mkdir(exist_ok=True,parents=True)
    for pose in ('rest','Rifle.Idle','Crouch.Idle'):
        for level in range(1,4):
            path=pose+'_LOD'+str(level)+'.json'
            maps=read(cache/'After'/path)
            both=read(cache/'After'/('simultaneous_'+path))
            for r in jobs:
                sex=r['sex'];ref=r['source']
                if draft:
                    lo=unpack(key(ref))[1];l=min(level,len(lo)-1)
                    pos,t,m,w=mesh(lo[l],red(ref,l),l)
                    if pose!='rest':pos=posed(ref,sex,pose,l,w)
                    pos+=proposed_move(r)[-len(pos):]if l==len(lo)-1 else proposed_move(r)[r['levels'][0]['added_vertices']+len(lo[0]['v']):][:len(pos)]
                    a={'t':t}
                else:pos,a,_=dressed(r['dest'],sex,pose,'waist',level)
                _,hip,sp=poses(sex,pose)
                band=rear(transform(pos,np.linalg.inv(sp)@hip),a['t'],-1.)
                for gid in r['sets']:
                    g=next(g for g in sets if g['id']==gid)
                    tag='/'.join((sex,gid,r['item']))
                    if draft:
                        from draft import gaps
                        maps[tag].update(gaps(pos,a,fields('Before',sex,g,pose)['waist'],sex))
                    else:
                        full,mid=belt_points(r['dest'],sex,pose,fields('Before',sex,g,pose)['waist'],level)
                        maps[tag].update(ref=r['dest'],full=sampling(full),mid=sampling(mid))
                    for it in bags:
                        q=cs[sex,it,g['pieces'][1]]
                        if q['rigid_mesh']:
                            R,p=placement(q);_,s=shape(q['rigid_mesh'],level)
                            base=s['v']@R.T+p;t=s['t']
                        else:
                            ref_=q['harness'];v,b,_=dressed(ref_,sex,pose,'spine',level)
                            m=red(ref_,level);f=np.array(q['current_and_previous_wpo'])
                            base=v+((v-f[:3])@f[3:12].reshape(3,3).T+f[12:15])*m[:,None]
                            s=slots(b);t=b['t'][(m[b['t']].min(1)>.975)&(s!=1)&(s!=2)]
                        depth=rear(base,t,1.)
                        both[tag+'/'+it]=probe(depth,band[None])[0]
            save(out/path,maps)
            save(out/('simultaneous_'+path),both)
            print(path,sum(x['full']['penetrating']for x in maps.values()if 'full'in x),sum(q['deep']for q in both.values()),max(q['peak']for q in both.values()),flush=True)
if __name__=='__main__':evaluate('draft'in sys.argv)
