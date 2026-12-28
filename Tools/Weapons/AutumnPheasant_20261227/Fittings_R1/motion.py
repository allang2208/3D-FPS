import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pieces import *
from softbox import light_case
from stage import stage,place,expose
def bind(sc,groups):
    arm=sc.objects['AP • Motion rig']
    b=arm.data.bones[ROOT]
    # Inherit the same animated bone as the rib, never the receiver.
    for k,obs in groups.items():
        pivot=bpy.data.objects.new('AP7 | '+k+' • pivot',None)
        obs[0].users_collection[0].objects.link(pivot)
        pivot.empty_display_size=.005;pivot.parent=arm;pivot.parent_type='BONE';pivot.parent_bone=ROOT
        pivot.matrix_parent_inverse=Matrix.Translation((0,-b.length,0))@b.matrix_local.inverted()
        pivot.matrix_basis=Matrix.Identity(4)
        for o in obs:
            L=o.matrix_basis.copy();o.parent=pivot;o.matrix_parent_inverse=Matrix.Identity(4);o.matrix_basis=L
        pivot.hide_set(True)
    bpy.context.view_layer.update()
def frame(sc,index,anchor='tag_sling'):
    sc.frame_set(index);bpy.context.view_layer.update()
    a=sc.objects['AP • Motion rig']
    return a.matrix_world@a.pose.bones[anchor].matrix@a.data.bones[anchor].matrix_local.inverted()
def angle(sc,fr,t,d,span,roll,name,size=(1100,680),samples=9):
    basis=frame(sc,fr)
    light_case(sc,basis)
    place(sc,t,d,span,size,roll,basis)
    expose(sc,name,samples)
if __name__=='__main__':
    bpy.ops.wm.open_mainfile(filepath=str(MOTION),load_ui=False)
    sc=stage(True)
    g=create(['FL01','RL01','BL01','RD01','VX16'])
    bind(sc,g)
    for k in ['FL01','BL01','RL01']:
        select(g,['Collar',k])
        basis=frame(sc,130,'tag_barrel_attach')
        light_case(sc,basis)
        place(sc,(-265,0,28),(-.32,-1,-.32),175,(800,545),7,basis)
        expose(sc,'Under_'+k,10)
    select(g,['Bridge','Collar','RD01','FL01'])
    for f in (615,640,655,682):
        angle(sc,f,(25,0,26),(.62,-1,.45),396,27,'Open_'+str(f))
    select(g,['Bridge','Collar','VX16','BL01'])
    angle(sc,640,(25,0,26),(.62,-1,.45),396,27,'Long_open')
    angle(sc,640,(25,0,26),(.62,1,.45),396,-27,'Right_open')
