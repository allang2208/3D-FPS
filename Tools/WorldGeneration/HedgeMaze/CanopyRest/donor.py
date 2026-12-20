import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from studio import *
reset()
# The matched T5 foliage carries the A49 colour, light and texture coordinates on each blade.
rng=random.Random(80813)
with bpy.data.libraries.load(str(src.parent/'WhisperGardenR5/WallLeafMatch.blend'),link=False) as (library,take):
    take.meshes=[k for k in library.meshes if k.startswith('SM_WG5_Wild') and '_L' not in k]
samples=[]
for me in take.meshes:
    atlas,organ=me.uv_layers[:2]
    for f in me.polygons:
        if f.material_index!=1:continue
        k=f.loop_start
        samples.append((*atlas.data[k].uv,organ.data[k].uv.x,1-organ.data[k].uv.y))
print('MATCH',len(samples),[m.name for m in take.meshes][:2])
np.save(work/'T5.npy',np.array(samples))
def islands(m):
    par=list(range(len(m.vertices)))
    def find(i):
        while i!=par[i]:
            par[i]=par[par[i]];i=par[i]
        return i
    for e in m.edges:
        a,b=e.vertices;par[find(a)]=find(b)
    return [find(i) for i in range(len(par))]
for f in sorted((src/'Oak').glob('*.fbx')):
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.import_scene.fbx(filepath=str(f),use_custom_normals=True)
    o=next(t for t in bpy.context.selected_objects if t.type=='MESH')
    me=o.data
    ids=np.array(islands(me))
    x=np.array([o.matrix_world @ v.co for v in me.vertices])
    tri=np.array([a.vertices[:] for a in me.loop_triangles])
    uv=np.array([[me.uv_layers[0].data[k].uv[:] for k in a.loops] for a in me.loop_triangles])
    mat=np.array([a.material_index for a in me.loop_triangles])
    np.savez(work/(f.stem+'.npz'),p=x,ids=ids,t=tri,mat=mat,uv=uv)
    print(f.stem, np.round(x.min(0),3),np.round(x.max(0),3),np.round(uv[mat==0].min((0,1)),3),np.round(uv[mat==0].max((0,1)),3),'islands',len(set(ids)),flush=True)
