from pathlib import Path
import bpy,sys
sys.path.insert(0,str(Path(__file__).parent))
from env import *
fbx=out/'FBX'
def export():
    ctl=next(o for o in bpy.context.scene.objects if 'FIT OPTIONS' in o.name)
    ctl['magazine']=1
    ctl.update_tag()
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action='DESELECT')
    for o in list(bpy.context.scene.objects):
        if o.type!='MESH' or not o.name.startswith('magazine | '):continue
        m=o.matrix_world.copy()
        o.animation_data_clear()
        o.modifiers.clear()
        o.parent=None
        o.matrix_world=m
        o.hide_render=o.hide_viewport=False
        o.hide_set(False)
        if 'ext_mag tube' in o.name:
            for ma in o.data.materials:ma.name='M_Ferro_Tube'
        # Merge only like-named UV layers. Planar-map the capped tube where the source has no UV area.
        mesh=o.data
        if not mesh.uv_layers:mesh.uv_layers.new()
        uv=mesh.uv_layers.active
        uv.name='UVMap'
        for f in mesh.polygons:
            loops=list(f.loop_indices)
            coords=[uv.data[k].uv.copy() for k in loops]
            area=sum(a.x*b.y-a.y*b.x for a,b in zip(coords,coords[1:]+coords[:1]))
            if abs(area)>1.e-11:continue
            axis=max(range(3),key=lambda k:abs(f.normal[k]))
            for k in loops:
                p=mesh.vertices[mesh.loops[k].vertex_index].co
                uv.data[k].uv=(.49+p[(axis+1)%3]*2,.49+p[(axis+2)%3]*2)
        mesh.update()
        o.select_set(True)
        bpy.context.view_layer.objects.active=o
    bpy.ops.object.join()
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.quads_convert_to_tris(quad_method='BEAUTY',ngon_method='BEAUTY')
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.export_scene.fbx(filepath=str(fbx/'SM_Ferro_ExtMag.fbx'),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',bake_anim=False,use_tspace=True)

def jacket():
    for o in bpy.context.scene.objects:
        if 'Extension • upper radius' not in o.name:continue
        # Re-profile the original eight rounded rings under the fixed collar.
        # Keep the current lower inset and sole UVs unchanged.
        for v in o.data.vertices:
            i=v.index//128
            if i>=8:continue
            v.co.z=-[105.42,105.56,105.79,106.03,106.38,106.91,107.68,108.68][i]*.001
            v.co.x*=[.912,.924,.94,.946,.954,.976,.991,1][i]
            v.co.y=.053+(v.co.y-.053)*[.95,.96,.97,.977,.987,1,1,1][i]
        o.data.update()
if __name__=='__main__':
    bpy.ops.wm.open_mainfile(filepath=str(out/'DE50_Ferro_Fit.blend'))
    bpy.context.preferences.filepaths.save_version=0
    jacket()
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'DE50_Ferro_Fit.blend'),compress=True)
    export()
