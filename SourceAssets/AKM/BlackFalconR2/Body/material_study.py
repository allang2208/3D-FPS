"""Produce matching studio studies from the R1/R2 assets with their packed PBR maps."""
from pathlib import Path
import json
import struct
import sys

HERE=Path(__file__).resolve().parent
DATA=(HERE.parents[3]/"Content").resolve().parent
SRC=DATA/"ArtProduction/SourceAssets/Weapons/AKMBlackFalcon"
OUT=SRC/"R2/Body"
REVIEW=DATA/"ArtReviews/AKMBlackFalcon/R2-FactoryFit/Body"

def bind_occlusion():
    file=OUT/"SM_AKM_BlackFalcon_Exterior.glb"
    packed=file.read_bytes()
    amount=struct.unpack_from("<I",packed,12)[0]
    graph=json.loads(packed[20:20+amount])
    for material in graph["materials"]:
        material["occlusionTexture"]=material["pbrMetallicRoughness"]["metallicRoughnessTexture"].copy()
    descriptor=json.dumps(graph,ensure_ascii=False,separators=(",",":")).encode("utf8")
    descriptor+=b" "*(-len(descriptor)%4)
    binary=packed[20+amount:]
    header=struct.pack("<4sIII4s",b"glTF",2,20+len(descriptor)+len(binary),len(descriptor),b"JSON")
    file.write_bytes(header+descriptor+binary)

def render():
    import bpy
    from mathutils import Vector
    REVIEW.mkdir(parents=True,exist_ok=True)
    for key,glb in (("R1",SRC/"R1/Finished/AKM_BlackFalcon_PBR.glb"),("R2",OUT/"SM_AKM_BlackFalcon_Exterior.glb")):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=str(glb))
        scene=bpy.context.scene;scene.render.engine="CYCLES";scene.cycles.samples=24;scene.cycles.use_denoising=True
        scene.render.resolution_x=1140;scene.render.resolution_y=480;scene.render.resolution_percentage=100
        scene.render.film_transparent=True;scene.render.image_settings.color_mode="RGBA"
        scene.view_settings.view_transform="AgX";scene.view_settings.exposure=-1.65
        world=scene.world=bpy.data.worlds.new("Neutral studio")
        world.use_nodes=True
        world.node_tree.nodes["Background"].inputs["Color"].default_value=(.5,.54,.61,1)
        world.node_tree.nodes["Background"].inputs["Strength"].default_value=.52
        cam=bpy.data.objects.new("Detail camera",bpy.data.cameras.new("Detail camera"));scene.collection.objects.link(cam)
        cam.data.type="ORTHO";cam.data.clip_start=.001;scene.camera=cam
        for label,y,z,scale,axis in (("Front",20.0,4.9,.208,(1.7,.58,.64)),("Rear",-5.6,4.9,.191,(1.8,.78,.68))):
            center=Vector((.0008,-.01*y,.01*z))
            cam.location=center+.7*Vector(axis)
            cam.rotation_euler=(center-cam.location).to_track_quat("-Z","Y").to_euler()
            cam.data.ortho_scale=scale
            lamps=[]
            for n,off,power,size in (("Top",(.44,-.32,.76),29.,.62),("Soft",(.48,.31,.26),13.,.51),("Rim",(-.6,.25,.76),58.,.48)):
                lamp=bpy.data.lights.new(n,"AREA");lamp.shape="RECTANGLE";lamp.size=size;lamp.size_y=size*.6;lamp.energy=power
                ob=bpy.data.objects.new(n,lamp);scene.collection.objects.link(ob);ob.location=center+Vector(off)
                ob.rotation_euler=(center-ob.location).to_track_quat("-Z","Y").to_euler();lamps.append(ob)
            scene.render.filepath=str(REVIEW/(key+"-"+label+".png"));bpy.ops.render.render(write_still=True)
            for ob in lamps:bpy.data.objects.remove(ob,do_unlink=True)

def compose():
    from PIL import Image,ImageDraw,ImageFont
    canvas=Image.new("RGB",(1500,740),(30,33,36));draw=ImageDraw.Draw(canvas)
    title=ImageFont.truetype("C:/Windows/Fonts/msyh.ttc",24);sm=ImageFont.truetype("C:/Windows/Fonts/msyh.ttc",17)
    draw.text((14,6),"玄隼外壳  /  材质与接缝",font=title,fill="white")
    draw.text((1240,10),"同机位模型渲染",font=sm,fill=(213,215,214))
    for col,key in enumerate(("R1","R2")):
        for row,study in enumerate(("Front","Rear")):
            src=Image.open(REVIEW/(key+"-"+study+".png")).convert("RGBA");src.thumbnail((744,312),Image.Resampling.LANCZOS)
            x=col*751;y=46+row*342
            canvas.paste((80,84,90),(x,y,x+748,y+337))
            draw.text((x+11,y+2),key+"   "+("护木交界" if study=="Front" else "尾端收口与握把过渡"),font=sm,fill="white")
            canvas.paste(src,(x+2,y+25),src)
    canvas.save(REVIEW/"BlackFalcon-body-R1-R2.jpg",quality=94)

if __name__=="__main__":
    if "--render" in sys.argv:render()
    elif "--bind" in sys.argv:bind_occlusion()
    else:compose()
