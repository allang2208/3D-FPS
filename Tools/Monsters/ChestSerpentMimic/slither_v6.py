import sys,math,json
from pathlib import Path
from collections import defaultdict
import bpy,numpy as np
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).parent))
import export_chest_serpent_ue5_fbx as e
out=e.SRC_ROOT/'V6_20261219'
e.EXP_CHAR_DIR=out/'Exports/Character'
e.EXP_ANIM_DIR=out/'Exports/Animations'
for d in (e.EXP_CHAR_DIR,e.EXP_ANIM_DIR,out/'BlenderMaster'):
    d.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(e.SRC_ROOT/'V5_20261219/BlenderMaster'/e.MASTER_BLEND.name))
arm=bpy.data.objects['SK_ChestSerpentMimic_Armature']
obj=bpy.data.objects['SK_ChestSerpentMimic']
chain=[f'body_{i:02}' for i in range(1,15)]+[f'tail_{i:02}' for i in range(1,7)]
rings=defaultdict(dict)
uv=obj.data.uv_layers.active.data
for p in obj.data.polygons:
    if 'Scale' in obj.data.materials[p.material_index].name:
        for i in p.loop_indices:
            x,y=uv[i].uv
            rings[y][obj.data.loops[i].vertex_index]=x
rows=[rings[y] for y in sorted(rings)]
assert len(rows)==156
def bind():
    # Keep the crown and neck attachment. Blend to cubic B-spline weights at touchdown.
    names=['neck_02','neck_01']+chain
    for j,row in enumerate(rows):
        s=j/155
        if s<=.21:continue
        x=2+(s-.27)*20/.73-.5
        mix=e.smoothstep(.21,.305,s)
        weights=defaultdict(float)
        for k in range(math.floor(x)-1,math.floor(x)+3):
            d=abs(x-k)
            w=(4-6*d*d+3*d**3)/6 if d<1 else (2-d)**3/6
            weights[names[max(0,min(k,len(names)-1))]]+=w
        for vi in row:
            old=[(obj.vertex_groups[g.group],g.weight) for g in obj.data.vertices[vi].groups]
            merged={n:w*mix for n,w in weights.items()}
            for group,w in old:
                merged[group.name]=merged.get(group.name,0)+w*(1-mix)
                group.remove([vi])
            keep=sorted(merged.items(),key=lambda pair:-pair[1])[:4]
            total=sum(w for n,w in keep)
            for n,w in keep:
                if w>0:obj.vertex_groups[n].add([vi],w/total,'REPLACE')
def swim(a,u):
    e.reset_pose(a)
    bones=a.data.bones
    pts=[bones[chain[0]].head_local.copy()]
    arc=0
    for name in chain:
        b=bones[name]
        dz=b.tail_local.z-b.head_local.z
        length=math.sqrt(b.length**2-dz**2)
        arc+=length
        # Travelling wave with a fixed origin and a softer delayed tip.
        amp=(21+5*e.smoothstep(160,310,arc))*e.smoothstep(0,105,arc)
        phase=math.tau*(arc/345-u)
        x=amp*math.sin(phase)
        dy=math.sqrt(length**2-(x-pts[-1].x)**2)
        pts.append(Vector((x,pts[-1].y+dy,b.tail_local.z)))
    e.solve_chain_world_targets(a,chain,pts,[Vector((0,0,1))]*20)
    t=math.tau*u
    for i,angle in enumerate([-4,-3,3,4],1):
        e.set_local_euler(a,f'neck_{i:02}',(-1 if i==1 else 1 if i==2 else 0)*1.6*math.cos(t),0,angle*math.sin(t))
    e.set_local_euler(a,'chest_lid',-5.5-3*math.cos(t-.22),0,0)
    e.set_tongue_retract(a,.06,12*math.sin(t),15*math.cos(t))
def measure(fn):
    pairs=np.array([[min(row,key=lambda i:abs(row[i]-x)) for x in (.25,.75)] for row in rows[48:148]])
    xyz=np.empty(len(obj.data.vertices)*3,dtype='f')
    def width(mesh):
        mesh.vertices.foreach_get('co',xyz)
        a,b=xyz.reshape(-1,3)[pairs].transpose(1,0,2)
        return np.linalg.norm(a-b,axis=1)
    ref=width(obj.data)
    samples=[]
    for f in range(90):
        fn(arm,f/90)
        bpy.context.view_layer.update()
        ratio=width(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data)/ref
        samples.append([abs(arm.pose.bones[n].tail.x) for n in ('root','tail_06','chest_lower')]+[float(np.max(abs(ratio-1)))*100])
    return dict(zip(['root_x_cm','tail_x_cm','chest_x_cm','worst_width_change_pct'],np.max(samples,axis=0).round(3).tolist()))
e.convert_scene_to_ue_cm(arm,obj)
bpy.context.view_layer.update()
report={'old':measure(e.pose_slither)}
e.reset_pose(arm)
bind()
report['new']=measure(swim)
print(report,flush=True)
(out/'motion.json').write_text(json.dumps(report,indent=2))
e.reset_pose(arm)
bpy.context.view_layer.update()
e.export_lods(arm,obj)
e.bake_and_export_clip(arm,'A_ChestSerpent_Slither',1.5,swim,True)
bpy.context.scene.frame_set(0)
bpy.context.scene.frame_end=89
bpy.ops.wm.save_as_mainfile(filepath=str(out/'BlenderMaster/ChestSerpent_Slither_cm.blend'),relative_remap=True)
