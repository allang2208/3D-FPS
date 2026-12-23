"""Export display body and a separate single-surface simulation donor on the same armature."""
import bpy,numpy as np
def export(root,arm,body,fbx):
    panels=np.load(root/'Master/panels.npz')
    slot=body.data.materials[0].copy();slot.name='M_LB_LooseHem'
    body.data.materials.append(slot)
    for j in np.flatnonzero(panels['sections']):body.data.polygons[j].material_index=1
    fbx('SK_LB_Draped',True)
    body.select_set(False);body.hide_set(True)
    data=bpy.data.meshes.new('HemSim')
    data.from_pydata(panels['points'].tolist(),[],panels['T'].tolist());data.update()
    data.uv_layers.new(name='UVMap').data.foreach_set('uv',panels['uv'][panels['T']].astype('f').ravel())
    data.polygons.foreach_set('use_smooth',np.ones(len(data.polygons),bool))
    data.materials.append(bpy.data.materials.new('M_LB_HemProxy'))
    proxy=bpy.data.objects.new('HemProxy',data);bpy.context.scene.collection.objects.link(proxy)
    proxy.parent=arm
    proxy.modifiers.new('Skin','ARMATURE').object=arm
    for i,group in enumerate(body.vertex_groups):
        vg=proxy.vertex_groups.new(name=group.name)
        for j in np.flatnonzero(panels['W'][:,i]):vg.add([int(j)],float(panels['W'][j,i]),'REPLACE')
    proxy.select_set(True);arm.select_set(True)
    fbx('SK_LB_HemSource',False,True)
    bpy.data.objects.remove(proxy,do_unlink=True)
    body.hide_set(False)
