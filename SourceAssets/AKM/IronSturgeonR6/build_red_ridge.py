"""Build the R6 game-art exterior and a Blender master with local AKM display context.

Run in Blender background with --python-exit-code 1 --python this_file -- OUTPUT_DIR.
Add --reuse-textures after OUTPUT_DIR to use the existing authored PBR files.
"""
import argparse
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
sys.path.insert(0, str(HERE))
from surface_maps import FINISH, generate


# Side-art strokes follow the coordinates of the 2172-wide R6 concept illustration.
TOP = [(39,402),(65,382),(175,351),(346,317),(565,291),(825,273),
       (1090,261),(1400,259),(1820,260),(2062,261),(2130,326)]
BOTTOM = [(39,405),(58,430),(174,453),(360,469),(660,483),(1170,489),
          (1800,490),(2063,487),(2130,414)]
# The transform is the illustration's placement against the project's static display mesh.
ENVELOPE = [(39,.010,.045,.020),(150,.0125,.051,.017),(400,.016,.065,.012),
            (660,.021,.077,.006),(845,.023,.086,.002),(1050,.0235,.084,-.001),
            (1300,.0245,.082,-.002),(1890,.024,.081,-.006),(2050,.023,.079,-.006),
            (2130,.021,.056,.001)]


def interp(table, x, column=1):
    for a, b in zip(table, table[1:]):
        if x <= b[0]:
            f = max(0, (x-a[0])/(b[0]-a[0]))
            return a[column] + f*(b[column]-a[column])
    return table[-1][column]


def longitudinal(x):
    return -.515 + (x-39) / (2130-39) * .665


def shape(x):
    return tuple(interp(ENVELOPE, x, k) for k in (1,2,3))


def elevation(x, py):
    _, top, bottom = shape(x)
    t = (py-interp(TOP,x))/max(1,interp(BOTTOM,x)-interp(TOP,x))
    return top + (bottom-top)*t


def side(x, py, sign, relief):
    width, high, low = shape(x)
    z = elevation(x, py)
    mid = (high+low)*.5
    curve = 1 - .052 * min(1.7,abs((z-mid)/(high-low)*2))**1.5
    return (sign * (width*curve+relief), longitudinal(x), z)


def collection(name):
    group = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(group)
    return group


def load_image(path, data=False):
    image = bpy.data.images.load(str(path), check_existing=True)
    if data:
        image.colorspace_settings.name = "Non-Color"
    return image


def make_materials(directory):
    materials = {}
    for name, (rgb, rough, metal, coat, repeat) in FINISH.items():
        mat = bpy.data.materials.new("RR_" + name)
        mat.diffuse_color = tuple((v/255)**2.2 for v in rgb) + (1,)
        mat.use_nodes = True
        mat.roughness = rough
        mat.metallic = metal
        tree = mat.node_tree
        bs = tree.nodes.get("Principled BSDF")
        bs.location = (120,160)
        tree.nodes.get("Material Output").location = (440,160)
        bs.inputs["Coat Weight"].default_value = coat
        bs.inputs["Coat Roughness"].default_value = .105 if name in {"Ruby","ScarletLip"} else .20
        for i, suffix in enumerate(("BaseColor","ORM","NormalGL")):
            tex = tree.nodes.new("ShaderNodeTexImage")
            tex.image = load_image(directory/f"{name}_{suffix}.png", i != 0)
            tex.location = (-530,300-i*290)
            if i == 0:
                tree.links.new(tex.outputs["Color"],bs.inputs["Base Color"])
            elif i == 1:
                sep = tree.nodes.new("ShaderNodeSeparateColor")
                sep.location = (-190,20)
                tree.links.new(tex.outputs["Color"],sep.inputs[0])
                tree.links.new(sep.outputs["Green"],bs.inputs["Roughness"])
                tree.links.new(sep.outputs["Blue"],bs.inputs["Metallic"])
            else:
                norm = tree.nodes.new("ShaderNodeNormalMap")
                norm.location = (-190,-220)
                tree.links.new(tex.outputs["Color"],norm.inputs["Color"])
                tree.links.new(norm.outputs["Normal"],bs.inputs["Normal"])
        materials[name] = mat
    return materials


