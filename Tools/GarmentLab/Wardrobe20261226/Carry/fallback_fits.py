"""Extend the same fit to the retained fallback bodies and charcoal pullover variants."""
import defaults,packs,saddle,lumbar
from jobs import others
from packs import *
from saddle import restore
from lumbar import channel
out=author/'DefaultFits'
def group(shirt):
    g=copy.deepcopy(next(g for g in sets if g['id']=='ranger_field'))
    g['id']='Charcoal'if shirt else 'Default'
    g['pieces'][1]=shirt
    return g
@functools.lru_cache(12)
def form(sex,shirt,pose):
    return defaults.form(sex,shirt,pose)
def choose(ver,sex,g,pose):
    return form(sex,g['pieces'][1],pose)
def derive():
    out.mkdir(exist_ok=True,parents=True)
    packs.fields=saddle.fields=choose
    runs=[group(''),group('ue_field_sweater_charcoal')]
    saddle.sets=runs
    bands=[np.load(cache/'BeltR3'/(pose+'.npz')) for pose in poses_to_fit]
    fast=[{sex+'_'+g['id']:band[sex+'_ranger_field']for sex in rigs for g in runs}for band in bands]
    for sex in rigs:
        for g in runs:
            for item in bags:
                r=solution_bag(sex,g,item,fast[0][sex+'_'+g['id']],out)
                name=out/(r['id']+'.json')
                if not r.get('version'):restore(r,name)
                if read(name).get('version')!='P3':channel(name,fast)
    original={v['source_key']:v for v in others()}
    recipes=[]
    for file in sorted(out.glob('*.json')):
        r=read(file)
        r['kind']='Aux'+r['kind']
        if r['source_key']in original:r['companion']=original[r['source_key']]['id']
        recipes.append(r)
    assert len(recipes)==40==len({x['source_key']for x in recipes})
    assert len([x for x in recipes if x.get('companion')])==16
    save(ac/'R1/aux.json',recipes)
    print('CARRY_AUX',len(recipes))
if __name__=='__main__':derive()
