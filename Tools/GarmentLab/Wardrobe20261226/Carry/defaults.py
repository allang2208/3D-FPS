"""Check all 28 non-set routes (the actual default and the legacy charcoal shirt). No naked captures."""
from fit_scan import *
def form(sex,shirt,pose):
    pb,mo,_=read3('Before')
    m,b=rigged(mo,sex),rigged(pb,sex)
    if shirt:
        g=copy.deepcopy(next(g for g in sets if g['id']=='ranger_field'))
        g['pieces'][1]=shirt
        return build_field(mo,pb,g,sex,pose)
    ref=m['profiles'][b['body_mesh']]['native_bare_skin']
    v,a,bones=dressed(ref,sex,pose,'spine')
    tri=torso(v,a,bones,ref,'base')
    tri=tri[a['v'][tri,2].mean(1)>83.]
    return dict(back=rear(v,tri,-1.),radial=radial(v,tri,True),top=shoulder(v,tri,1.))
def run(ver):
    n=contact_map(ver)
    report={}
    for sex in rigs:
        for shirt in ('','ue_field_sweater_charcoal'):
            for pose in ['rest','Rifle.Idle','Crouch.Idle']:
                f=form(sex,shirt,pose)
                for item in bags:
                    q=n[sex,item,shirt]
                    tag='/'.join([sex,shirt or 'bare',item])
                    rec=report.setdefault(tag,{})
                    count=max([len(unpack(key(path))[1])for path in (q['harness'],q['rigid_mesh'])if path])
                    for lod in range(count):
                        samples=pack_points(q['harness'],sex,pose,q,f,lod)
                        rec[pose+'_'+str(lod)]=dict(zip(('shell','pads','strap','saddle'),map(sampling,samples)))
            print(ver,sex,shirt,flush=True)
    assert len(report)==28
    save(art/ver/'defaults.json',report)
if __name__=='__main__':run(sys.argv[1])
