from pathlib import Path
import bpy,sys,json,numpy as np
from mathutils.bvhtree import BVHTree
job=Path(__file__).resolve().parents[2]/'Work'/Path(__file__).resolve().parent.name
old=job.parent/'G18X13_20261218'
names=np.load(old/'rig.npz')['names'].tolist()
bpy.ops.wm.open_mainfile(filepath=str(job/'G18_V9_R2_Single.blend'),load_ui=False)
sc=bpy.context.scene;rig=next(o for o in sc.objects if o.type=='ARMATURE')
arm=bpy.data.objects['G18_V9'];geo=np.load(job/'geometry2.npz');wt=geo['G18_V9_wt'];dom=wt.argmax(1)
bones=[rig.pose.bones[n] for n in names]
parts=[bpy.data.objects[n]for n in ['G18_G18','G18_G18_mag','G18_Reserve']]
def faces(ob):
    ob.data.calc_loop_triangles();return np.array([tuple(t.vertices) for t in ob.data.loop_triangles])
tri=faces(arm);weapon=[faces(o).tolist() for o in parts]
labels=np.array([names[j] for j in dom])[tri[:,0]]
groups={}
for s in 'lr':
    groups[s]=tri[np.char.endswith(labels,'_'+s)].tolist()
    for k in ['thumb','index','middle','ring','pinky']:
        groups[k+s]=tri[np.char.startswith(labels,k)&np.char.endswith(labels,'_'+s)].tolist()
def xyz(ob,dg):
    mesh=ob.evaluated_get(dg).data
    points=np.empty(len(mesh.vertices)*3,'f');mesh.vertices.foreach_get('co',points)
    return points.reshape(-1,3)*100
def box(v,f):return BVHTree.FromPolygons(v,f,all_triangles=True,epsilon=0.)
def report(dg):
    v=xyz(arm,dg)
    sets=[box(xyz(o,dg),f)for o,f in zip(parts,weapon)]
    trees={n:box(v,groups[n])for n in ['l','r']}
    row={'cross':len(trees['l'].overlap(trees['r']))}
    for s in 'lr':
        for k in ['thumb','index','middle','ring','pinky']:
            tree=box(v,groups[k+s])
            row[k+s]=[len(tree.overlap(p))for p in sets]
    return row
records={}
for key in ['reload','reload_empty','inspect','reload_xmaglrg','reload_empty_drum']:
    a=bpy.data.actions['A_G18_'+key];rig.animation_data.action=a;rig.animation_data.action_slot=a.slots[0]
    sc.frame_end=int(a.frame_range[1])
    hz=120 if key in ('reload','reload_empty') else 60
    data=[];counts={}
    for i in range(round(sc.frame_end*hz/60)+1):
        frame=i*60/hz
        sc.frame_set(int(frame),subframe=frame-int(frame))
        pose=np.array([b.matrix for b in bones]);pose[:,:3,3]*=100
        data.append(pose)
        if hz==120 and (frame in [0,17.5,25,34.5,40,44,48,51.5,56,61.5,65,70,74,76.5,78,82,86,91,94,99.5,105,120]):
            counts[str(frame)]=report(bpy.context.evaluated_depsgraph_get())
    np.savez(job/(key+'_read.npz'),p=np.array(data),fps=hz)
    records[key]=counts
    print('Read',key,len(data),flush=True)
(job/'surfaces.json').write_text(json.dumps(records))
