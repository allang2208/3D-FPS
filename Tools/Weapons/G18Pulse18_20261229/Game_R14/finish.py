"""Triangulate bevel caps before MikkTSpace generation. Preserve source seams, UV islands and authored normals."""
import bpy,bmesh
from mathutils import Vector
def triangles(o):
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True)
    bpy.context.view_layer.objects.active=o
    m=o.modifiers.new('Tangent basis triangles','TRIANGULATE')
    m.keep_custom_normals=True
    bpy.ops.object.modifier_apply(modifier=m.name)
    mesh=o.data
    bm=bmesh.new();bm.from_mesh(mesh)
    degenerate=[f for f in bm.faces if f.calc_area()<1.e-14 or min(e.calc_length() for e in f.edges)<2.1e-7]
    if degenerate:
        bmesh.ops.delete(bm,geom=degenerate,context='FACES')
        bm.to_mesh(mesh)
    bm.free()
    uv=mesh.uv_layers.active.data
    # Keep the original texel under collapsed bevel UVs. Re-expand just those triangles.
    for f in mesh.polygons:
        i,j,k=f.loop_indices
        a,b,c=[uv[q].uv.copy() for q in (i,j,k)]
        if abs((b-a).cross(c-a))>2.e-10 and min((b-a).length,(c-a).length,(c-b).length)>1.e-6:continue
        center=(a+b+c)/3
        d=.000055
        for q,delta in zip((i,j,k),((-d,-d),(d,0),(0,d))):
            uv[q].uv=center+Vector(delta)
    mesh.update()
    mesh.calc_tangents(uvmap=mesh.uv_layers.active.name)
