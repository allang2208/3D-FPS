"""Compile a reversible current scene exchange from the saved external generator.
Keep map and authoring views distinct. No editor, import, gameplay or writes to game data.
"""
from pathlib import Path
import argparse,copy,hashlib,json,struct
def pack(v):return json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(v):return hashlib.sha256(v).hexdigest()
def scene_catalog(raw):
    pos=raw.find('{"version"'.encode('utf-16le'))
    if pos<4:raise ValueError('No generator payload')
    n=-struct.unpack_from('<i',raw,pos-4)[0]
    if not 0<n<=len(raw[pos:])//2 or raw[pos+2*n-2:pos+2*n]!=b'\0\0':raise ValueError('Invalid embedded catalog')
    return json.loads(raw[pos:pos+2*n-2].decode('utf-16le'))
def operations(left,right,prefix=()):
    if left==right:return []
    if isinstance(left,dict)and isinstance(right,dict):
        out=[]
        for k in sorted(set(left)|set(right)):
            if k not in left:out.append([prefix+(k,),'set',right[k]])
            elif k not in right:out.append([prefix+(k,),'drop',None])
            else:out+=operations(left[k],right[k],prefix+(k,))
        return out
    if prefix==('modules',) and [m['id']for m in left]==[m['id']for m in right]:
        return [op for i,(a,b)in enumerate(zip(left,right))for op in operations(a,b,prefix+(i,))]
    return [[prefix,'set',right]]
def recompose(src,patch):
    result=copy.deepcopy(src)
    for path,act,value in patch:
        t=result
        for k in path[:-1]:t=t[k]
        if act=='drop':t.pop(path[-1])
        else:t[path[-1]]=value
    return result
def build(files):
    def get(k):return json.loads(files[k].read_bytes())
    authors=get('catalog');routes=get('routes');bank=get('bank')
    live=scene_catalog(files['generator'].read_bytes())
    ab=authors['facility_flow']['layout_bank']
    lb=live['facility_flow']['layout_bank']
    if bank!=ab or ab['entries']!=lb['entries']or len(ab['entries'])!=120:raise ValueError('Layout revision changed')
    if len(authors['modules'])!=72 or len(routes['modules'])!=32:raise ValueError('Room branches changed')
    byName={mod['id']:mod for mod in live['modules']}
    layers={}
    for key,entry in lb['entries'].items():
        pieces=[]
        for p in entry['pieces']:
            body=byName[p['module']]
            pieces.append(dict(placement=p,partCount=len(body['parts']),family=body.get('family_id',body['id']),extent=[body['min'],body['max']]))
        layers[key]=dict(pieces=pieces,levels=entry['levels_cm'],pairs=entry['route_pairs'])
    patch=operations(authors,live)
    allowed={'runtime_assets','tunnel_lighting_revision','tunnel_lighting_runtime_assets_before','tunnel_lighting_removed_lights'}
    changes={}
    for path,op,value in patch:
        if path[0]=='modules':
            if path[2]not in allowed:raise ValueError('Unconfirmed module difference')
            changes.setdefault(live['modules'][path[1]]['id'],[]).append(path[2])
        elif path not in [('tunnel_lighting_revision',),('facility_flow','layout_bank','contract_sha1')]:raise ValueError('Inspect catalog change')
    if recompose(authors,patch)!=live:raise ValueError('Scene reassembly mismatch')
    if any(name in changes for name in ['BossPumpHall','MedicalDoctorOffice']):raise ValueError('Room revision changed')
    result=dict(rooms=len(byName),routeRooms=len(routes['modules']),layouts=len(layers),totalPlacements=sum(len(e['pieces'])for e in layers.values()),
       roomSummary=[dict(id=q['id'],parts=len(q['parts']),actors=len(q.get('runtime_actors',[])),ports=len(q.get('ports',[])),digest=sha(pack(q)))for q in live['modules']],
       catalogHash=sha(pack(authors)),savedHash=sha(pack(live)),routeHash=sha(pack(routes)),authorContract=ab['contract_sha1'],
       savedContract=lb['contract_sha1'],changes=changes,patch=patch,placements=sha(pack(layers)))
    return result,live,layers
if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('index',type=Path)
    cli.add_argument('--output',type=Path)
    a=cli.parse_args()
    spec=json.loads(a.index.read_bytes())
    files={k:Path(v['file'])for k,v in spec['inputs'].items()}
    for k,p in files.items():
        if p.resolve()!=p or sha(p.read_bytes())!=spec['inputs'][k]['sha256']:raise ValueError(k+' changed')
    result,live,layers=build(files)
    if spec.get('verified') and spec['verified']!=sha(pack(result)):raise ValueError('Result changed')
    if a.output:
        folder=a.output.absolute()
        if folder.parent!=Path(__file__).resolve().parents[5]/'Work' or folder.exists() or folder.resolve()!=folder:raise ValueError('New direct subdirectory of Work required')
        folder.mkdir()
        for filename,data in [('saved-layouts.json',layers),('saved-generator.json',live),('source-differences.json',result)]:
            with (folder/filename).open('xb')as f:f.write(pack(data))
    print(pack(result).decode('utf-8'))