def ring_mesh(rings):
    count = len(rings[0])
    verts = [pt for ring in rings for pt in ring]
    faces = [tuple(reversed(range(count)))]
    for row in range(len(rings)-1):
        for i in range(count):
            a = row*count+i
            b = row*count+(i+1)%count
            faces.append((a,b,b+count,a+count))
    faces.append(tuple(range(len(verts)-count,len(verts))))
    return verts, faces


class Model:
    def __init__(self, materials):
        self.materials = materials
        self.parts = []
        self.groups = {n:collection(n) for n in ("01 Underlay", "02 Folded enamel",
                      "03 Woven scutes", "04 Scarlet piping", "05 Hexagonal inlays")}

    def mesh(self, label, group, finish, verts, faces, bevel, segments=3):
        mesh = bpy.data.meshes.new(label)
        mesh.from_pydata(verts, [], faces)
        mesh.update()
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        obj = bpy.data.objects.new(label,mesh)
        self.groups[group].objects.link(obj)
        mesh.materials.append(self.materials[finish])
        uv = mesh.uv_layers.new(name="SurfaceGrain")
        tile = FINISH[finish][-1]
        seed = sum(map(ord,label)) % 71 / 71
        for face in mesh.polygons:
            nx, ny, nz = face.normal
            # Same UV scale on both flanks and crown. End faces get their own projection.
            for loop_idx in face.loop_indices:
                x,y,z = mesh.vertices[mesh.loops[loop_idx].vertex_index].co
                if abs(ny) > max(abs(nx),abs(nz)):
                    a,b = x,z
                elif abs(nz) > abs(nx):
                    a,b = y,-x
                else:
                    a,b = y,z if nx > 0 else -z
                uv.data[loop_idx].uv = (a/tile+seed, b/tile+seed*.35)
        if bevel:
            mod = obj.modifiers.new("Highlight roll", "BEVEL")
            mod.width, mod.segments, mod.limit_method = bevel,segments,"ANGLE"
            mod.angle_limit = math.radians(14)
            mod.harden_normals = True
        weighted = obj.modifiers.new("Planar highlights","WEIGHTED_NORMAL")
        weighted.keep_sharp = True
        weighted.weight = 45
        self.parts.append(obj)
        return obj

    def sweep(self,label,group,finish,rings,bevel,segments=3):
        return self.mesh(label,group,finish,*ring_mesh(rings),bevel,segments)

    def base(self):
        xs = sorted({x for x,_ in TOP+BOTTOM} | {x for x,*_ in ENVELOPE})
        rings = []
        contour = [(.65,0),(.93,.04),(.99,.14),(.99,.73),(.9,.89),(.64,.97),
                   (.25,1),(-.25,1),(-.64,.97),(-.9,.89),(-.99,.73),
                   (-.99,.14),(-.93,.04),(-.65,0)]
        for x in xs:
            width,top,bottom = shape(x)
            rings.append([(a*width,longitudinal(x),bottom+(top-bottom)*t)
                          for a,t in contour])
        self.sweep("Graphite silhouette","01 Underlay","Graphite",rings,.00064)

    def folds(self,label,stations,offset,finish):
        # Stations are (position, upper, ridge, lower) samples of each folded paint plane.
        for sign,hand in ((1,"L"),(-1,"R")):
            rings = []
            for x,top,crease,bottom in stations:
                points = [(top,offset-.0006),(top,offset+.00045),
                          (crease,offset+.0025),(bottom,offset+.00055),
                          (bottom,offset-.0008)]
                rings.append([side(x,py,sign,k) for py,k in points])
            self.sweep(label+" "+hand,"02 Folded enamel",finish,rings,.00026)

    def scute(self,label,stations,lift):
        # A continuous crown wraps down both flanks. The hem stands proud of its shadow.
        rings = []
        for i,(tx,x,lip) in enumerate(stations):
            w,h,_ = shape(tx)
            t = i/(len(stations)-1)
            rise = lift + (1-t)*.0008
            width = shape(x)[0]
            midx = (tx*.70 + x*.30)
            zmid = elevation(midx,interp(TOP,midx)*.7+lip*.3)
            plus = [(w*.30,longitudinal(tx),h+.0016+rise),
                    (w*.67,longitudinal(tx),h+.0006+rise),
                    (w*.91,longitudinal(.88*tx+.12*x),h-.0018+rise),
                    (shape(midx)[0]+.002+rise,longitudinal(midx),zmid),
                    side(x,lip-2,1,.0035+rise),
                    side(x,lip,1,.0028+rise),
                    side(x,lip-.8,1,.0001)]
            inner = (0,longitudinal(x),elevation(x,lip)+.001)
            rings.append(plus+[inner]+[(-a,b,c) for a,b,c in reversed(plus)])
        self.sweep(label,"03 Woven scutes","Twill",rings,.00045,4)

    def lip(self,label,stations,offset):
        for sign,hand in ((1,"L"),(-1,"R")):
            rings = []
            for x,line in stations:
                points=[(line-1,offset-.0005),(line-1.4,offset+.0001),
                        (line+.1,offset+.00048),(line+2.6,offset+.0001),
                        (line+3.6,offset-.00035),(line+3,offset-.0007)]
                rings.append([side(x,py,sign,k) for py,k in points])
            self.sweep(label+" "+hand,"04 Scarlet piping","ScarletLip",rings,.0001,2)

    def jewel(self,label,cx,cy,rx,ry,material,big):
        for sign,hand in ((1,"L"),(-1,"R")):
            # Geometric facets keep independent normals across the pavilion and the table.
            def ring(size,depth,turn=0):
                points=[]
                for i in range(6):
                    angle = math.tau*i/6 + turn
                    px = cx + rx*size*math.cos(angle)
                    py = cy + ry*size*math.sin(angle)
                    points.append(side(px,py,sign,depth))
                return points
            d = .006 if big else .0045
            self.sweep(label+" shadow setting "+hand,"05 Hexagonal inlays","Graphite",
                       [ring(1.12,.0004),ring(1.14,d),ring(1.07,d+.0010)],.00040)
            self.sweep(label+" bright collar "+hand,"05 Hexagonal inlays",
                       "ScarletLip" if big else "Pewter",
                       [ring(1.04,d+.0006),ring(1.06,d+.0013),ring(.96,d+.0024)],.00019)
            relief = .0068 if big else .0027
            self.sweep(label+" table "+hand,"05 Hexagonal inlays",material,
                       [ring(.965,d+.0013),ring(.98,d+.0026),ring(.77,d+relief),
                        ring(.69,d+relief+.0008)],.00021,3)

    def sculpt(self):
        self.base()
        self.folds("Continuous wine ground",[
            (47,395,405,415),(95,375,409,436),(260,363,423,457),(515,346,431,472),
            (840,331,426,479),(1180,338,434,481),(1490,325,431,482),
            (1820,333,439,483),(2060,347,440,481),(2122,353,398,414)],.00045,"Garnet")
        copper=[
            [(61,400,410,415),(143,406,424,434),(270,433,447,454)],
            [(224,371,384,392),(407,396,416,431),(670,451,467,475)],
            [(622,351,357,365),(836,366,381,401),(1015,406,429,441)],
            [(1286,367,378,388),(1440,370,392,408),(1514,404,421,434)],
            [(1859,405,415,428),(2014,393,421,474),(2113,381,401,411)]]
        for i, s in enumerate(copper,1):
            self.folds(f"Amber reveal {i:02d}",s,.00155,"Copper")
        garnets=[
            [(60,388,399,407),(166,379,401,424),(309,402,435,454)],
            [(199,379,390,402),(304,368,418,440),(477,393,435,461),(614,447,463,472)],
            [(530,402,410,421),(678,355,410,447),(880,389,425,468),(1041,446,462,474)],
            [(907,393,403,421),(1035,377,447,475),(1260,391,448,476),(1546,414,460,482)],
            [(1598,386,397,423),(1750,379,431,478),(1882,394,432,475),(1998,430,449,465)]]
        for i,s in enumerate(garnets,1):
            self.folds(f"Folded garnet {i:02d}",s,.0021+i*.00007,"Garnet")
        panels=[
            ("Nose scute",[(43,48,402),(95,88,388),(259,206,399),(377,300,370)],.00065),
            ("Swept scute I",[(266,222,391),(397,311,367),(615,512,419),
                             (765,639,362),(853,710,347)],.00118),
            ("Swept scute II",[(708,643,364),(829,716,351),(1030,938,378),
                              (1140,1024,381),(1290,1138,347)],.00157),
            ("Crest and emblem notch",[(1080,1010,380),(1270,1194,417),(1420,1375,383),
                                       (1524,1480,366),(1553,1545,300),(1644,1658,300),
                                       (1729,1709,365),(1914,1900,414),(2081,2050,383),
                                       (2127,2125,360)],.0019)]
        for label,stations,lift in panels:
            self.scute(label,stations,lift)
        self.lip("Vermilion emblem contour",[(1018,380),(1194,417),(1375,383),
                 (1480,366),(1545,300),(1658,300),(1709,365),(1900,414),
                 (2020,391),(2080,379)],.0052)
        self.jewel("Ruby crest",1599,397,94,97,"Ruby",True)
        self.jewel("Pewter satellite",1748,430,36,36,"Pewter",False)
        self.jewel("Garnet satellite",1824,430,31,31,"Ruby",False)


