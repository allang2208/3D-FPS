"""Optional Blender look controls. Zero is always the baked reference, identical maps to FBX/GLB."""
def patina_group(is_metal):
    name='HC_R2 · 铜锈与旧金' if is_metal else 'HC_R2 · 苔色与石灰岩'
    group=bpy.data.node_groups.get(name)
    if group:return group
    group=bpy.data.node_groups.new(name,'ShaderNodeTree')
    def sock(name,typ,direction):
        return group.interface.new_socket(name=name,in_out=direction,socket_type=typ)
    sock('底色','NodeSocketColor','INPUT')
    sock('粗糙','NodeSocketFloat','INPUT')
    sock('遮罩 RGB','NodeSocketColor','INPUT')
    names=['铜绿' if is_metal else '苔色','潮湿','露铜' if is_metal else '磨白']
    for key in names:
        a=sock(key,'NodeSocketFloat','INPUT')
        a.min_value=-1.;a.max_value=1.;a.default_value=0.
    sock('底色','NodeSocketColor','OUTPUT')
    sock('粗糙','NodeSocketFloat','OUTPUT')
    nodes=group.nodes;wire=group.links.new
    def new(typ,x,y,op=None):
        a=nodes.new(typ);a.location=(x,y)
        if op is not None:a.operation=op
        return a
    source=new('NodeGroupInput',-1200,120);sink=new('NodeGroupOutput',1050,120)
    channel=new('ShaderNodeSeparateColor',-915,-90)
    wire(source.outputs[2],channel.inputs[0])
    color=source.outputs[0];rough=source.outputs[1]
    deltas=[(-.19,.54,.16) if is_metal else (-.066,.39,-.097),
            (-.245,-.213,-.173),(.35,.26,.12) if is_metal else (.28,.255,.21)]
    for j in range(3):
        q=new('ShaderNodeMath',-660,-110-j*220,'MULTIPLY')
        q.label=names[j]
        wire(source.outputs[j+3],q.inputs[0]);wire(channel.outputs[j],q.inputs[1])
        m=new('ShaderNodeVectorMath',-395,-120-j*235,'SCALE')
        m.inputs[0].default_value=deltas[j];wire(q.outputs[0],m.inputs['Scale'])
        scale=new('ShaderNodeVectorMath',-132,-120-j*235,'ADD')
        scale.inputs[1].default_value=(1.,1.,1.);wire(m.outputs[0],scale.inputs[0])
        mult=new('ShaderNodeVectorMath',134+j*238,285,'MULTIPLY')
        wire(color,mult.inputs[0]);wire(scale.outputs[0],mult.inputs[1]);color=mult.outputs[0]
        add=new('ShaderNodeMath',134+j*238,-130-j*105,'MULTIPLY_ADD')
        wire(q.outputs[0],add.inputs[0]);add.inputs[1].default_value=[.09,-.205,-.085][j]
        wire(rough,add.inputs[2]);rough=add.outputs[0]
    cl=new('ShaderNodeClamp',820,-230);cl.inputs['Min'].default_value=.125;cl.inputs['Max'].default_value=.98
    wire(rough,cl.inputs[0]);wire(color,sink.inputs[0]);wire(cl.outputs[0],sink.inputs[1])
    return group
