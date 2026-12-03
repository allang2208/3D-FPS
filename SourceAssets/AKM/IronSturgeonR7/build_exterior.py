"""Build the editable Red Ridge R7 exterior from its traced side-art coordinates.

Blender background invocation: --python build_exterior.py -- <directory containing Textures>.
The factory AKM is local presentation context. Only the ornamental mesh is exported.
"""
import math
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "IronSturgeonR6"))
from build_red_ridge import add_display_context


# The coordinates are the unscaled, unmirrored R6 colour plate, viewed from either side.
TOP = [(39,403),(42,395),(48,390),(59,382),(75,376),(99,369),(140,358),
       (208,343),(296,327),(399,313),(542,295),(708,282),(842,274),
       (1006,266),(1170,261),(1362,259),(1710,260),(1940,260),(2061,261),
       (2070,268),(2094,298),(2122,329),(2131,340)]
BOTTOM = [(39,405),(42,413),(48,421),(58,430),(75,436),(101,440),(174,450),
          (260,459),(379,469),(522,478),(733,484),(960,488),(1210,490),
          (1595,490),(1876,488),(2058,487),(2068,480),(2094,452),(2121,423),(2131,412)]
WIDTH = [(39,.0052),(62,.0117),(133,.0138),(358,.0171),(640,.0217),
         (857,.0232),(1114,.0247),(1470,.0254),(1840,.0256),(2070,.0246),(2131,.0221)]
# The early rise eases over the old art's front silhouette; the centre clears its upper wood.
EASE_Z = [(39,.0093),(113,.0090),(293,.0106),(425,.0131),(674,.0113),(830,.0093),
          (1020,.0055),(1270,.0030),(1700,.0013),(1983,.0013),(2131,.0013)]
STRIPS = {"weave":(.34,.45), "lacquer":(.22,.31), "copper":(.14,.20),
          "metal":(.065,.12), "ruby":(.016,.05)}


def sample(keys,x):
    for (x0,a),(x1,b) in zip(keys,keys[1:]):
        if x<=x1:
            f=max(0.,(x-x0)/(x1-x0))
            return a+(b-a)*f
    return keys[-1][1]


def mix(a,b,t):
    return a+(b-a)*t


def subdivide(stations,step=35):
    points=[]
    for a,b in zip(stations,stations[1:]):
        n=max(1,math.ceil(max(abs(b[i]-a[i]) for i in range(len(a)))/step))
        for j in range(n):
            points.append(tuple(mix(x,y,j/n) for x,y in zip(a,b)))
    return points+[stations[-1]]


def yz(px,py):
    # Preserve the actual visual root space of the reference donor.
    y=-.515 + (px-39)*(.665/2092.)
    t=max(0.,min(1.,(py-sample(TOP,px))/max(1.,sample(BOTTOM,px)-sample(TOP,px))))
    return y, (.0290+(400-py)*.00035 + sample(EASE_Z,px)*(1-.46*t))


def radius(px,py):
    t=max(0.,min(1.,(py-sample(TOP,px))/max(1.,sample(BOTTOM,px)-sample(TOP,px))))
    # Face has a broad belly and two progressively tighter rolled corners.
    shape=1-.125*math.exp(-t/.075)-.10*math.exp(-(1-t)/.087)
    return sample(WIDTH,px)*shape


def side(px,py,sign,depth=0):
    y,z=yz(px,py)
    return ((sign*(radius(px,py)+depth),y,z),px,py)


def crown(px,fraction,raised=0):
    edge=sample(TOP,px)
    y,z=yz(px,edge)
    x=radius(px,edge)*fraction
    z+=.0027*(1-fraction*fraction)+raised
    return ((x,y,z),px,edge)


def flank_uv(p):
    return (p[1]/2172.,1-(p[2]-240.)/543.)


def service_uv(point,lane,normal):
    co,(lo,hi)=point[0],STRIPS[lane]
    # Continuous transverse coordinates keep a single diagonal grain over the
    # spine, even from the first-person view. The atlas has gutter on both sides.
    if lane=="weave":
        return (point[1]/2172.,.409 + co[0]*2.56)
    axis=co[0] if abs(normal.z)>.45 or abs(normal.y)>.65 else co[2]-.045
    t=max(.008,min(.992,.5+axis/.132))
    return (point[1]/2172.,mix(lo,hi,t))


