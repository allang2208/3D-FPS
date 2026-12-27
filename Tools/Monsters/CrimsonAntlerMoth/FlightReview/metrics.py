from motion import *
import hashlib
batch.mkdir(parents=True,exist_ok=True)
def accuracy():
    installed=json.loads((batch.parent/'installed.json').read_bytes())
    assert all(data['sha256'][k]==installed['AS_CrimsonAntlerMoth_'+k]['sha256'] for k in ue)
    return {k:float(np.max(np.linalg.norm(pos(ue[k],'thorax')-pos(author[k],'thorax'),axis=1))) for k in ue}
def measurements():
    report={'chest_import_error_cm':accuracy(),'rate':60,'floor_local_cm':-58.3}
    for name in ['Knockdown','Death','DownedLoop','KnockdownRecover']:
        part=report[name]={}
        moves=ue[name]
        tr=pos(moves,'thorax')
        part['span_cm']=np.ptp(tr,axis=0).round(3).tolist()
        part['v3_span_cm']=np.ptp(pos(old[name],'thorax'),axis=0).round(3).tolist()
        core=np.isin(geom['groups'],[bones.index(i) for i in ('thorax','head','abdomen_01','abdomen_02','abdomen_03')])
        indices=[np.flatnonzero(np.isin(geom['groups'],[j for j,b in enumerate(bones) if b.startswith('wing_'+side)])) for side in 'lr']
        support=[];movement=[];last=None
        extrema=[]
        for i,m in enumerate(moves):
            x=skin(m)
            support.append([float(np.min(x[q,2])+58.3) for q in [slice(None),core,*indices]])
            if last is not None:
                dx=x-last
                movement.append([float(np.linalg.norm(dx.mean(0))),float(np.sqrt(np.sum(dx.var(0)))),float(np.linalg.norm(dx,axis=1).max())])
            last=x
            extrema.append([x.min(0).tolist(),x.max(0).tolist()])
        support=np.array(support);movement=np.array(movement)
        part.update(clearance_cm=support.round(3).tolist(),extent_cm=extrema,motion_cm=movement.round(3).tolist())
        print(name,part['span_cm'],'min, max, core min',np.round([support[:,0].min(),support[:,0].max(),support[:,1].min()],3),'peak step',movement[:,2].argmax()+1,round(movement[:,2].max(),1))
        if name in ['Knockdown','Death']:
            hit=29 if name=='Knockdown' else 36
            print('contacts',[(i,row.round(1).tolist()) for i,row in enumerate(support) if i in [hit-3,hit,hit+4,hit+12,hit+24,len(moves)-1]])
            print('after touchdown chest drift cm',np.round((tr[hit:]-tr[hit])[[0,5,10,20,-1]],1).tolist())
            print('max motion due to translation',np.round(np.max(movement[:hit,0]/(movement[:hit,1]+.0001)),2),'motion near extreme',np.argmax(movement[:,0]))
        if name=='DownedLoop':
            print('hold displacements',[round(float(np.ptp(skin(moves[i],indices[0])[:,2])),1)for i in [0,14]])
    seams={}
    for a,b in [('Knockdown','DownedLoop'),('DownedLoop','DownedLoop'),('DownedLoop','KnockdownRecover')]:
        seams[a+'->'+b]=float(np.max(np.linalg.norm(skin(ue[a][-1])-skin(ue[b][0]),axis=1)))
    print('seams cm',seams)
    report['max_seam_distance_cm']=seams
    for n in ('fall','death','finish'):
        poses,labels=edit(ue,n)
        track=pos(poses,'thorax')
        cut=np.array([i for i in range(1,len(labels)) if labels[i][0]!=labels[i-1][0]])
        print(n,'cuts',cut)
        for i in cut:
            print(i,labels[i][0],'step positions',np.round(np.linalg.norm(np.diff(track[i-2:i+11],axis=0),axis=1),2))
        if n=='fall':
            print('downed actual end posture difference',np.linalg.norm(skin(ue['DownedLoop'][12])-skin(ue['KnockdownRecover'][0]),axis=1).max())
    (batch/'motion.json').write_text(json.dumps(report,indent=1))
if __name__=='__main__':measurements()
