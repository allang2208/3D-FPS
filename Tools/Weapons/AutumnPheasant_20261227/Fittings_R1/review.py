"""Render the saved assemblies through their public variant controls."""
import sys,bpy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from master import *
def config(sc,top,bottom):
    ctrl=sc.objects[CONTROL];ctrl['Optic']=top;ctrl['Device']=bottom;ctrl.update_tag()
    sc.frame_set(sc.frame_current);bpy.context.view_layer.update()
def still(sc,name,top,bottom,t,d,width,roll,res,samples=32):
    config(sc,top,bottom);place(sc,t,d,width,res,roll)
    expose(sc,name,samples)
def studio():
    bpy.ops.wm.open_mainfile(filepath=str(OUT/'AP725_Fittings.blend'),load_ui=False)
    s=stage()
    s.view_settings.exposure=-.33
    if 'main' in args():
        still(s,'01_Atelier',2,4,(-82,0,57),(-.51,-1,.29),582,-6,(2304,1256))
        still(s,'02_Full',2,4,(-23,0,20),(-.2,-1,.25),1095,-9,(2376,950))
        still(s,'03_Bridge',1,0,(-61,0,78),(-.56,-1,.5),207,-8,(1872,944))
        still(s,'04_Collar',0,1,(-263,0,55),(-.45,-1,-.37),122,7,(1584,1056))
        still(s,'05_Variation',5,2,(-122,0,54),(-.89,-1,.42),558,-4,(2160,1272))
        still(s,'06_Standard',0,0,(-82,0,57),(-.51,-1,.29),582,-6,(1728,942),22)
    if 'options' in args() or 'single' in args():
        for j,k in enumerate(UPPER[2:],2):
            if 'single' in args() and k!='VX16':continue
            x={'RD01':-61,'HX10':-61,'PX20':-66,'EOTH':-69,'KV':-88,'VX16':-93,'TX800':-72}[k]
            span={'KV':302,'VX16':315}.get(k,218)
            still(s,'Model_'+k,j,0,(x,0,102),(-.44,-1,.245),span,-4,(1152,720),17)
        for j,k in enumerate(LOWER[2:],2):
            still(s,'Model_'+k,0,j,(-267,0,36),(-.5,-1,-.23),174,7,(1152,720),17)
def animated():
    bpy.ops.wm.open_mainfile(filepath=str(OUT/'AP725_Fittings_Motion.blend'),load_ui=False)
    s=stage(True);s.view_settings.exposure=-.64
    s.frame_set(648);expose(s,'07_Hinge',28)
    config(s,7,2)
    s.frame_set(650)
    # Detail camera for long-eye relief illustration, still in the moving rig frame.
    basis=frame(s,650)
    s.camera=bpy.data.objects.new('Details',bpy.data.cameras.new('Details'));s.collection.objects.link(s.camera)
    old=s.objects['AP7 • Gallery'];old.name='Main camera'
    bg=s.objects['AP7 • Cyclorama'];bg.parent=None
    place(s,(35,0,19),(.57,1,.58),528,(1856,1112),-25,basis)
    expose(s,'08_Long',26)
if set(['main','options','single']) & set(args()):studio()
if 'motion' in args():animated()
