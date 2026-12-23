"""Keep the production axe as its own rigid, re-usable mesh with origin at the grasp."""
import bpy,numpy as np
from mathutils import Matrix
def attach(root,rig,body):
    base=root/'Master'
    raw=np.load(base/'axe.npz')
    R=np.load(base/'rest.npy')
    verts=raw['v']@R.T;faces=raw['t']
    mesh=bpy.data.meshes.new('DoubleAxe')
    mesh.from_pydata(verts.tolist(),[],faces.tolist())
    mesh.update()
    mesh.polygons.foreach_set('use_smooth',np.ones(len(mesh.polygons),bool))
    mesh.uv_layers.new(name='UVMap').data.foreach_set('uv',raw['uv'][faces].ravel())
    mesh.normals_split_custom_set((raw['n']@R.T)[faces].reshape(-1,3).tolist())
    axe=bpy.data.objects.new('SM_LB_DoubleAxe',mesh)
    bpy.context.scene.collection.objects.link(axe)
    mat=body.data.materials[0].copy();mat.name='M_LB_DoubleAxe'
    for node in mat.node_tree.nodes:
        if node.type=='TEX_IMAGE':
            key=node.image.name.split('_')[-1].split('.')[0]
            if key=='ORM':key='MR'
            node.image=bpy.data.images.load(str(root/'Maps'/('T_Axe_'+key+'.png')))
            if key!='BC':node.image.colorspace_settings.name='Non-Color'
    mesh.materials.append(mat)
    bpy.ops.object.select_all(action='DESELECT')
    axe.select_set(True);bpy.context.view_layer.objects.active=axe
    bpy.ops.export_scene.fbx(filepath=str(root/'Export/SM_LB_DoubleAxe.fbx'),use_selection=True,object_types={'MESH'},
        apply_unit_scale=True,apply_scale_options='FBX_SCALE_NONE',use_mesh_modifiers=False,bake_anim=False,
        axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',path_mode='STRIP')
    axe.parent=rig;axe.parent_type='BONE';axe.parent_bone='grip_r'
    joint=rig.data.bones['grip_r']
    axe.matrix_parent_inverse=Matrix.Translation((0,-joint.length,0))@joint.matrix_local.to_3x3().inverted().to_4x4()
    axe.matrix_basis=Matrix.Identity(4)
    bpy.context.view_layer.objects.active=rig;rig.select_set(True)