def group(name):
    collection=bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(collection)
    return collection


def atlas_material(directory):
    m=bpy.data.materials.new("RR_ReferenceFinish")
    m.use_nodes=True
    m.diffuse_color=(.15,.019,.03,1)
    nodes,links=m.node_tree.nodes,m.node_tree.links
    bs=nodes.get("Principled BSDF")
    bs.location=(100,190)
    nodes.get("Material Output").location=(420,190)
    def texture(suffix,y):
        node=nodes.new("ShaderNodeTexImage")
        node.image=bpy.data.images.load(str(directory/("RR_"+suffix+".png")),check_existing=True)
        if suffix!="BaseColor":
            node.image.colorspace_settings.name="Non-Color"
        node.location=(-600,y)
        return node
    links.new(texture("BaseColor",610).outputs["Color"],bs.inputs["Base Color"])
    orm=nodes.new("ShaderNodeSeparateColor")
    orm.location=(-255,260)
    links.new(texture("ORM",270).outputs["Color"],orm.inputs[0])
    links.new(orm.outputs["Green"],bs.inputs["Roughness"])
    links.new(orm.outputs["Blue"],bs.inputs["Metallic"])
    norm=nodes.new("ShaderNodeNormalMap")
    norm.location=(-250,-50)
    links.new(texture("NormalGL",-40).outputs["Color"],norm.inputs["Color"])
    links.new(norm.outputs["Normal"],bs.inputs["Normal"])
    coat=nodes.new("ShaderNodeSeparateColor")
    coat.location=(-250,-330)
    links.new(texture("Coat",-360).outputs["Color"],coat.inputs[0])
    links.new(coat.outputs["Red"],bs.inputs["Coat Weight"])
    links.new(coat.outputs["Green"],bs.inputs["Coat Roughness"])
    return m


