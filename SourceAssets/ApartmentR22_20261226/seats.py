"""Append apartment-specific profiles by exact mesh reference. Never replace source aliases or animation clips."""
from stage import *
from copy import deepcopy
def prepare():
    directory=project/'Content/ColdSteelData'
    target=directory/'apartment_furniture_rest.json'
    data=target.read_bytes()
    source=read(base/'extract.json');kit=read(base/'imported.json')
    new={v['path']:kit[k]['path'] for k,v in source.items()}
    compiled={}
    for f in ('furniture_rest.json','apartment_furniture_rest.json','village_furniture_rest.json','hedgemaze_furniture_rest.json'):
        for v in json.loads((directory/f).read_text(encoding='utf-8-sig'))['furniture']:
            if v['mesh'].split('.')[0] in new:
                copy=deepcopy(v);p=new[v['mesh'].split('.')[0]]
                copy['mesh']=p+'.'+p.split('/')[-1]
                compiled[copy['mesh']]=copy
    base_table=json.loads(data.decode('utf-8-sig'))
    if len(compiled)!=5:raise RuntimeError('Review updated donor profile count')
    missing=compiled.copy()
    for v in base_table['furniture']:
        if v['mesh'] in compiled:
            if v!=compiled[v['mesh']]:raise RuntimeError('Preserve a concurrent profile edit')
            missing.pop(v['mesh'])
    if not missing:return
    eol='\r\n' if b'\r\n' in data else '\n'
    text=data.decode('utf-8')
    last=text.index(eol+'  ],'+eol+'  "clips"')
    block=json.dumps(list(missing.values()),ensure_ascii=False,indent=2).splitlines()[1:-1]
    combined=(text[:last]+','+eol+eol.join('  '+line for line in block)+text[last:]).encode('utf-8')
    check=json.loads(combined.decode('utf-8-sig'))
    assert check.pop('furniture')==base_table.pop('furniture')+list(missing.values())
    assert check==base_table
    before=base/'seats.before.json';after=base/'seats.after.json'
    before.write_bytes(data);after.write_bytes(combined)
    write(base/'seats.json',dict(target=str(target),before=sha(before),after=sha(after),new=compiled))
    print('AP22 profiles',len(compiled),sum(len(v['slots']) for v in compiled.values()))
def publish_profiles():
    info=read(base/'seats.json')
    target=project/'Content/ColdSteelData/apartment_furniture_rest.json'
    if sha(target)==info['after']:return
    if sha(target)!=info['before']:raise RuntimeError('Concurrent seat update')
    tmp=target.with_suffix('.ap22copy')
    with (base/'seats.after.json').open('rb') as src,tmp.open('xb') as dst:shutil.copyfileobj(src,dst)
    if sha(tmp)!=info['after'] or sha(target)!=info['before']:raise RuntimeError('Seat data changed')
    tmp.replace(target)
if __name__=='__main__':prepare()
