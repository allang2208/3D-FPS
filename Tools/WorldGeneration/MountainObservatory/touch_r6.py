"""Measure seam stretch, sleeve penetration and bone alignment from evaluated rig poses."""
from pathlib import Path
import json,sys,bpy,numpy as np
from mathutils.bvhtree import BVHTree
R=Path("F:/FPSGAMEData/ArtReviews/MountainObservatory/ResearchR6_20261219")
M=Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory/Motion")
targets={**{n:M/('R5' if n in ('Rise','Descent') else 'R4')/(n+'.blend') for n in ('Rise','Descent','SitDown','StandUp','SeatedWork','PonderChin','ObserveSky','StandingIdle','Walk','LogReadings','StudyNotes')},**{f.stem.split('Asst')[1].replace('R3_',''):f for f in (M/'R3/Masters').glob('A_Obs_Asst*.blend')}}
def inspect(name,src,prefix,allframes):
    bpy.ops.wm.open_mainfile(filepath=str(src))
    sc=bpy.context.scene
    rig=next(o for o in sc.objects if o.type=='ARMATURE')
    m=next(o for o in sc.objects if o.type=='MESH' and o.name.startswith('SK_'))
    a=m.data;gr=[g.name for g in m.vertex_groups]
    p=np.array([v.co[:] for v in a.vertices])
    z=p[:,2];w=np.zeros((len(p),len(gr)),dtype=np.float32)
    for v in a.vertices:
        for g in v.groups:w[v.index,g.group]=g.weight
    def wt(*keys):return w[:,[i for i,g in enumerate(gr) if g.startswith(keys)]].sum(1)
    arms=wt("upperarm","lowerarm","hand")
    hands=wt("lowerarm","hand")
    tri=np.array([t.vertices[:] for t in a.loop_triangles])
    def part(mask):
        faces=tri[np.all(mask[tri],axis=1)]
        ids,rev=np.unique(faces.ravel(),return_inverse=True)
        return ids,rev.reshape((-1,3)).tolist()
    doc='Male' not in name and 'Female' not in name
    sleeve=part((arms>.58)&(z<(117 if doc else 129)))
    trunk=part((arms<.14)&(z>42)&(z<(153 if doc else 145)))
    e=np.array([t.vertices[:] for t in a.edges])
    def length(v):return np.linalg.norm(v[e[:,0]]-v[e[:,1]],axis=1)
    e=e[length(p)>.2]
    length0=length(p)
    zone=np.mean(p[e],axis=1)
    leg=(zone[:,2]<77)&(np.max(arms[e],axis=1)<.2)
    sleeveedge=(np.max(arms[e],axis=1)>.25)&(zone[:,2]>77)
    verts=np.empty(p.size,dtype=np.float32)
    def pos(b):return np.array(rig.pose.bones[b].head)
    report=[]
    for f in range(1,sc.frame_end+1,1 if allframes else max(1,sc.frame_end//50)):
        sc.frame_set(f)
        body=m.evaluated_get(bpy.context.evaluated_depsgraph_get())
        body.data.vertices.foreach_get('co',verts)
        v=verts.reshape(-1,3)
        def tree(sub):return BVHTree.FromPolygons(v[sub[0]].tolist(),sub[1],all_triangles=True)
        overlaps=tree(sleeve).overlap(tree(trunk))
        if overlaps:
            for side in [1,-1]:
                faces=np.array([sleeve[0][sleeve[1][i][0]] for i,k in overlaps if p[sleeve[0][sleeve[1][i][0]],0]*side>0],int)
                if len(faces):
                    body=np.array([trunk[0][trunk[1][k][0]] for i,k in overlaps if p[sleeve[0][sleeve[1][i][0]],0]*side>0],int)
                    print('TOUCH',name,f,side,len(faces),'rest',np.mean(p[faces],axis=0).round(1),np.mean(p[body],axis=0).round(1),'hit',np.mean(v[faces],axis=0).round(1),flush=True)
        stretch=length(v)/length0
        worst=np.argmax(stretch*leg)
        names=['pelvis','thigh_l','calf_l','foot_l','thigh_r','calf_r','foot_r','upperarm_l','lowerarm_l','hand_l','upperarm_r','lowerarm_r','hand_r']
        both=sum(1 for i,k in overlaps if p[sleeve[0][sleeve[1][i][0]],0]>0)
        report.append(dict(f=f,left=both,right=len(overlaps)-both,legs=round(float(stretch[worst]),3),area=zone[worst].round(2).tolist(),arm=round(float(stretch[sleeveedge].max()),3),legs99=round(float(np.percentile(stretch[leg],99)),3),joints={n:pos(n).round(3).tolist() for n in names}))
    (R/("touch_"+name+'.json')).write_text(json.dumps(report))
    print("FIT",name,len(report),[max(t[k] for t in report) for k in ['left','right','arm','legs','legs99']],max(report,key=lambda t:t['legs'])['area'],flush=True)
if __name__=="__main__":
    args=sys.argv[sys.argv.index('--')+1:]
    for name,source in targets.items():
        if not ('all' in args or name in args or ('assistants' in args and '_' in name)):continue
        inspect(name,source if 'original' in args else M/'R6'/(name+'.blend'),'old_' if 'original' in args else 'new_', 'full' in args)
