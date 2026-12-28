"""Confirm near-camera source packages byte-for-byte against the accepted LOD6 set."""
from manifest import *
def check():
    base=load(L/'current-mesh-hashes.json')
    cams=load(L/'paths.json')
    assert set(cams)==set(base) and len(cams)==492
    mismatches={}
    hk={}
    for key,ref in base.items():
        path=cams[key]
        assert path.startswith('/Game/')
        p=P/'Content'/(path[6:]+'.uasset')
        h=sha(p) if p.exists()else None
        if h!=ref:mismatches[path]=dict(before=ref,current=h)
        if path.startswith('/Game/Weapons/HK416/'):hk[path]=h
    registered=L/'installed.json'
    if (V/'Rose/published.json').exists():
        registered=V/'Rose/After/installed.json'
        assert sha(registered)==load(V/'Rose/published.json')['newManifest']
    banks=[r for r in load(registered)['by_asset'] if r['outputs']]
    assert len(banks)==183
    for r in banks:
        path=r['file']
        h=sha(P/'Content/ColdSteelData/FirstPersonArms/V10'/path)
        if h!=r['sha256']:mismatches[path]=dict(before=r['sha256'],current=h)
    allowed={}
    result=dict(patched=allowed,reference=sha(L/'current-mesh-hashes.json'),packages=len(base),banks=len(banks),hk416=hk,differences=mismatches)
    print('geometry',len(base),'hk',len(hk),'banks',len(banks),'changes',len(mismatches),list(mismatches)[:5])
    return result
if __name__=='__main__':print(check()['hk416'])
