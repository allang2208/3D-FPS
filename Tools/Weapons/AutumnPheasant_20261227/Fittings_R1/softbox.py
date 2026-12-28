import bpy
from pathlib import Path
from mathutils import Vector,Matrix
def light_case(sc,basis):
    if 'AP7 • Cool rim' not in sc.objects:
        for o in sc.objects:
            if o.type=='LIGHT':o.hide_render=True
        w=bpy.data.worlds.new('Print room • skylight');w.use_nodes=True;sc.world=w
        tex=w.node_tree.nodes.new('ShaderNodeTexEnvironment')
        tex.image=bpy.data.images.load(str(Path(bpy.utils.system_resource('DATAFILES',path='studiolights/world'))/'studio.exr'))
        tex.image.pack()
        bg=w.node_tree.nodes.get('Background')
        w.node_tree.links.new(tex.outputs[0],bg.inputs[0]);bg.inputs[1].default_value=.79
    def box(name,loc,pow,width,height,colour,goal=(.035,0,.04)):
        tag='AP7 • '+name
        o=sc.objects.get(tag)
        if not o:
            light=bpy.data.lights.new(tag,'AREA');o=bpy.data.objects.new(tag,light)
            sc.collection.objects.link(o);light.energy=pow;light.shape='RECTANGLE';light.size=width;light.size_y=height
            light.color=colour
        o.matrix_world=basis@Matrix.Translation(loc)@(Vector(goal)-Vector(loc)).to_track_quat('-Z','Y').to_matrix().to_4x4()
    box('Cool rim',(-.26,-.48,.24),9.,1.1,.2,(.74,.89,1.))
    box('Daylight',(.1,.42,.55),13.,1.35,.34,(1.,.94,.88))
    box('Belly',(-.1,.34,-.42),6.,.95,.19,(.75,.86,1.))
    box('Upper edge',(.56,.15,.22),7.5,.32,.4,(1.,.94,.84))
    box('Rim',(.1,-.06,-.48),3.5,.5,.06,(.98,.79,.65))
    box('Fore',(-.43,.1,.075),3.5,.32,.21,(.86,.94,1.))
    box('Side',(.28,-.44,.36),5.,.27,.3,(1,.97,.91))
    sc.view_settings.exposure=-.38
