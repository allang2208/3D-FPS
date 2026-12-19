"""Read the saved artwork and collect mesh, shader and UV evidence."""
from pathlib import Path
import bpy,bmesh,numpy as np,json,sys,runpy
own=Path(__file__).resolve()
out=own.parents[2]/'Work'/own.parent.name
master=out/'Art/DE50X_V2.blend'
bpy.ops.wm.open_mainfile(filepath=str(master))
s=bpy.context.scene
uv=np.load(out/'uv.npy').astype('f')
names=np.load(out/'geometry.npz')['labels']
assert set(names)==set(o.name for o in s.objects if o.type=='MESH')
n=0;ng=0;parts=[];materials=set()
for name in names:
    o=s.objects[str(name)];me=o.data
    t=bmesh.new();t.from_mesh(me)
    assert all(e.is_manifold for e in t.edges)
    assert t.calc_volume(signed=True)>0 and all(f.calc_area()>1.e-14 for f in t.faces)
    t.free()
    assert len(me.materials)==1
    mat=me.materials[0]
    materials.add(mat.name)
    assert mat.node_tree.nodes.get('Principled BSDF') is not None
    me.calc_loop_triangles()
    k=len(me.loop_triangles)
    assert len(me.polygons)==k
    uvbuf=np.empty(k*6,'f')
    me.uv_layers['UV_Art'].data.foreach_get('uv',uvbuf)
    assert np.array_equal(uvbuf.reshape((-1,3,2)),uv[n:n+k])
    me.calc_tangents(uvmap='UV_Art')
    ng+=sum(l.tangent.length<.5 for l in me.loops)
    me.free_tangents();n+=k
    parts.append({'part':str(name),'triangles':k,'material':mat.name})
assert n<=100000 and not ng
images={im.name:list(im.size) for im in bpy.data.images if im.packed_file}
assert len(images)==7 and all(a==[4096,4096] for k,a in images.items() if k!='studio.exr')
report={'blender':bpy.app.version_string,'file':master.name,'objects':len(parts),'triangles':n,'zero_tangent':ng,'sealed_objects':len(parts),'packed_images':images,'materials':sorted(materials),'atlases':json.loads((out/'UV.json').read_text()),'topology_and_UV_readback':True,'parts':parts}
print('Readback',n,'triangles',len(parts),'objects',len(images),'images')
(out/'Review'/'Readback.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
