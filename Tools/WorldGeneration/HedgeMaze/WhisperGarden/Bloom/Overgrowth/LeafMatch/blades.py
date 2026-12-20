"""T5 R5. Preserve R4 geometry. Remap only blade loops to the wall atlas and its Organ convention."""
import bpy,json,sys,random,math
from pathlib import Path
from collections import defaultdict
from mathutils import Vector
out=Path(sys.argv[-1])
base=out.parent
bpy.ops.wm.open_mainfile(filepath=str(base/'WhisperGardenR4/WildCanes.blend'))
# A53 uses the original A49 sprays with extended range. Sample a paired hue
# and exposure from each actual donor leaf, excluding the tagged stem loops.
samples=defaultdict(list)
with bpy.data.libraries.load(str(base/'PlanA49/HM49_Gardens.blend'),link=False) as (lib,take):
    take.meshes=[m for m in lib.meshes if m.startswith('SM_HM_A49_Spray') and '_L' not in m]
traces=json.loads((base/'PlanA22/contours.json').read_text(encoding='utf8'))
w,h=traces['size']
blades=traces['leaves']
for mesh in take.meshes:
    atlas,organ=mesh.uv_layers[:2]
    for i in range(0,len(mesh.loops),3):
        hue,inv=organ.data[i].uv
        if hue>1:continue
        u,v=atlas.data[i].uv
        # One fan centre per source leaf. Use the actual source coordinates to find its contour.
        if i and abs(organ.data[i-1].uv.x-hue)<.00001:continue
        j=min(range(len(blades)),key=lambda j:(blades[j]['center'][0]-w*u)**2+(blades[j]['center'][1]-h*(1.-v))**2)
        samples[j].append((hue,1.-inv))
for mesh in take.meshes:bpy.data.meshes.remove(mesh)
pool=[(j,a,b) for j,group in samples.items() for a,b in group]
if not pool:raise RuntimeError('No hedge spray donor organs')
leafmat=bpy.data.materials.new('M_HM_A53_Spray')
def point(blade,across,along):
    edge=blade['edge']
    sy=edge[0][1];ty=edge[16][1]
    # Use interior scan lines so clipped corners of a broad ivy leaf cannot
    # bleed into the slender rose blade. Retain the midrib and taper.
    y=sy+(ty-sy)*(.047+.89*along)
    cuts=[]
    for i,(x0,y0) in enumerate(edge):
        x1,y1=edge[i-1]
        if min(y0,y1)<=y<max(y0,y1):
            cuts.append(x0+(x1-x0)*(y-y0)/(y1-y0))
    lo,hi=min(cuts),max(cuts)
    axis=max(lo+.22*(hi-lo),min(hi-.22*(hi-lo),edge[0][0]*(1.-along)+edge[16][0]*along))
    span=(axis-lo if across<0 else hi-axis)*(.10+.79*math.sin(along*math.pi)**.55)
    return (axis+span*across)/w,1-y/h
for ob in sorted(bpy.context.scene.objects,key=lambda o:o.name):
    if not ob.name.startswith('SM_WG3_Wild'):continue
    rng=random.Random(53090+int(ob.name[-2:]))
    me=ob.data
    ob.name=me.name=ob.name.replace('WG3_Wild','WG5_Wild')
    me.materials.append(leafmat)
    atlas,tone=me.uv_layers[:2]
    # Every R3 blade has a separate 3x9 curved grid sharing a constant tone.
    selected={}
    for f in me.polygons:
        if abs(tone.data[f.loop_start].uv.y)>.0001:continue
        f.material_index=1
        key=round(tone.data[f.loop_start].uv.x,8)
        if key not in selected:selected[key]=rng.choice(pool)
        j,hue,light=selected[key]
        for k in f.loop_indices:
            x,y=atlas.data[k].uv
            u=max(-1.,min(1.,(x-.25)/.245))
            v=max(0.,min(1.,(.995-y)/.49))
            atlas.data[k].uv=point(blades[j],u,v)
            # Same midrib-to-margin shading range as PlanA49/growth.py.
            openness=min(.985,max(.115,light+.12*(v-.45)-.052*abs(u)))
            tone.data[k].uv=(hue,1.-openness)
    me.update()
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active=ob
    # The .blend arranges the twelve variants for authoring. Export in root space.
    display=ob.location.copy()
    ob.location=(0.,0.,0.)
    bpy.context.view_layer.update()
    bpy.ops.export_scene.fbx(filepath=str(out/(ob.name+'.fbx')),use_selection=True,apply_scale_options='FBX_SCALE_UNITS',
                            mesh_smooth_type='FACE',use_triangles=True,bake_anim=False)
    ob.location=display
bpy.ops.wm.save_as_mainfile(filepath=str(out/'WallLeafMatch.blend'))
