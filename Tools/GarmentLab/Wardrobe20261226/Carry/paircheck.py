"""Measure all 4 x 7 simultaneous accessory pairs in the spine frame per outfit and pose."""
from fit_scan import *
def probe(depth,belts):
    # Common Y contact columns. A projected overlap is a candidate; gaps between pieces can also trigger a probe.
    x=abs(np.arange(144)[:,None]*STEP-25.)
    ok=(depth>-998)&(belts>-998)&(zgrid[None,:]<115.)
    overlap=depth+belts
    return [dict(samples=int(mask.sum()),overlap=int((p>.2).sum()),deep=int((p>1.).sum()),core=int(((p>1.)&(x<11.)).sum()),peak=round(float(max(0.,p.max())),3))for p,mask in zip(np.where(ok,overlap,-999.),ok)]
def measure(ver,pose,lod=0):
    pb,mo,defs=read3('Before'if ver=='Draft'else ver)
    settled=contact_map('Before'if ver=='Draft'else ver)
    report={}
    proposed=np.load(cache/'BeltR3'/(pose+'.npz'))if ver=='Draft'else None
    for sex in rigs:
        for g in sets:
            s=g['pieces'][1];p=g['pieces'][2];gid=g['id']
            if ver=='Draft':bands=proposed[sex+'_'+gid]
            else:
                bands=[]
                for it in belts:
                    ref=beltref(mo,sex,it,s,p)
                    v,a,b=dressed(ref,sex,pose,'spine',lod)
                    bands.append(rear(v,a['t'],-1.))
                bands=np.stack(bands)
            for it in bags:
                q=settled[sex,it,s];ref=q['harness']
                if ver=='Draft':
                    from packs import altered,proposed as displacements
                    path=it[3:].split('_')[0].capitalize()+'_'+sex+'_'+gid
                    row=read(author/'Recipes'/('Web_'+path+'.json'))
                    v,a=altered(ref,sex,pose,'spine',displacements(row)[:len(shape(ref)[1]['v'])],0)
                else:v,a,b=dressed(ref,sex,pose,'spine',lod)
                mask=red(ref,lod)
                f=np.array(q['current_and_previous_wpo'])
                v+=((v-f[:3])@f[3:12].reshape(3,3).T+f[12:15])*mask[:,None]
                if q['rigid_mesh']:
                    R,pos=placement(q)
                    _,shell=shape(q['rigid_mesh'],lod)
                    base=shell['v']@R.T+pos
                    if ver=='Draft':
                        base[:,1]+=row['shift']
                        if it!=bags[3]:
                            pad=read(author/'Recipes'/('Pad_'+path+'.json'))
                            base+=displacements(pad).reshape(-1,6)[:,3:]@R.T
                    tri=shell['t']
                else:
                    base=v
                    tri=a['t'][(mask[a['t']].min(1)>.975)&(slots(a)!=1)&(slots(a)!=2)]
                depth=rear(base,tri,1.)
                data=probe(depth,bands)
                for i,belt in enumerate(belts):report['/'.join((sex,gid,belt,it))]=data[i]
    assert len(report)==728
    save(cache/ver/('simultaneous_'+pose+'_LOD'+str(lod)+'.json'),report)
    print(ver,pose,lod,sum(x['samples']for x in report.values()),sum(x['deep']for x in report.values()),sum(x['core']for x in report.values()),flush=True)
if __name__=='__main__':
    for ver in sys.argv[1:]:
        for pose in ['rest','Rifle.Idle','Crouch.Idle']:measure(ver,pose)
