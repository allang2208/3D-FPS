"""Compare actual post-reduction triangles; retain both hero and far geometry of staged pickups."""
from pathlib import Path
import sys,struct,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from author import *
sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem)or u.new_object(u.StaticMeshEditorSubsystem)
def measure(obj):
    path=work/'prop_probe.bin'
    if not u.GuardPoseLibrary.dump_wear(obj,str(path)):raise ValueError('static probe')
    with path.open('rb')as file:
        def take(fmt):return struct.unpack('<'+fmt,file.read(struct.calcsize('<'+fmt)))
        magic,bones,count=take('iii');assert bones==0 and count==3
        report=[]
        for i in range(count):
            size,nf,uv,nv,ni,ns=take('f5i')
            file.seek(ns*24,1)
            verts=list(struct.iter_unpack('<fff20x',file.read(nv*32)))
            bad=0
            for a,b,c in struct.iter_unpack('<iii',file.read(ni*4)):
                x,y,z=verts[a];du,v,w=verts[b];p,q,r=verts[c]
                du-=x;v-=y;w-=z;p-=x;q-=y;r-=z
                if (v*r-w*q)**2+(w*p-du*r)**2+(du*q-v*p)**2<1.0e-14:bad+=1
            file.seek(take('i')[0]*12,1)
            report.append([nf,bad])
    return report
def main():
    for k,v in read(batch/'PiecesR6/saved.json').items():
        if v.get('change')!='display':continue
        helmet='SM_AT_Helmet_Pickup' in v['source']
        if not helmet and 'SM_ST6_Pants_Pickup' not in v['source']:continue
        name='SM_HemEdge_'+key(k)[:14];folder=dest+'/Drop'
        if completed(folder+'/'+name,v['sha256']):continue
        if sha(disk(k))!=v['sha256']:raise RuntimeError('modified source')
        donor=load(k)
        obj=A.duplicate_asset(name,folder,donor)
        trials=[]
        for mid in ((.19,.15,.12,.1,.205,.175)if helmet else (.28,.23,.175,.159,.325,.20)):
            ratios=(1.,mid,.09 if helmet else .155)
            options=u.StaticMeshReductionOptions()
            options.auto_compute_lod_screen_size=False
            options.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=x,screen_size=y)for x,y in zip(ratios,[1.,.32,.115])]
            if sub.set_lods(obj,options)!=3:raise ValueError(k)
            result=measure(obj)
            trials.append([mid,result])
            u.log('WARD_TRIAL '+name+' '+str(trials[-1]))
            if sum(n for _,n in result)==0 and result[0][0]>result[1][0]>result[2][0]:
                persist(obj,v['sha256'],source=v['path'],original=v['source'],reason=['display_edge'],change='display',routes=v['routes'],trials=trials)
                break
        save(root/(name+'.json'),trials)
    save(root/'complete.json',dict(adopted=len(saved)))
main()
