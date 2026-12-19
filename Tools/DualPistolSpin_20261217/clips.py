"""Export each actual two-hand preview beat on the project F clock; contact stays on the attacking side."""
from rig import *
folder=studio/'QuickCombat';folder.mkdir(exist_ok=True)
data=[]
for c in json.loads((studio/'Timeline.json').read_text(encoding='utf8'))[:2]:
    for t,side,k,*_ in c['events']:
        if k!='strike':continue
        idx='rl'.index(side);source=studio/c['name']
        spin=next(r for r in c['tracks'][idx]['spins'] if r['strike']==t)
        name=('N9' if spin['model']=='N' else 'DE50')+'_'+side+('_empty' if spin['dry'] else '')+'_quickcombat'
        cut=slice(t,t+49)
        np.savez_compressed(folder/(name+'.npz'),r=np.load(source/'r_local.npy')[cut],l=np.load(source/'l_local.npy')[cut],camera=np.load(source/'Camera.npy')[cut],r_names=weapon(c['guns'][0]).names,l_names=weapon(c['guns'][1]).names,rate=60,contact=spin['contact'])
        data.append(dict(file=name+'.npz',right=c['guns'][0],left=c['guns'][1],side=side,empty=spin['dry'],source=c['name'],start=t,end=t+48,turn=spin))
(folder/'Beats.json').write_text(json.dumps(data,indent=2),encoding='utf8')
print('Exported',len(data),'mixed-pair beats')
