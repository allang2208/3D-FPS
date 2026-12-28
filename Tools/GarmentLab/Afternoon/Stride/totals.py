"""Same-frame ledger. Count both affected frames and pairs; one pair is not one visible defect."""
from pathlib import Path
import os,sys,json,csv
import numpy as np
r=Path(os.environ['AF_REVIEW'])
side=Path(os.environ['DN_WORK'])/'Author/Tracks'
def get(n):return json.loads((r/n/'contacts.json').read_bytes())
categories={
    'Skirts':['Tunic-Coat','Tide_reverse-Tunic'],
    'Trousers':['Coat-Leg','Tunic-Leg','Tide_reverse-Leg','Trim-Leg'],
    'Boots':['Leg-Boot','Coat-Boot','Tide_reverse-Boot'],
    'Satchel':['Tunic-Bag','Coat-Bag','Tide_reverse-Bag','Trim-Bag'],
    'Scales':['Coat-Hip','Tunic-Hip','Strap-Hip'],
    'Arm':['Sleeve-Bag','Hand-Bag','Sleeve-Strap'],
    'Sling':['Coat-Strap'],
    'Proxy':['Lower-Coat','Lower-Tunic','Lower-Tide_reverse','Lower-Leg']}
categories['AllLayers']=sum(list(categories.values())[:7],[])
categories['Main']=['Tunic-Coat','Tunic-Leg','Coat-Leg','Tide_reverse-Tunic','Tide_reverse-Leg',
                    'Coat-Bag','Tide_reverse-Bag','Tunic-Bag','Coat-Boot','Tide_reverse-Boot']
def compare(new='R10',export=False):
    base=get('R9');trial=get(new)
    names=list(categories)
    rows=[];details={};raw={}
    for key,track in trial['clips'].items():
        idx=np.asarray(track['ids'])
        newcells=np.array(track['contacts']);oldcells=np.asarray(base['clips'][key]['contacts'])[idx]
        if export:assert idx.tolist()==base['clips'][key]['ids']
        matrix=[]
        for name,parts in categories.items():
            cols=[p for p in parts if p in trial['pairs'] and p in base['pairs'] and np.min(newcells[:,trial['pairs'].index(p)])>=0]
            matrix.append(np.stack([np.sum(cells[:,[data['pairs'].index(pair)for pair in cols]],axis=1)
                    for data,cells in [(base,oldcells),(trial,newcells)]],axis=1))
        matrix=np.stack(matrix,axis=1)
        details[key]=matrix
        for i,f in enumerate(idx):
            rows.append([key,int(f)]+matrix[i].ravel().tolist())
        raw[key]=np.stack((oldcells,newcells),axis=2)
    def stats(q):
        return dict(n=len(q),sums=q.sum(0).tolist(),hits=(q>0).sum(0).tolist(),worst=q.max(0).tolist(),peaks=q.argmax(0).tolist())
    report=dict(names=names,pairs=trial['pairs'],clips={key:stats(q) for key,q in details.items()},
                all=stats(np.concatenate(list(details.values()))),individual=stats(np.concatenate(list(raw.values()))))
    if export:
        with (r/(new+'-frames.csv')).open('w',newline='',encoding='utf-8-sig')as stream:
            sheet=csv.writer(stream);sheet.writerow(['clip','key']+[k+'_'+s for k in names for s in ('R9',new)])
            sheet.writerows(rows)
        (r/(new+'-comparison.json')).write_text(json.dumps(report,indent=1))
    return report
if __name__=='__main__':
    report=compare(sys.argv[1],'export' in sys.argv)
    for k,s in zip(report['names'],report['all']['sums']):print(k,s)
    for k,q in report['clips'].items():print(k,q['n'],q['sums'][-1],q['hits'][-1])