def add_display_context():
    source = PROJECT/"SourceAssets"/"AKMSoviet20260911"
    with bpy.data.libraries.load(str(source/"SourceInspect.blend"),link=False) as (src,dst):
        dst.objects = ["AK"]
    obj = dst.objects[0]
    obj.name = "Existing project AKM | display context only"
    group = collection("90 Existing AKM | excluded from exports")
    group.objects.link(obj)
    obj.hide_select = True
    mat = bpy.data.materials.new("Context | existing Soviet AKM finish")
    mat.use_nodes = True
    bs = mat.node_tree.nodes.get("Principled BSDF")
    texdir = source/"Source"/"ak47fbx_extracted"/"textures"
    for key,socket in (("Base_color","Base Color"),("Metallic","Metallic"),
                       ("Roughness","Roughness"),("Normal_OpenGL","Normal")):
        sample = mat.node_tree.nodes.new("ShaderNodeTexImage")
        sample.image = load_image(texdir/("AK_"+key+".png"),key!="Base_color")
        output = sample.outputs["Color"]
        if socket == "Normal":
            norm = mat.node_tree.nodes.new("ShaderNodeNormalMap")
            mat.node_tree.links.new(output,norm.inputs["Color"])
            output = norm.outputs["Normal"]
        mat.node_tree.links.new(output,bs.inputs[socket])
    obj.data.materials.clear()
    obj.data.materials.append(mat)


