"""Photo orders for the actual changed outfits. Use frozen Carry After as the baseline."""
from start27 import *
def build():
    jobs=read(stage/'inventory.json')['rows']
    original=read(ac/'After/inventory.json')['rows']
    assert len(original)==len(jobs)==286
    cases=[]
    for prior,current in zip(original,jobs):
        assert all(prior[k]==current[k]for k in ('group','rig','item','shirt'))
        if prior['selected']!=current['selected'] or current['wear']!=prior['wear']:
            cases.append(dict(rig=current['rig'],group=current['group'],item=current['item'],code='_'.join([current['group'],current['rig'],current['item']]),prior=prior,current=current))
    count=collections.Counter(r['group']for r in cases)
    batches=[['blue_mage','bandit_marksman'],['knight_plate'],['modern_tactical'],['priestess_guard'],['heavy_tactical'],['steel_chainmail','workwear'],['arcane_templar'],['st6_tactical'],['observatory_scholar'],['archmage'],['ranger_field']]
    assert {g['id']for g in sets}==set.union(*(set(batch) for batch in batches))
    expected={k:3*v for k,v in count.items()}
    for group in batches:assert sum(expected[k]+6 for k in group)<=78
    save(stage/'schedule.json',dict(batches=batches,expected=expected,cases=cases))
    print('CARRY_SCHEDULE',len(cases),sum(expected.values()),len(sets)*6)
if __name__=='__main__':build()
