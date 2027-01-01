"""Attach only this task's UE submission results without changing any queue files."""
from inventory import *
ids={
 'PistolAmmo':['0639343366326886966-c6947a5666a1421781c73082e11801a2'],
 'OffhandEquip':['0639343367340936845-9be3ee41d80c4850a66397df0a0d6265'],
 'DualStandards':['0639343371096903733-557ae5b7968e43f095a383237095ff17'],
 'LoneAndStaff':['0639343372485459660-fd77b5514261498d9c20c3861fb8ddf8'],
 'Assets':['0639343373545935643-85a413f8ac694a2c8435883bbfd2ea80'],
 'Sockets':['0639343395672175187-c88f3ca665694219b124a1116fc1b41d'],
 'Interfaces':['0639343377838719598-7aae788506be48e3a1cd7b7dcb50096c','0639343432062719497-950694a70a9342f997d786e319670aaa']}
def collect_receipts():
    result={}
    for name,batches in ids.items():
        items=[]
        for batch in batches:
            p=ROOT/'Saved/BuildEditor/QueueV2/Results'/(batch+'.json')
            if not p.exists():print('pending',name,batch);continue
            obj=load(p)
            check('PistolChecks-20270101'in obj['Label'],name)
            items.append({**{k:obj.get(k)for k in ('State','ExitCode','Revision','RuntimeBatch','Kind','Label','EndedUtc','WaitSeconds')},'request':batch,'receiptSha256':filehash(p)})
        result[name]=items
    print({k:[z['State']for z in lst]for k,lst in result.items()})
    if all(len(result[k])==len(ids[k])for k in ids):save(OUT/'queue.json',result)
if __name__=='__main__':collect_receipts()
