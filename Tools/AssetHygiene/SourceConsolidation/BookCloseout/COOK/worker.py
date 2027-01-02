"""Run only in a local batch prepared by rebuild.py."""
import json
import hashlib
import lzma
import os
from pathlib import Path
import runpy
import sys

root=Path.cwd().resolve()
mode=sys.argv[-1]
if root.parent.name!="BookCook-01a2cd38" or root!=Path(__file__).resolve().parent:
    raise RuntimeError("Not in isolated staging")
allowed={Path(sys.base_prefix).resolve(),Path(sys.executable).resolve().parent}
if mode=="textures":
    import numpy, PIL.Image, PIL.ImageFont, PIL.ImageDraw, PIL.ImageFilter, PIL.ImageChops
else:
    import bpy
    allowed.add(Path(bpy.app.binary_path).resolve().parent)
    if not bpy.app.background or mode not in ("trial","official"):
        raise RuntimeError("Blender background only")

reads,writes,blocked=set(),set(),[]


def audit(event,args):
    if event in ("subprocess.Popen","socket.connect","os.system"):
        blocked.append(event)
        raise PermissionError(event)
    if event!="open" or not args or isinstance(args[0],int):
        return
    p=Path(os.fsdecode(args[0])).resolve()
    writing=bool(args[2] & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC))
    if p.is_relative_to(root):
        if writing and p.is_relative_to(root/"Inputs"):
            blocked.append(str(p))
            raise PermissionError(str(p))
        (writes if writing else reads).add(p.relative_to(root).as_posix())
        return
    if not writing and any(p.is_relative_to(b) for b in allowed):
        return
    blocked.append(p.as_posix())
    raise PermissionError(p.as_posix())


sys.addaudithook(audit)
if mode=="textures":
    recipe=runpy.run_path(str(root/"textures.py"))
    outputs={}
    for f in ("build_parchment_and_illustrations","build_page_edges","build_hammered_bronze",
              "build_inner_leather","build_cover_atlas","build_silk_bookmarks"):
        outputs.update(recipe[f]())
    if len(outputs)!=33:
        raise RuntimeError("Not all illustrations were built")
    ink=json.loads((root/"Inputs"/"ink.json").read_bytes())
    for label,file in outputs.items():
        with PIL.Image.open(file) as im:
            im.load()
            if label in ink:
                layer=ink[label]
                buf=(root/"Inputs"/layer["file"]).read_bytes()
                a=numpy.asarray(im,dtype=numpy.uint8)
                if hashlib.sha256(a.tobytes()).hexdigest()!=layer["basePixelSHA256"] or hashlib.sha256(buf).hexdigest()!=layer["layerSHA256"]:
                    raise RuntimeError("Ink correction requires unchanged source artwork")
                h,w,c=layer["shape"]
                delta=numpy.frombuffer(lzma.decompress(buf),dtype="<i2").reshape(c,h,w).transpose(1,2,0)
                pixels=a.astype(numpy.int16)+delta
                if pixels.min()<0 or pixels.max()>255:
                    raise RuntimeError("Invalid ink correction")
                im=PIL.Image.fromarray(pixels.astype(numpy.uint8))
            im.save(root/"Textures"/file.name,compress_level=3)
    trace=dict(numpy=numpy.__version__,pillow=PIL.__version__,count=len(outputs),ink=ink,
               fonts=[str(recipe[n].name) for n in ("FONT_REG","FONT_MED")])
    name="textures"
else:
    recipe=runpy.run_path(str(root/"scene.py"))
    initial = recipe["REF_BLEND"] if mode=="trial" else root/"Inputs"/"CookingManual_Master.blend"
    def collect_order():
        if bpy.data.libraries: raise RuntimeError("external library")
        return {o.name:[tuple(f.vertices) for f in o.data.polygons] for o in bpy.data.objects if o.type=="MESH"}

    # Restore the authored rivet face sequence without borrowing any positions or UVs.
    def facekey(vertices):
        n=vertices.index(min(vertices))
        return vertices[n:]+vertices[:n]

    def prepare_export():
        import bmesh
        bpy.context.preferences.filepaths.file_preview_type="NONE"
        if bpy.data.libraries:
            raise RuntimeError("External library")
        for ob in bpy.data.objects:
            if ob.type!="MESH":continue
            for slot in ob.material_slots:
                nt=slot.material.node_tree
                if nt and any(n.type in {"TEX_IMAGE","GROUP"} for n in nt.nodes):
                    raise RuntimeError("Unexpected dependency on a library or external map")
            if mode=="trial":
                faces=orders[ob.name]
                lookup={facekey(v):i for i,v in enumerate(faces)}
                generated=[tuple(f.vertices) for f in ob.data.polygons]
                if len(lookup)!=len(generated) or set(map(facekey,generated))!=set(lookup):
                    raise RuntimeError("Directed face set changed")
                if generated!=faces:
                    bm=bmesh.new()
                    bm.from_mesh(ob.data)
                    bm.verts.index_update()
                    bm.faces.sort(key=lambda f:lookup[facekey(tuple(v.index for v in f.verts))])
                    bm.faces.index_update()
                    bm.to_mesh(ob.data)
                    bm.free()
                    ob.data.update()
        # Inherited, unused spellbook materials carry stale external paths.
        # No current slot uses images. Remove only in-memory images in the private reconstruction.
        for im in list(bpy.data.images):
            if im.source=="FILE":
                detached.append(im.name)
                bpy.data.images.remove(im,do_unlink=True)

    detached=[]
    if mode=="trial":
        bpy.ops.wm.open_mainfile(filepath=str(root/"Inputs"/"CookingManual_Master.blend"),load_ui=False,use_scripts=False)
        orders=collect_order()
        recipe["main"].__globals__["prepare_export"]=prepare_export
        recipe["main"]()
    else:
        bpy.ops.wm.open_mainfile(filepath=str(initial),load_ui=False,use_scripts=False)
        bpy.context.preferences.filepaths.save_version=0
        prepare_export()
        for label in ("Closed","Binding","Bookmarks"):
            ob=bpy.data.objects["SM_CookingManual_"+label]
            recipe["export_fbx"](ob,ob.name+".fbx")
        bpy.ops.wm.save_as_mainfile(filepath=str(root/"CookingManual_Master.blend"))
    if bpy.data.libraries:
        raise RuntimeError("External library links")
    objects={}
    for o in bpy.data.objects:
        if o.type!="MESH":
            continue
        objects[o.name]=dict(mesh=recipe["audit_mesh"](o),matrix=[list(v) for v in o.matrix_world],
                             uv=[v.name for v in o.data.uv_layers])
    if len(objects)!=3:
        raise RuntimeError(str(objects.keys()))
    images={}
    for im in bpy.data.images:
        if im.source=="FILE":
            images[im.name]=bool(im.packed_file)
            if not im.packed_file and im.users:
                raise RuntimeError("Unexpected external image "+im.name)
    trace=dict(blender=bpy.app.version_string,opened=initial.relative_to(root).as_posix(),
               adoptedFaceOrderFrom="Inputs/CookingManual_Master.blend",disusedImages=detached,
               packed=images,objects=objects,scale=bpy.context.scene.unit_settings.scale_length)
    name="scene"
if blocked:
    raise RuntimeError(str(blocked))
trace.update(reads=sorted(reads),writes=sorted(writes),blocked=blocked)
with (root/(name+"-trace.json")).open("x",encoding="utf8") as f:
    json.dump(trace,f,ensure_ascii=False,indent=2)
