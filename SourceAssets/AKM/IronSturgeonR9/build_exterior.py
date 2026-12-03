"""Create the R9 exterior from the packed R8 ornamental master (Blender background).

Arguments after --: path to the R8 master, output directory.
"""
import importlib.util
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix

HERE = Path(__file__).resolve().parent
source = HERE.parent / "IronSturgeonR8" / "build_exterior.py"
spec = importlib.util.spec_from_file_location("iron_sturgeon_r8", source)
r8 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r8)

NOSE = -.519
HEEL = -.416
LENGTH = HEEL-NOSE


def mix(a,b,t):
    return a+(b-a)*t


def longitudinal(y):
    return max(0.,min(1.,(y-NOSE)/LENGTH))


def half_width(y):
    return mix(.0241,.0252,longitudinal(y))


def top(y):
    # A low crown at the foremost end leaves the original sight crest exposed.
    return mix(.0594,.0774,longitudinal(y))


def waist(y):
    return mix(.0278,.0374,longitudinal(y))


def sole(y):
    return mix(-.0014,.0025,longitudinal(y))


class Nose(r8.Body):
    def __init__(self,mat):
        self.mat=mat
        self.parts=[]
        self.relief={}
        self.ribs=r8.previous.group("10 Forward armour casting")
        self.badges=r8.previous.group("11 Split face panels")

    def shell(self,name,lower,upper,section,ring_sizes,lanes,cap="steel",bevel=.00034):
        verts=[]
        faces=[]
        finish=[]
        for t,gain in ring_sizes:
            y=NOSE+t*LENGTH
            z0,z1=lower(y),upper(y)
            mid=(z0+z1)*.5
            for x,z in section:
                verts.append((x*half_width(y)*gain,y,mid+(z-.5)*(z1-z0)*gain))
        n=len(section)
        faces.append(tuple(range(n)))
        finish.append(cap)
        for row in range(len(ring_sizes)-1):
            for k in range(n):
                a=row*n+k
                b=row*n+(k+1)%n
                faces.append((a,b,b+n,a+n))
                finish.append(lanes[k])
        faces.append(tuple(range(len(verts)-n,len(verts))))
        finish.append(cap)
        return self.mesh(name,self.ribs,verts,faces,finish,bevel)

    def castings(self):
        # Upper and lower armour express two differently stepped silhouettes, joined
        # visually by a continuous shadow belt. All three are closed art meshes.
        upper=[(-.72,1),(.72,1),(1,.72),(1,.10),(.91,0),(-.91,0),(-1,.10),(-1,.72)]
        lower=[(-.90,1),(.90,1),(1,.88),(1,.22),(.76,0),(-.76,0),(-1,.22),(-1,.88)]
        stations=[(0,.88),(.037,.974),(.074,1),(.24,1),(.7,1),(.935,1),(.985,.96)]
        self.shell("Forged upper brow",lambda y:waist(y)+.0012,top,upper,stations,
                   ["steel","steel","steel","steel","steel","steel","steel","steel"])
        self.shell("Chin armour",sole,lambda y:waist(y)-.0017,lower,
                   [(.008,.855),(.062,.978),(.101,1),(.47,1),(.9,1),(.98,.974)],
                   ["steel","steel","steel","steel","steel","steel","steel","steel"])
        self.shell("Recessed dark belt",lambda y:waist(y)-.0058,lambda y:waist(y)+.0048,
                   lower,[(.018,.83),(.059,.942),(.97,.945),(.997,.905)],["steel"]*8)
        self.shell("Rear stepped shoulder",lambda y:sole(y)+.0008,lambda y:top(y)-.0011,
                   upper,[(.956,.925),(.974,.99),(.992,.985),(1.014,.935)],
                   ["steel","weave","steel","steel","steel","steel","steel","weave"],bevel=.00023)

        self.crown_panel("Chamfered crown tile A",.36,.615,3)
        self.crown_panel("Chamfered crown tile B",.64,.88,2)

    def crown_panel(self,name,start,end,score_count):
        # Blind flutes in the decorative skin catch grazing light across the flat crown.
        rows,cols=39,13
        verts=[]
        faces=[]
        lanes=[]
        for j in range(rows+1):
            t=j/rows
            y=NOSE+mix(start,end,t)*LENGTH
            shoulder=1-min(1.,min(t,1-t)/.15)
            width=half_width(y)*(.53-.10*shoulder)
            for k in range(cols+1):
                s=2*k/cols-1
                margins=min(1.,min(t,1-t)*9,(1-abs(s))*5)
                channels=sum(math.exp(-((t+.11*s-(i+1)/(score_count+1))/.035)**2)
                             for i in range(score_count))
                skin=.00038+margins*(.00118-.00065*channels)
                verts.append((s*width,y,top(y)+skin))
        stride=cols+1
        for j in range(rows):
            for k in range(cols):
                a=j*stride+k
                faces.append((a,a+1,a+stride+1,a+stride))
                lanes.append("steel")
        rim=list(range(stride))+[j*stride+cols for j in range(1,rows+1)]
        rim.extend(range(rows*stride+cols-1,rows*stride-1,-1))
        rim.extend(j*stride for j in range(rows-1,0,-1))
        base=[]
        for idx in rim:
            x,y,_=verts[idx]
            base.append(len(verts))
            verts.append((x,y,top(y)-.00015))
        for k,a in enumerate(rim):
            nxt=(k+1)%len(rim)
            faces.append((a,rim[nxt],base[nxt],base[k]))
            lanes.append("steel")
        faces.append(tuple(reversed(base)));lanes.append("steel")
        self.mesh(name,self.ribs,verts,faces,lanes,soft=True)

    def point(self,u,h,upper=True):
        y=NOSE+u*LENGTH
        z=mix(waist(y),top(y),h) if upper else mix(sole(y),waist(y),h)
        return (y,z)

    def design(self,sign,hand):
        for i,(start,end) in enumerate(((.07,.337),(.35,.62),(.634,.938)),1):
            width=end-start
            outline=[self.point(start,.20),self.point(start+.035,.65),
                     self.point(start+.080,.87),self.point(end-.026,.87),
                     self.point(end,.66),self.point(end-.024,.17)]
            self.plaque(f"Raised trapezoid {i} {hand}",outline,sign,
                        lambda y:half_width(y)-.0002,.00228,"steel","steel",
                        hump=.00049,cuts=3)
            # A broad diagonal facet per panel stays readable in the inventory profile.
            # The dark alternating facets disappear into the shadow belt at the hem.
            rib=[self.point(start+width*.14,.65),self.point(start+width*.26,.72),
                 self.point(start+width*.76,.30),self.point(start+width*.78,.22),
                 self.point(start+width*.63,.24)]
            self.plaque(f"Diagonal low facet {i} {hand}",rib,sign,
                        lambda y:half_width(y)+.0020,.00105,"steel","steel",hump=.00017)
            lower=[self.point(start,.76,False),self.point(start+.035,.90,False),
                   self.point(end-.035,.90,False),self.point(end,.69,False),
                   self.point(end-.070,.23,False),self.point(start+.043,.23,False)]
            self.plaque(f"Offset chin tile {i} {hand}",lower,sign,
                        lambda y:half_width(y)-.0003,.00165,"steel","steel",hump=.00032)
            skirt=[self.point(start+.065,.28,False),self.point(start+.083,.25,False),
                   self.point(end-.055,.70,False),self.point(end-.040,.79,False),
                   self.point(end-.071,.76,False)]
            self.plaque(f"Chin chamfer {i} {hand}",skirt,sign,
                        lambda y:half_width(y)+.00130,.00083,"steel","steel",hump=.00012)
        # Two subdued lacquer stitches within the grounded shoulder area, echoing the body gem.
        for i in range(2):
            h=.39+i*.105
            sections=[]
            for u,dz in ((.675,0.),(.744,.018),(.847,.142),(.904,.172)):
                y,z=self.point(u,h+dz,False)
                x=half_width(y)+.00228
                sections.append([(sign*(x+dx),y,z+dh) for dx,dh in
                                 ((-.00026,-.00045),(.00005,-.00045),
                                  (.00024,-.00029),(.00024,.00029),
                                  (.00005,.00045),(-.00026,.00045))])
            count=len(sections[0])
            vertices=[p for row in sections for p in row]
            faces=[tuple(range(count))];lanes=["steel"]
            for j in range(len(sections)-1):
                for k in range(count):
                    a=j*count+k;b=j*count+(k+1)%count
                    faces.append((a,b,b+count,a+count))
                    lanes.append("lacquer" if k in (1,2,3) else "steel")
            faces.append(tuple(range(len(vertices)-count,len(vertices))));lanes.append("steel")
            self.mesh(f"Shoulder lacquer thread {i+1} {hand}",self.badges,vertices,faces,lanes,.00004)
        for i,u in enumerate((.127,.463,.730),1):
            y,z=self.point(u,.39)
            radius=.00123
            points=[(y+radius*math.cos(a*math.tau/8),z+radius*math.sin(a*math.tau/8))
                    for a in range(8)]
            self.plaque(f"Flush cast dot {i} {hand}",points,sign,
                        lambda y:half_width(y)+.00246,.00042,"steel","silver",cuts=1)

    def frontal_tile(self,name,profile,layer,front,rim):
        # Low relief on the solid end cheeks establishes a second plane around the donor art.
        rings=[]
        cx=sum(x for x,z in profile)/len(profile)
        cz=sum(z for x,z in profile)/len(profile)
        for depth,scale in ((0,.958),(.00025,1.),(layer-.0002,.98),(layer,.92)):
            rings.append([(mix(cx,x,scale),NOSE+.00065-depth,mix(cz,z,scale)) for x,z in profile])
        verts=[p for ring in rings for p in ring]
        n=len(profile)
        faces=[tuple(range(n))]
        labels=["steel"]
        for row in range(3):
            for k in range(n):
                a=row*n+k;b=row*n+(k+1)%n
                faces.append((a,b,b+n,a+n));labels.append(rim)
        faces.append(tuple(range(len(verts)-n,len(verts))))
        labels.append(front)
        return self.mesh(name,self.ribs,verts,faces,labels,.00014)

    def face_trim(self):
        for sign,hand in ((1,"L"),(-1,"R")):
            cheek=[(.0115,.0464),(.0135,.0513),(.0172,.0513),(.0202,.0478),
                   (.0202,.0341),(.0176,.0317),(.0128,.0324)]
            self.frontal_tile("Chamfered front cheek "+hand,[(x*sign,z) for x,z in cheek],
                              .00147,"steel","steel")
        chin=[(-.015,.0084),(-.0144,.0142),(.0144,.0142),(.0153,.0094),
              (.0116,.0064),(-.0109,.0064)]
        self.frontal_tile("Stepped chin lip",chin,.0018,"steel","steel")
        stitch=[(-.0094,.0106),(-.0081,.0121),(.0058,.0121),(.0072,.0106)]
        self.frontal_tile("Chin garnet hallmark",stitch,.00209,"lacquer","lacquer")


