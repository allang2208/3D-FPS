"""One post-skin unilateral contact surface. The 480 Hz joint chains remain in FBX."""
import bpy
def install():
    nt=bpy.data.node_groups.new('DN7 | pool contact and wet folds','GeometryNodeTree')
    for kind in ('INPUT','OUTPUT'):
        nt.interface.new_socket(name='Geometry',in_out=kind,socket_type='NodeSocketGeometry')
    def node(kind,x,y):
        n=nt.nodes.new(kind);n.location=(x,y);return n
    wire=nt.links.new
    src=node('NodeGroupInput',-2130,372)
    out=node('NodeGroupOutput',1760,360)
    edit=node('GeometryNodeSetPosition',1510,350)
    wire(src.outputs[0],edit.inputs['Geometry']);wire(edit.outputs[0],out.inputs[0])
    p=node('GeometryNodeInputPosition',-2150,50)
    split=node('ShaderNodeSeparateXYZ',-1950,60)
    wire(p.outputs[0],split.inputs[0]);x,y,z=split.outputs
    def fn(key,u,v,col,row):
        n=node('ShaderNodeMath',-1740+col*199,-row*205);n.operation=key
        for j,a in enumerate((u,v)):
            if isinstance(a,float):n.inputs[j].default_value=a
            elif a is not None:wire(a,n.inputs[j])
        return n.outputs[0]
    # Introduce compression folds where the resting surface would pass through the pool.
    depth=fn('MAXIMUM',fn('SUBTRACT',.034,z,0,0),0.,1,0)
    weight=fn('MINIMUM',fn('MULTIPLY',depth,18.,2,0),1.,3,0)
    ridge=fn('SINE',fn('ADD',fn('MULTIPLY',x,41.,0,2),fn('MULTIPLY',y,31.,0,3),1,2),None,2,2)
    wave=fn('SINE',fn('ADD',fn('MULTIPLY',z,47.,0,5),fn('MULTIPLY',y,55.,0,6),1,5),None,2,5)
    spread=fn('MULTIPLY',depth,.45,4,0)
    slip=fn('MULTIPLY',ridge,spread,5,1)
    slide=fn('MULTIPLY',wave,spread,5,4)
    wrinkles=fn('MULTIPLY',fn('ADD',wave,ridge,4,6),.0065,5,6)
    base=fn('ADD',.029,fn('MULTIPLY',weight,wrinkles,6,5),7,4)
    h=fn('MAXIMUM',fn('SUBTRACT',base,z,8,1),0.,9,1)
    correct=node('ShaderNodeCombineXYZ',425,90)
    for i,q in enumerate((slip,slide,h)):wire(q,correct.inputs[i])
    wire(correct.outputs[0],edit.inputs['Offset'])
    for group in ['02 | Habit - double hems','03 | Iris, cord, bronze and frayed edges']:
        for ob in bpy.data.collections[group].objects:
            if ob.name in ('Gown','Surcoat','SleeveL','SleeveR','Veil','Cape') or ob.name.startswith(('Orphrey','Turned edge','Edge |')):
                ob.modifiers.new('Wet hem | display surface','NODES').node_group=nt
