from stage import *
from copy import deepcopy
def prepare(tailored=False):
    table=project/'Content/ColdSteelData/apartment_furniture_rest.json'
    raw=table.read_bytes()
    oldtable=json.loads(raw.decode('utf-8-sig'))
    profile=next(v for v in oldtable['furniture'] if '/ApartmentR22/Rooms/SM_R22_AP14_Sofa_' in v['mesh'])
    sofa=deepcopy(profile);chair=deepcopy(profile)
    for row,key in [(sofa,'Settee'),(chair,'Club')]:
        row['mesh']=out+'/Upholstery/SM_A23_'+key+'.SM_A23_'+key
    chair['slots']=[s for s in chair['slots'] if s['kind']=='ApartmentSofa'];chair['caption']='窗边单椅'
    additions=[sofa,chair]
    if tailored:
        dining=deepcopy(next(v for v in oldtable['furniture'] if '/ApartmentR22/Rooms/SM_R22_Staff_Chair_' in v['mesh']))
        additions.append(dining)
        for row,key in zip(additions,['DaySofa','BayChair','DiningShell']):
            row['mesh']=out+'/Tailoring/SM_A23_'+key+'.SM_A23_'+key
    assert len(sofa['slots'])==3 and len(chair['slots'])==1
    assert all('/ApartmentR23/' not in row['mesh'] for row in oldtable['furniture'])
    eol='\r\n' if b'\r\n' in raw else '\n'
    body=raw.decode('utf8');pos=body.index(eol+'  ],'+eol+'  "clips"')
    new=body[:pos]+','+eol+eol.join('  '+line for line in json.dumps(additions,ensure_ascii=False,indent=2).splitlines()[1:-1])+body[pos:]
    merged=json.loads(new.encode('utf8').decode('utf-8-sig'))
    assert merged['furniture']==oldtable['furniture']+additions and merged['clips']==oldtable['clips']
    if (base/'RestR22.json').exists() and raw!=(base/'RestR22.json').read_bytes():raise RuntimeError('Rest table drift')
    if tailored and (base/'RestR23.json').exists() and not (base/'pass09/RestR23.json').exists():
        shutil.copy2(base/'RestR23.json',base/'pass09/RestR23.json')
    (base/'RestR22.json').write_bytes(raw);(base/'RestR23.json').write_bytes(new.encode('utf8'))
    write(base/'seats.json',dict(original=sha(table),new=sha(base/'RestR23.json'),items=additions))
if __name__=='__main__':
    import sys
    prepare('--tailored' in sys.argv)
