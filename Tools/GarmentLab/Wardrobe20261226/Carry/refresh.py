"""Select camera groups with an earlier fitted package. Retain initial comparisons as intermediate evidence."""
from binding import *
from shutil import copyfile
def collect():
    pb,mo,_=read3('After')
    tags=set()
    snap=art/'After'
    revieweds=read(snap/'Studio/cases.json')
    reviewedc=read(snap/'Combined/cases.json')if (snap/'Combined/cases.json').exists()else {}
    review=[]
    def keep(section,code,names):
        for k in names:
            stem=code+'_'+k+'.png'
            old=snap/section/stem
            dest=cache/'OriginalViews'/section/stem
            if old.exists()and not dest.exists():
                dest.parent.mkdir(parents=True,exist_ok=True)
                copyfile(old,dest)
    for g in sets:
        for sex in rigs:
            name=g['id']+'_'+sex
            shirt=g['pieces'][1]
            def current(k,q):
                if k in belts:
                    if k==belts[-1]and q.get('tips')!=route(mo,sex,k,shirt)['quiver_motion']['arrow_tips']:return False
                    return q['mesh']==beltref(mo,sex,k,shirt,g['pieces'][2])
                return [q['mesh'],q['cargo']]==packref(pb,sex,k,shirt)
            for item in belts+bags:
                code=name+'_'+item
                if code not in revieweds:continue
                if not current(item,revieweds[code]):
                    keep('Studio',code,'ABC')
                    tags.add(g['id']);review.append(code)
            if name in reviewedc:
                record=reviewedc[name]
                if not all(current(k,q)for k,q in zip([record['belt'],record['pack']],record['meshes'])):
                    keep('Combined',name,'012')
                    tags.add(g['id']);review.append(name)
    missing=sorted(tags)
    print('Updating',len(review),'changed groups,',missing)
    save(cache/'pending_photos.json',dict(sets=missing,groups=review))
if __name__=='__main__':collect()