def author(output,reuse):
    textures = output/"Textures"
    if not reuse:
        generate(textures)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    model = Model(make_materials(textures))
    model.sculpt()
    add_display_context()
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                view = area.spaces.active
                view.region_3d.view_distance = 1.12
                view.region_3d.view_location = (0,-.075,-.035)
                view.region_3d.view_rotation = Vector((-1,.05,-.12)).to_track_quat("-Z","Y")
                view.region_3d.view_perspective = "ORTHO"
                view.overlay.show_overlays = False
                view.shading.type = "MATERIAL"
    for image in bpy.data.images:
        if image.source == "FILE" and image.filepath and not image.packed_file and image.users:
            image.pack()
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = model.parts[0]
    stem = "AKM_IronSturgeon_RedRidge_R6"
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(output/(stem+"_Master.blend")))
    # The source is saved; only this transient export scene is flattened.
    graph = bpy.context.evaluated_depsgraph_get()
    flattened = []
    for original in model.parts:
        evaluated = original.evaluated_get(graph)
        data = bpy.data.meshes.new_from_object(evaluated,preserve_all_data_layers=True,depsgraph=graph)
        copy = bpy.data.objects.new("Export "+original.name,data)
        scene.collection.objects.link(copy)
        flattened.append(copy)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in flattened:
        obj.select_set(True)
    obj = flattened[0]
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.join()
    obj.name = "SM_AKM_RedRidge_Exterior"
    obj.data.name = obj.name
    mod = obj.modifiers.new("Export triangles","TRIANGULATE")
    mod.keep_custom_normals = True
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.ops.export_scene.fbx(filepath=str(output/(stem+"_Exterior.fbx")),use_selection=True,
                             object_types={"MESH"},axis_forward="-Y",axis_up="Z",
                             use_tspace=True,bake_anim=False,path_mode="RELATIVE")
    bpy.ops.export_scene.gltf(filepath=str(output/(stem+"_Exterior.glb")),export_format="GLB",
                              use_selection=True,export_tangents=True,export_animations=False,
                              export_cameras=False,export_lights=False,export_image_format="AUTO")
    print(f"AUTHORED: {len(model.parts)} editable parts, {len(obj.data.polygons)} triangles, "
          f"{len(obj.data.materials)} PBR material slots; {output}",flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    parser.add_argument("--reuse-textures",action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    author(args.output.resolve(),args.reuse_textures)
