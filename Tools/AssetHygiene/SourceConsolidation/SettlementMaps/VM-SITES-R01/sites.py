"""Offline compiler for the current outpost ID, repair and upgrade tables."""
from pathlib import Path
import json,re,hashlib,sys
def build(inputs):
    def text(key):return inputs[key].read_text('utf-8-sig')
    def enum(key,symbol):
        body=re.search(r'enum class '+symbol+r'[^{}]*\{(.*?)\}',text(key),re.S)[1]
        return {a:int(b)for a,b in re.findall(r'\b(\w+)\s*=\s*(\d+)',body)if a!='Count'}
    stream=enum('region','EOutpostSlot')
    site=enum('upgrade','EOutpost')
    tracks=enum('upgrade','ETrack')
    prices={a:dict(key=b,strips=int(c),stone=int(d),souls=int(e))for a,b,c,d,e in re.findall(
        r'\{\s*EOutpost::(\w+),\s*TEXT\("([^"]+)"\),\s*(\d+),\s*(\d+),\s*(\d+)\s*\}',text('repair'))}
    if set(prices)!=set(site) or sorted(site.values())!=list(range(9)) or sorted(stream.values())!=list(range(7)) or sorted(tracks.values())!=list(range(37)):
        raise ValueError('Outpost definitions changed')
    branches={};families={'LumberMill':'Lumber','WitchHut':'Research','HunterLodge':'Hunter','SteamWorkshop':'Steam','FishingCabin':'Fishing','SulfurMine':'Sulfur'}
    for name,idx in site.items():
        if name in stream:level='/Game/ForestPathStudy/VillageRegion/'+name+'/L_Forest'+name
        else:level=None
        branches[name]=dict(siteId=idx,repair=prices[name],streamSlot=stream.get(name),level=level,
                           tracks={k:v for k,v in tracks.items()if k.startswith(families.get(name,name))})
    if sum(len(r['tracks']) for r in branches.values())!=len(tracks):raise ValueError('Track groups changed')
    return branches
if __name__=='__main__':
    files=json.loads(Path(sys.argv[1]).read_bytes())
    inputs={k:Path(spec['path'])for k,spec in files.items()}
    if any(hashlib.sha256(p.read_bytes()).hexdigest()!=files[k]['sha256']for k,p in inputs.items()):raise ValueError('Inputs changed')
    print(json.dumps(build(inputs),sort_keys=True))
