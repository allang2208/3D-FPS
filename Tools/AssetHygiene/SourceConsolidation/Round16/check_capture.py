"""Check the exclusive read-only commandlet scratch against the promoted inputs. No removal."""
from current16 import *
from mesh16 import check
ak='C-06';m='C-07'
def control():
    require(WORK.resolve()==WORK and WORK.parent==ROOT/'Work',WORK)
    for g in GUN:
        require((record(g)/'ledger.json').exists()and not root(g).exists() and not vault(g).exists(),g)
        receipt(g);receipt(g,'inputs-');receipt(g,'master-')
    require(sha(LEDGER)==load(REC/'ledger-final.json')['after'],LEDGER)
    first=receipt(ak,'master-');second=receipt(m,'master-')
    items={}
    for p in ('Exterior.fbx','OpticClear.fbx','seals.json'):
        items['SealCapture/'+p]=first[rel(revised(ak)/p)]['sha256']
        require(sha(revised(ak)/p)==items['SealCapture/'+p],p)
    for p in ('profiles.json','mw19.json'):items['Capture/'+p]=second['Evidence/UE/'+p]['sha256']
    for name in ('DraftLayer-profiles.json','LiveLayer-profiles.json','verify_draft.log','verify_live.log'):
        items[name]=sha(saved(m)/'Evidence'/name)
    items['seal_sockets.log']=first['Evidence/UE/seal_sockets.log']['sha256']
    items['current_after_queue.log']=second['Evidence/UE/current_after_queue.log']['sha256']
    require(not check(WORK/'Capture/Exterior.fbx',WORK/'SealCapture/Exterior.fbx'),'partial geometry')
    items['Capture/Exterior.fbx']=sha(WORK/'Capture/Exterior.fbx')
    p=WORK/'Capture/geometry-failure.json';require('Sockets' in load(p)['error'] and 'protected' in load(p)['error'],p)
    items['Capture/geometry-failure.json']=sha(p)
    refs=load(revised(m)/'reference.json')
    for key,row in load(WORK/'Capture/mw19.json').items():
        if 'keys_file'in row:items['Capture/'+row['keys_file']]=refs[key]['pose_digest']
    require(set(items)==set(table(WORK)) and len(items)==31 and {p for p in WORK.rglob('*')if p.is_dir()}=={WORK/'Capture',WORK/'SealCapture'},'unexpected capture')
    data={}
    for n,h in items.items():
        p=WORK/n;guard(p);require(sha(p)==h,p);data[n]=dict(**ident(p),sha256=h)
    return data
if __name__=='__main__':
    doc=control();path=REC/'capture-scratch.json'
    if 'record'in sys.argv:dump(path,doc);print(sha(path),len(doc),sum(t['allocated']for t in doc.values()))
    else:require(doc==load(path),path)