class Exterior:
    def __init__(self,mat):
        self.mat=mat
        self.parts=[]
        self.groups={n:group(n) for n in ("01 Basalt return","02 Recessed copper",
                    "03 Rolled garnet facets","04 Twill scutes","05 Vermilion hems","06 Stone and satellites")}

    def rings(self,name,collection,rings,lanes,end="metal",bevel=.00017,soft=False):
        width=len(rings[0])
        points=[p for r in rings for p in r]
        faces=[tuple(range(width-1,-1,-1))]
        labels=[end]
        for row in range(len(rings)-1):
            for i in range(width):
                a=row*width+i
                b=row*width+(i+1)%width
                faces.append((a,b,b+width,a+width))
                labels.append(lanes[i])
        faces.append(tuple(range(len(points)-width,len(points))))
        labels.append(end)
        mode={tuple(sorted(f)):mode for f,mode in zip(faces,labels)}
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata([p[0] for p in points],[],faces)
        mesh.update()
        bm=bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        mesh.materials.append(self.mat)
        uv=mesh.uv_layers.new(name="ReferenceFinish")
        for poly in mesh.polygons:
            which=mode[tuple(sorted(poly.vertices))]
            for loop in poly.loop_indices:
                p=points[mesh.loops[loop].vertex_index]
                uv.data[loop].uv=flank_uv(p) if which=="face" else service_uv(p,which,poly.normal)
            poly.use_smooth=soft and len(poly.vertices)==4
        obj=bpy.data.objects.new(name,mesh)
        self.groups[collection].objects.link(obj)
        if bevel>0:
            roll=obj.modifiers.new("Polished arris","BEVEL")
            roll.width=bevel
            roll.segments=3
            roll.limit_method="ANGLE"
            roll.angle_limit=math.radians(18)
            roll.harden_normals=True
        if soft or bevel:
            normal=obj.modifiers.new("Face weighted normals","WEIGHTED_NORMAL")
            normal.weight=45
            normal.keep_sharp=True
        self.parts.append(obj)

    def foundation(self):
        xs=sorted({x for x,_ in TOP+BOTTOM+WIDTH+EASE_Z})
        stations=subdivide([(x,) for x in xs],38)
        rings=[]
        for (x,) in stations:
            a,b=sample(TOP,x),sample(BOTTOM,x)
            # Preserve the two-pixel rolled silhouette at the rounded nose.
            plus=[side(x,mix(a,b,t),1) for t in (.002,.04,.10,.2,.42,.7,.91,.97,.998)]
            minus=[side(x,mix(a,b,t),-1) for t in (.002,.04,.10,.2,.42,.7,.91,.97,.998)]
            rings.append(plus+list(reversed(minus))+[crown(x,t) for t in (-.72,-.40,0,.40,.72)])
        self.rings("Continuous rolled silhouette","01 Basalt return",rings,
                   ["face"]*8+["metal"]+["face"]*8+["weave"]*6,bevel=.00014,soft=True)

    def folded(self,name,stations,finish,base,amplitude):
        coll={"lacquer":"03 Rolled garnet facets", "copper":"02 Recessed copper",
              "weave":"04 Twill scutes"}[finish]
        for sign,hand in ((1,"L"),(-1,"R")):
            rings=[]
            for x,top,crest,low in subdivide(stations,28):
                # Six small longitudinal ribbons round each fold without erasing the
                # two very different slopes on either side of its polished highlight.
                shape=[(top,0),(mix(top,crest,.08),.20),(mix(top,crest,.42),.63),
                       (mix(top,crest,.80),.92),(mix(top,crest,.965),.99),(crest,1.0),
                       (mix(crest,low,.075),.975),(mix(crest,low,.58),.56),
                       (mix(crest,low,.94),.19),(low,.075),(low,-.12),(top,-.15)]
                rings.append([side(x,py,sign,base+amplitude*height) for py,height in shape])
            self.rings(name+" "+hand,coll,rings,["face"]*9+[finish,"metal",finish],
                       end=finish,bevel=.00010,soft=True)

    def scute(self,name,stations,elevation):
        for_grid=subdivide(stations,26)
        rings=[]
        for i,(xt,xl,lip) in enumerate(for_grid):
            f=i/(len(for_grid)-1)
            # A lifted leading lip casts its own short shadow across the neighbouring leaf.
            rise=elevation+.0012*(1-f)**2
            def shoulder(sign):
                result=[]
                for t in (0,.07,.17,.34,.57,.79,.94,.987,1):
                    x=mix(xt,xl,t)
                    ty=sample(TOP,x)
                    py=mix(ty,lip,t)
                    depth=rise+.0022*(math.sin(math.pi*t)**.82)+.00125*t
                    result.append(side(x,py,sign,depth))
                result.append(side(xl,lip+1.3,sign,rise+.00015))
                result.append(side(xl,lip+.4,sign,-.00025))
                return result
            left,right=shoulder(1),shoulder(-1)
            cap=[]
            for q in (-.75,-.55,-.33,0,.33,.55,.75):
                pt=crown(xt,q,rise*.40)
                cap.append(pt)
            rings.append(left+list(reversed(right))+cap)
        self.rings(name,"04 Twill scutes",rings,
                   ["face"]*8+["face","metal","metal","metal","face"]+["face"]*8+["weave"]*8,
                   end="weave",bevel=.00015,soft=True)

    def hem(self,name,curve,pixel_width,depth):
        points=subdivide(curve,20)
        for sign,hand in ((1,"L"),(-1,"R")):
            rings=[]
            for i,(x,py) in enumerate(points):
                v=Vector(points[min(i+1,len(points)-1)])-Vector(points[max(0,i-1)])
                v.normalize()
                nx,ny=-v.y,v.x
                # The red outline has a rounded reveal and a fine downward return.
                lip=[(-.48,0),(-.31,.00060),(0,.0010),(.33,.00062),
                     (.50,.00015),(.51,-.00045),(-.48,-.00043)]
                rings.append([side(x+nx*w*pixel_width,py+ny*w*pixel_width,sign,depth+h) for w,h in lip])
            self.rings(name+" "+hand,"05 Vermilion hems",rings,
                       ["face","face","face","face","lacquer","metal","lacquer"],
                       end="lacquer",bevel=.00007,soft=True)

    def jewel(self,name,outer,table,depth,hand,sign):
        # Use the actual individual corner positions, including asymmetry of the facets.
        center=(sum(x for x,y in outer)/6,sum(y for x,y in outer)/6)
        def ring(corners,scale,amount):
            return [side(mix(center[0],x,scale),mix(center[1],y,scale),sign,amount)
                    for x,y in corners]
        self.rings(name+" recess "+hand,"06 Stone and satellites",
                   [ring(outer,1.024,.0003),ring(outer,1.019,.0024),ring(outer,.985,.0035)],
                   ["face"]*6,end="metal",bevel=.00012)
        stone=[ring(outer,.985,.0023),ring(outer,1,.0034),ring(outer,.99,.0040)]
        for fraction,rise in ((1.055,depth-.00055),(1.018,depth-.00010),(1,depth)):
            circ=ring(table,fraction,rise)
            # A slightly canted table produces a narrow moving glint on the two upper facets.
            for i,((x,y,z),px,py) in enumerate(circ):
                offset=.0007*(center[1]-py)/max(1.,center[1]-table[1][1])
                circ[i]=((x+sign*offset,y,z),px,py)
            stone.append(circ)
        self.rings(name+" cut stone "+hand,"06 Stone and satellites",stone,
                   ["face"]*6,end="face",bevel=.00014)

    def sculpt(self):
        self.foundation()
        # Each sample follows the upper edge, specular arris and lower edge of one
        # lacquer/copper surface. The base carries the same registered art underneath.
        reveals=[
            [(69,404,410,413),(123,408,418,430),(202,427,435,440),(241,436,441,445)],
            [(282,369,375,379),(413,390,404,413),(529,415,436,457),(652,457,467,470)],
            [(687,349,353,357),(799,360,369,383),(942,380,395,418),(1002,415,430,438)],
            [(1391,395,399,404),(1444,381,393,406),(1487,378,408,419),(1527,435,442,450)],
            [(1932,456,462,472),(1980,444,452,472),(2060,438,447,470),(2106,425,431,438)]]
        for i,p in enumerate(reveals,1):
            self.folded(f"Ember reveal {i:02d}",p,"copper",.00075,.00140)
        red=[
            [(55,397,403,407),(85,382,397,421),(156,391,415,434),(224,403,435,447),(304,449,451,454)],
            [(156,392,399,406),(207,399,419,430),(292,375,432,453),(428,405,437,455),(537,449,458,464)],
            [(464,411,417,422),(546,401,420,452),(679,359,414,456),(874,390,431,465),(1028,456,466,475)],
            [(948,387,393,401),(1041,403,459,475),(1190,422,451,474),(1368,399,443,476),(1474,391,429,477),(1547,474,476,478)],
            [(1644,462,468,476),(1707,387,419,475),(1845,403,442,474),(1915,431,450,475),(1952,451,453,457)],
            [(1194,447,453,463),(1271,447,456,473),(1405,416,444,475),(1498,408,426,466)]]
        for i,p in enumerate(red,1):
            self.folded(f"Rolled wine fold {i:02d}",p,"lacquer",.0013+i*.00006,.0026)
        plates=[
            ("01 Nose leaf",[(48,48,399),(82,75,380),(191,145,389),
                             (311,205,397),(371,285,368),(408,309,362)],.0016),
            ("02 Long swept leaf",[(323,277,372),(391,294,366),(519,390,390),
                                    (687,516,418),(793,608,384),(873,686,348)],.00212),
            ("03 Mid swept leaf",[(781,631,371),(860,688,346),(958,788,360),
                                   (1104,938,378),(1158,976,369),(1298,1128,329)],.00228),
            ("04 Back crest and ruby arch",[(1119,950,377),(1240,1054,397),(1338,1194,416),
               (1435,1351,386),(1500,1481,365),(1548,1543,294),(1650,1657,294),
               (1734,1715,365),(1896,1902,405),(2020,2010,383),(2084,2083,368),
               (2129,2128,361)],.00242)]
        for name,p,height in plates:
            self.scute(name,p,height)
        self.folded("Swept carbon underleaf",[(1718,366,368,373),(1766,379,383,391),
                    (1848,391,406,417),(1901,402,419,436),(1948,393,420,447),
                    (2014,379,408,438),(2083,367,400,428),(2126,353,382,410)],
                    "weave",.00215,.0015)
        self.hem("Polished arch lip",[(1022,384),(1110,402),(1193,418.5),(1336,392.5),
                 (1478,370.5),(1486,368),(1545,297.5),(1550,296.5),(1654,296.7),
                 (1659,300),(1716,368),(1817,389.5),(1899,410.5),(1908,410),
                 (2014,386.5),(2081,372.5)],5.0,.0055)
        self.hem("Front garnet return",[(48,405),(52,396),(62,387),(82,380)],3.0,.0022)
        gems=[("Ruby crest",[(1493,391),(1550,313),(1646,314),(1700,393),(1652,476),(1544,477)],
               [(1536,393),(1567,339),(1635,340),(1664,393),(1634,445),(1564,445)],.0091),
              ("Pewter satellite",[(1716,433),(1731,404),(1764,404),(1780,432),(1763,461),(1731,461)],
               [(1727,433),(1738,414),(1757,414),(1768,433),(1757,452),(1738,452)],.0061),
              ("Ruby satellite",[(1793,435),(1806,412),(1834,412),(1847,435),(1835,457),(1806,458)],
               [(1802,435),(1812,419),(1829,419),(1838,435),(1828,451),(1811,451)],.0057)]
        for sign,hand in ((1,"L"),(-1,"R")):
            for name,out,table,d in gems:
                self.jewel(name,out,table,d,hand,sign)


