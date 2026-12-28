"""Use in Blender's text editor after loading the prop. This file does not run on open.
mount('m870') / mount('super90') / mount('studio')
transfer(part_matrices) accepts pose-relative matrices in the source tag_sling space.
"""
import bpy,json
from mathutils import Matrix,Vector
def prop():
    return bpy.data.objects['AP • Motion rig']
def mount(profile='studio'):
    rig=prop()
    data=json.loads(rig['registration'])
    old=rig.constraints.get('AP / Host motion')
    if old:rig.constraints.remove(old)
    if profile=='studio':
        rig.matrix_world=Matrix.Identity(4)
    else:
        rig.matrix_world=Matrix(data[profile]['art_to_manny_blender'])
    bpy.context.view_layer.update()
def attach(host,profile):
    """Bind this rig to a live project armature, preserving socket offsets and weapon-specific animation."""
    mount(profile)
    rig=prop()
    root=host.data.bones['WPN_root']
    use=rig.constraints.new('CHILD_OF')
    use.name='AP / Host motion'
    use.target=host
    use.subtarget=root.name
    use.inverse_matrix=root.matrix_local.inverted()
    bpy.context.view_layer.update()
    return rig
def transfer(part_matrices,source='MW22'):
    """Rigid source deltas, i.e. M_pose @ inverse(M_bind), measured relative to tag_sling.
    Apply to the mechanical joints in parent-first order. No hand or camera channels.
    For MW19 keep the new hinge and parent the two extractors to its opening arc.
    """
    rig=prop()
    rotation=Matrix.Diagonal(Vector((-1.,-1.,1.)))
    centre=Vector((4.95557833,.00006915,-2.79199955))
    lib=rig.pose.bones
    for k in ('j_barrel','j_trigger','j_safety','j_breakaction','j_ejectortop','j_ejectorbottom'):
        if k not in part_matrices:continue
        m=Matrix(part_matrices[k])
        dest=rotation@m.to_3x3()@rotation
        base=lib[k].bone.matrix_local
        delta=dest.to_4x4()
        delta.translation=rotation@(m@centre-centre)/45.757157325744636
        if source=='MW19':
            anchor=base.translation
            if k.startswith('j_ejector'):
                parent=lib['j_barrel']
                shift=(parent.matrix@parent.bone.matrix_local.inverted())
                guide=Matrix(part_matrices['j_barrel']).inverted()@m
                origin=Vector((-.397,-.373,-.224)) if k.endswith('top') else Vector((-.357,.429,-.308))
                delta.translation=shift@(anchor+rotation@(guide@origin-origin)/45.757157325744636)-dest@anchor
            else:delta.translation=anchor-dest@anchor
        lib[k].matrix=delta@base
        bpy.context.view_layer.update()
