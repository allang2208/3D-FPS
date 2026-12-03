"""Reprofile the cosmetic game shell against the measured R1 fitted meshes."""
import importlib.util
import json
from math import cos,pi,sin
from pathlib import Path
import sys

import bpy
from mathutils import Vector

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from seams import OUT,SOURCE,get,bvh,ray
RECIPE=HERE.parents[1]/"BlackFalconR1/build_exterior.py"
spec=importlib.util.spec_from_file_location("falcon_geometry_r1",RECIPE)
r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
original_make=r.make

def smooth(t):
    t=max(0.,min(1.,t))
    return t*t*(3-2*t)

def fit_cover(name,points,*args,**kwargs):
    fitted=[]
    for x,y,z in points:
        dx=x-r.C
        side=1 if dx>=0 else -1
        # Keep the central crest and its projected art fixed. The narrow flank
        # band clears the donor's stamped steel on each side separately.
        band=smooth((z-1.2)/2.6)*smooth((9.-z)/1.35)
        band*=smooth((abs(dx)-.84)/.82)
        tail=smooth((y+9.3)/3.5)
        fitted.append((x+side*(.26 if side==1 else .43)*band*tail,y,z))
    return original_make(name,fitted,*args,**kwargs)

def cheeks():
    for side in (-1,1):
        stations=[]
        for y,width,low,high in [(18.72,2.04,1.72,5.69),(19.07,2.12,1.66,5.99),
            (19.44,2.32,1.62,6.44),(19.74,2.52,1.60,7.08),(19.99,2.64,1.59,7.42),
            (20.06,2.645,1.58,7.48),(20.22,2.57,1.62,7.47)]:
            shape=[(1.96,low+.17),(width-.03,low+.06),(width,low+.19),
                   (width,high-.24),(width-.105,high-.03),(1.96,high-.16)]
            stations.append((y,[(side*x,z) for x,z in shape]))
        r.loft("R2 • radiused receiver-to-fore cheek "+str(side),stations,r.COAT,.037)
    # Keep the actual small opposite-side donor pressing inside the replacement
    # trim instead of showing a second gunmetal edge through the graphite face.
    stations=[]
    for y,z,w,h in [(-3.05,4.08,2.15,.41),(-2.27,4.22,2.54,.67),
                      (-1.10,4.47,2.70,.69),(2.,4.64,2.72,.72),
                      (6.25,5.08,2.78,.76),(8.47,5.46,2.80,.69),
                      (8.89,5.55,2.74,.64),(9.62,5.67,2.25,.42)]:
        section=[(2.0,z-h),(w-.24,z-h),(w-.045,z-h*.73),(w,z-h*.48),
                 (w,z+h*.52),(w-.16,z+h*.90),(w-.27,z+h),(2.0,z+h)]
        stations.append((y,[(-x,zz) for x,zz in section]))
    r.loft("R2 • opposite graphite pressed return",stations,r.COAT,.047)

def rear_return(stock):
    stations=[]
    for y,t in [(-11.31,1),(-11.20,.98),(-10.91,.90),(-10.51,.72),(-10.09,.47),
                (-9.73,.22),(-9.40,.05),(-9.16,0.)]:
        ring=[]
        for i in range(48):
            a=i*2*pi/48;dx,dz=cos(a),sin(a)
            hit=ray(stock,(r.C+7*dx,y,3.5+7*dz),(-dx,0,-dz))
            if not hit:raise RuntimeError(f"Stock skin not found at {y}/{i}")
            radial=(hit[0].x-r.C)*dx+(hit[0].z-3.5)*dz
            rr=radial+(-.026 if t==1 else .025)
            front=((abs(dx)/2.076)**4.5+(abs(dz)/2.12)**4.5)**(-1/4.5)
            radius=front*(1-t)+rr*t
            ring.append((dx*radius,3.28+.22*t+dz*radius))
        stations.append((y,ring))
    r.loft("R2 • graphite butt return saddle",stations,r.COAT,.012)

def grip_return(grip):
    stations=[]
    for y,tip in [(-7.12,.77),(-6.68,.89),(-5.86,1.),(-3.68,1.),(-1.82,1.),(-1.0,.91),(-.56,.70)]:
        ring=[]
        for side in (-1,1):
            h=ray(grip,(side*8,y,.42),(-side,0,0))
            edge=side*(h[0].x-r.C) if h else 1.06
            front=1.96*tip
            rim=[(edge-.04,.42),(edge+.045,.49),(edge+.077,.61),
                 (front-.03,.93),(front,1.03),(front-.09,1.18)]
            ring.extend([(side*x,z) for x,z in (rim if side==1 else reversed(rim))])
        stations.append((y,ring))
    r.loft("R2 • textured rear grip throat",stations,r.POLY,.025)

def run():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sets=json.loads((r.ART/"Surface/surface.json").read_text())["sets"]
    for name in (r.COAT,r.STEEL,r.POLY):r.FINISH[name]=r.material(name,sets[name])
    r.collection("01 Folded receiver and cover")
    r.make=fit_cover;r.upper_cover();r.make=original_make
    r.collection("02 Ventilated fore shell");r.front()
    for obj in list(bpy.context.scene.objects):
        if obj.name.startswith("Fore • swept receiver transition"):bpy.data.objects.remove(obj,do_unlink=True)
    r.collection("03 Contoured joints")
    cheeks()
    for k,fn in (("stock",rear_return),("grip",grip_return)):
        v,t,_=get(k);fn(bvh(v,t))
    bpy.context.preferences.filepaths.save_version=0
    meshes=[o for o in bpy.context.scene.objects if o.type=="MESH"]
    bpy.ops.object.select_all(action="SELECT");bpy.context.view_layer.objects.active=meshes[0]
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"AKM_BlackFalcon_R2_Master.blend"))
    bpy.ops.object.join()
    body=bpy.context.view_layer.objects.active
    body.name=body.data.name=r.STEM
    tri=body.modifiers.new("Game triangles","TRIANGULATE");tri.keep_custom_normals=True
    bpy.ops.object.modifier_apply(modifier=tri.name)
    fbx=OUT/(r.STEM+".fbx")
    bpy.ops.export_scene.fbx(filepath=str(fbx),use_selection=True,object_types={"MESH"},
        axis_forward="-Y",axis_up="Z",apply_unit_scale=True,mesh_smooth_type="FACE",
        use_tspace=True,bake_anim=False,path_mode="STRIP")
    bpy.ops.export_scene.gltf(filepath=str(OUT/(r.STEM+".glb")),export_format="GLB",use_selection=True,
        export_texcoords=True,export_normals=True,export_tangents=True,export_animations=False,export_cameras=False,export_lights=False)
    from material_study import bind_occlusion
    bind_occlusion()
    (OUT/"body_source.json").write_text(json.dumps({"source":str(OUT/"AKM_BlackFalcon_R2_Master.blend"),
        "mesh":str(fbx),"editable_parts":len(meshes),"import_uniform_scale":1.0},indent=2),encoding="utf8")

if __name__=="__main__":run()