def export(output):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system="METRIC"
    model=Exterior(atlas_material(output/"Textures"))
    model.sculpt()
    add_display_context()
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=="VIEW_3D":
                space=area.spaces.active
                space.region_3d.view_distance=1.05
                space.region_3d.view_location=(0,-.075,-.032)
                space.region_3d.view_rotation=Vector((-1,.06,-.09)).to_track_quat("-Z","Y")
                space.region_3d.view_perspective="ORTHO"
                space.overlay.show_overlays=False
                space.shading.type="MATERIAL"
    for image in bpy.data.images:
        if image.users and image.source=="FILE" and image.filepath and not image.packed_file:
            image.pack()
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active=model.parts[0]
    bpy.context.preferences.filepaths.save_version=0
    stem="AKM_RedRidge_R7"
    bpy.ops.wm.save_as_mainfile(filepath=str(output/(stem+"_Master.blend")))
    graph=bpy.context.evaluated_depsgraph_get()
    meshes=[]
    for original in model.parts:
        data=bpy.data.meshes.new_from_object(original.evaluated_get(graph),
                     preserve_all_data_layers=True,depsgraph=graph)
        mesh=bpy.data.objects.new("Export "+original.name,data)
        bpy.context.scene.collection.objects.link(mesh)
        meshes.append(mesh)
    bpy.ops.object.select_all(action="DESELECT")
    for mesh in meshes:
        mesh.select_set(True)
    joined=meshes[0]
    bpy.context.view_layer.objects.active=joined
    bpy.ops.object.join()
    joined.name=joined.data.name="SM_AKM_RedRidge_Exterior"
    mod=joined.modifiers.new("Game triangles","TRIANGULATE")
    mod.keep_custom_normals=True
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.ops.export_scene.fbx(filepath=str(output/(stem+"_Exterior.fbx")),use_selection=True,
                object_types={"MESH"},axis_forward="-Y",axis_up="Z",use_tspace=True,
                bake_anim=False,path_mode="RELATIVE")
    bpy.ops.export_scene.gltf(filepath=str(output/(stem+"_Exterior.glb")),export_format="GLB",
                use_selection=True,export_tangents=True,export_animations=False,
                export_cameras=False,export_lights=False,export_image_format="AUTO")
    print(f"RED_RIDGE_R7_EXPORT parts={len(meshes)} triangles={len(joined.data.polygons)} "
          f"slots={len(joined.data.materials)} output={output}",flush=True)


if __name__=="__main__":
    export(Path(sys.argv[sys.argv.index("--")+1]).resolve())