def replace_foremost(mat):
    hidden_context={obj for group in bpy.context.scene.collection.children if group.name.startswith("90 ")
                    for obj in group.all_objects}
    original=[]
    compress=Matrix.Translation((0,-.345,0)) @ Matrix.Diagonal((1,.80,1,1)) @ Matrix.Translation((0,.345,0))
    for obj in list(bpy.context.scene.objects):
        if obj.type!="MESH" or obj in hidden_context:
            continue
        if obj.name.startswith(("Faceted collar 1","Hex 1 ","Recessed copper reveal 1")):
            bpy.data.objects.remove(obj,do_unlink=True)
            continue
        if obj.name.startswith(("Faceted collar 2","Hex 2 ")):
            obj.data.transform(compress,shape_keys=True)
            obj.data.update()
        original.append(obj)
    design=Nose(mat)
    design.castings()
    for sign,hand in ((1,"L"),(-1,"R")):
        design.design(sign,hand)
    design.face_trim()
    return original + design.parts, len(design.parts)


def author(master,output):
    output.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(master))
    parts,new_count=replace_foremost(bpy.data.materials["RR_HexReliefFinish"])
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active=parts[0]
    bpy.context.preferences.filepaths.save_version=0
    stem="AKM_RedRidge_R9"
    bpy.ops.wm.save_as_mainfile(filepath=str(output/(stem+"_Master.blend")))
    graph=bpy.context.evaluated_depsgraph_get()
    copies=[]
    for part in parts:
        mesh=bpy.data.meshes.new_from_object(part.evaluated_get(graph),preserve_all_data_layers=True,depsgraph=graph)
        obj=bpy.data.objects.new("Export "+part.name,mesh)
        bpy.context.scene.collection.objects.link(obj)
        copies.append(obj)
    for obj in copies: obj.select_set(True)
    joined=copies[0]
    bpy.context.view_layer.objects.active=joined
    bpy.ops.object.join()
    joined.name=joined.data.name="SM_AKM_RedRidge_Exterior"
    tri=joined.modifiers.new("Export triangles","TRIANGULATE")
    tri.keep_custom_normals=True
    bpy.ops.object.modifier_apply(modifier=tri.name)
    joined.data.validate(clean_customdata=False)
    joined.data.update()
    bpy.ops.export_scene.fbx(filepath=str(output/(stem+"_Exterior.fbx")),use_selection=True,object_types={"MESH"},
                            axis_forward="-Y",axis_up="Z",use_tspace=True,bake_anim=False,path_mode="RELATIVE")
    bpy.ops.export_scene.gltf(filepath=str(output/(stem+"_Exterior.glb")),export_format="GLB",
                              use_selection=True,export_tangents=True,export_animations=False,
                              export_cameras=False,export_lights=False)
    print(f"R9_EXTERIOR editable={len(parts)} new_nose_pieces={new_count} triangles={len(joined.data.polygons)} slots={len(joined.data.materials)}",flush=True)


if __name__=="__main__":
    master,dest=sys.argv[sys.argv.index("--")+1:]
    author(Path(master),Path(dest))
